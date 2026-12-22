"""Local-only extension of an existing Futu mainland simulation grant."""
import re
import sys
from datetime import datetime, timedelta, timezone

from .adapters.futu import FutuBroker, normalize_symbol
from .config import Settings, account_reference, decimal_value, parse_time, read_private
from .errors import AuthenticationRequired, GatewayError


BEIJING = timezone(timedelta(hours=8))


def _deadline(value: str) -> datetime:
    try:
        result = parse_time(value)
        result.astimezone(BEIJING)
        return result
    except (AttributeError, TypeError, ValueError, OverflowError, GatewayError):
        raise GatewayError("无法核实原截止时间，请先检查本机授权。") from None


def _binding(settings: Settings, run: str | None, *, candidate: dict | None = None) -> dict:
    data = settings.load()
    if data["broker"] != "futu":
        raise GatewayError("快捷续期仅支持富途沪深模拟账户。")
    accounts = data.get("accounts")
    if not isinstance(accounts, dict) or not all(isinstance(p, dict) for p in accounts.values()):
        raise GatewayError("本机账户配置无效。")
    if candidate is not None:
        accounts = {**accounts, candidate["account_ref"]: candidate}
    matches = [(ref, p) for ref, p in accounts.items()
               if p.get("allowed_run_id") and (run is None or p["allowed_run_id"] == run)]
    if len(matches) != 1:
        raise GatewayError("无法唯一确定原授权，请核对实盘页的运行编号并使用 --run 指定。")
    ref, policy = matches[0]
    number = policy.get("broker_account_id")
    if (policy.get("broker") != "futu" or policy.get("environment") != "SIMULATE"
            or policy.get("market") != "CN" or not isinstance(number, str)
            or not re.fullmatch(r"[1-9][0-9]{0,19}", number)
            or ref != policy.get("account_ref") or ref != account_reference("futu", number)
            or type(policy.get("binding_epoch")) is not int or policy["binding_epoch"] < 1
            or not isinstance(policy["allowed_run_id"], str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", policy["allowed_run_id"])):
        raise GatewayError("无法核实原沪深模拟账户或运行绑定。")
    if policy.get("execution_enabled") is not True or policy.get("futu_write_denied"):
        raise GatewayError("该账户已暂停或券商拒绝了交易授权。请先核对原因，不能通过续期恢复。")
    symbols = policy.get("allowed_symbols")
    if (not isinstance(symbols, list) or not symbols
            or any(not isinstance(s, str) or normalize_symbol(s, "CN") != s for s in symbols)
            or len(symbols) != len(set(symbols))
            or type(policy.get("lot_size")) is not int or policy["lot_size"] < 1):
        raise GatewayError("原股票范围或交易单位无效。")
    for key in ("max_order_notional", "max_daily_notional", "max_position_notional", "tick_size"):
        decimal_value(policy.get(key), positive=True)
    return policy


def _pairing(settings: Settings, now: datetime) -> dict:
    device = read_private(settings.credentials_path)
    if (device.get("confirmed") is not True or device.get("url") != settings.data["url"]
            or not device.get("gateway_id") or not device.get("device_token")
            or not isinstance(device.get("owner"), dict) or type(device["owner"].get("id")) is not int
            or _deadline(device.get("expires_at")) <= now):
        raise GatewayError("设备配对无效，请在平台核对原设备，在原电脑完成续配。")
    return device


async def renew(settings: Settings, args, make_broker) -> None:
    if not 1 <= args.days <= 30:
        raise GatewayError("请指定从现在起 1 至 30 天的有效期。")
    if not args.preview and not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise GatewayError("请在本机交互终端核对并确认。仅预览可加 --preview。")
    policy = _binding(settings, args.run)
    now = datetime.now(timezone.utc)
    device = _pairing(settings, now)
    previous = _deadline(policy.get("authorization_expires_at"))
    until = now + timedelta(days=args.days)
    number = policy["broker_account_id"]
    suffix = f"（尾号 {number[-4:]}）" if len(number) > 4 else ""
    print(f"富途沪深模拟账户{suffix}  ·  运行 {policy['allowed_run_id']}")
    print(f"沿用原有 {len(policy['allowed_symbols'])} 只股票。限额（模拟资金，元）")
    print(f"单笔 {policy['max_order_notional']}  每日买卖累计 {policy['max_daily_notional']}  "
          f"总持仓 {policy['max_position_notional']}")
    print(f"本机交易授权（北京时间）  {previous.astimezone(BEIJING):%Y-%m-%d %H:%M:%S} → {until.astimezone(BEIJING):%Y-%m-%d %H:%M:%S}")
    paired_until = _deadline(device["expires_at"])
    if paired_until < until:
        print(f"设备凭证将于 {paired_until.astimezone(BEIJING):%Y-%m-%d %H:%M:%S} 先行到期，需单独续配。")
    refresh = read_private(settings.oauth_path).get("refresh_expires_at")
    if type(refresh) in (int, float) and 0 < refresh < until.timestamp():
        login_limit = datetime.fromtimestamp(refresh, BEIJING)
        print(f"本机记录的富途登录刷新期限为 {login_limit:%Y-%m-%d %H:%M:%S}，届时可能需要本人重新登录。")
    if until <= previous:
        raise GatewayError("新的到期时间没有延长，授权保持不变。")
    if args.preview:
        print("仅预览，尚未核对券商登录，未更改授权。")
        return
    try:
        answer = input("已启动的策略同步后可继续提交模拟委托。确认请输入“续期”，回车取消  ")
    except EOFError:
        answer = ""
    if answer.strip() != "续期":
        raise GatewayError("已取消，授权保持不变。")

    broker = make_broker(settings)
    try:
        if not isinstance(broker, FutuBroker):
            raise GatewayError("仅支持富途沪深模拟账户。")
        try:
            accounts = [a for a in await broker.list_accounts() if a["broker_account_id"] == number]
        except AuthenticationRequired:
            raise AuthenticationRequired("富途登录未通过验证。请在本机检查登录状态后重试，本次未续期。") from None
        except (GatewayError, TypeError, ValueError, KeyError, AttributeError):
            raise GatewayError("无法核实富途模拟账户，请检查网络和账户同步。本次未续期。") from None
        if (len(accounts) != 1 or accounts[0].get("market_id") != 3
                or any(accounts[0].get(k) != policy[k] for k in ("account_ref", "broker", "environment", "market"))):
            raise GatewayError("当前富途登录与原沪深模拟账户不匹配。")
        if policy.get("futu_cn_simulate") is True:
            permitted = broker.oauth.quote_only_login()
        else:
            scopes = broker.oauth.trade_permissions()
            permitted = not policy.get("futu_cn_simulate") and scopes["trade_read"] and scopes["trade_write"]
        if not permitted:
            raise AuthenticationRequired("富途登录权限与原模式不符，请先核对登录。")
    finally:
        await broker.close()

    # Never hold the lock across a terminal prompt or network request.
    with settings.policy_lock:
        checked = datetime.now(timezone.utc)
        if (checked >= until or _binding(settings, args.run) != policy
                or _pairing(settings, checked) != device):
            raise GatewayError("账户、授权或配对已发生变化，本次未续期。")
        settings.set_policy(policy["account_ref"], dict(policy, authorization_expires_at=until.isoformat()))
    print(f"本机授权已续至北京时间 {until.astimezone(BEIJING):%Y-%m-%d %H:%M:%S}。请在平台核对同步状态。")
