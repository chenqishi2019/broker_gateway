"""Human/LLM-assisted installation with local-only credential and account approval."""
from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import os
import re
import shutil
import sys
import tempfile
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from pathlib import Path

from filelock import FileLock, Timeout

from .adapters.futu import FutuBroker, normalize_symbol
from .adapters.mock import MockBroker
from .auto_renew import configure as configure_auto_renew
from .channels import CHANNELS, EXECUTION_BROKERS, SYNC_BROKERS, channel_report
from .client import GatewayClient, connect_socket, pair
from .config import DEFAULT_URL, Settings, decimal_value, read_private, secure_write, validate_url
from .errors import AuthenticationRequired, GatewayError
from .execution import ExecutionEngine
from .renewal import renew
from .store import Store


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="用户自管交易网关（当前只支持模拟）")
    parser.add_argument("--state-dir", type=Path, default=Path.home() / ".local" / "share" / "broker-gateway")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init", help="配置连接地址，默认保持交易关闭")
    init.add_argument("--url", default=DEFAULT_URL)
    init.add_argument("--name", default="my-gateway")
    init.add_argument("--broker", choices=SYNC_BROKERS, default="futu", help="tiger、gmtrade 只读。tiger_paper 是独立的老虎模拟交易目录。")
    channels = commands.add_parser("channels", help="本机渠道与依赖检查，无需初始化或登录")
    channels.add_argument("--broker", choices=tuple(CHANNELS))
    commands.add_parser("pair", help="隐藏输入平台临时码，保存单设备连接凭证")
    commands.add_parser("login-futu", help="本地浏览器 OAuth PKCE 授权")
    tiger = commands.add_parser("login-tiger", help="老虎 PAPER 浏览器授权，默认只读")
    tiger.add_argument("--paper-trading", action="store_true", help="仅 tiger_paper 目录，申请模拟账户委托权限")
    activity = commands.add_parser("day-activity", help="本机查看掘金仿真当日委托与成交")
    activity.add_argument("--account", required=True, help="已选账户的 account_ref")
    commands.add_parser("accounts", help="仅在本地列出可用模拟账户")
    select = commands.add_parser("select-account", help="批准向平台同步某账户；交易仍关闭")
    select.add_argument("--account", required=True)
    authorize = commands.add_parser("authorize", help="本地批准指定运行的模拟交易")
    authorize.add_argument("--account", required=True)
    authorize.add_argument("--run", required=True)
    authorize.add_argument("--symbols", required=True, help="逗号分隔；明确标的白名单")
    authorize.add_argument("--max-order", default="10000")
    authorize.add_argument("--max-daily", default="20000")
    authorize.add_argument("--max-position", default="50000")
    authorize.add_argument("--lot-size", type=int)
    authorize.add_argument("--tick-size", default="0.01")
    authorize.add_argument("--binding-epoch", type=int)
    authorize.add_argument("--days", type=int, default=30)
    authorize.add_argument("--enable-trading", action="store_true", required=True)
    authorize.add_argument("--auto-renew", action="store_true", help="富途沪深模拟到期前一天按原范围自动续 7 天")
    authorize.add_argument("--until", metavar="YYYY-MM-DD", help="自动续期最后有效日（北京时间）")
    authorize.add_argument("--futu-cn-simulate", action="store_true",
                           help="仅向已选的富途沪深模拟账户发送委托，使用仅列行情范围的 WebAPI 登录")
    renewal = commands.add_parser("renew", allow_abbrev=False, help="在本机按原范围续期富途沪深模拟交易授权")
    renewal.add_argument("--days", type=int, required=True, help="从现在起有效 1 至 30 天，默认只延长，确认后关闭原自动续期")
    renewal.add_argument("--set-term", action="store_true", help="将有效授权改为固定天数，允许缩短，须同时指定 --run")
    renewal.add_argument("--run", help="原运行编号，仅在单个绑定且未使用 --set-term 时可省略")
    renewal.add_argument("--preview", action="store_true", help="只在本机预览，不联网、不改授权")
    auto = commands.add_parser("auto-renew", help="富途沪深模拟账户到期前一天按原范围自动续 7 天")
    auto.add_argument("--run", required=True, help="已授权的原运行编号")
    mode = auto.add_mutually_exclusive_group(required=True)
    mode.add_argument("--enable", action="store_true", help="本机开启，到期不再逐次确认")
    mode.add_argument("--disable", action="store_true", help="关闭自动续期，原到期时间不变")
    auto.add_argument("--until", metavar="YYYY-MM-DD", help="北京时间最后有效日，省略则持续到关闭或暂停")
    pause = commands.add_parser("pause", help="本地停止新委托；不自动撤销已有券商订单")
    pause.add_argument("--account")
    commands.add_parser("run", help="常驻连接、同步并在本地授权范围内执行")
    commands.add_parser("status", help="脱敏本地状态；不输出任何令牌")
    commands.add_parser("doctor", help="只读连接/本地配置诊断，不下测试订单")
    return parser


def make_broker(settings: Settings):
    name = settings.data["broker"]
    if name == "mock":
        return MockBroker(settings)
    if name == "futu":
        return FutuBroker(settings)
    if name == "tiger":
        from .adapters.tiger import TigerBroker
        return TigerBroker(settings)
    if name == "tiger_paper":
        from .adapters.tiger import TigerPaperBroker
        return TigerPaperBroker(settings)
    if name == "gmtrade":
        from .adapters.gmtrade import GmtradeBroker
        return GmtradeBroker(settings)
    raise GatewayError("unsupported broker")


async def approve_account(settings: Settings, args, broker) -> dict:
    automatic = args.command == "authorize" and getattr(args, "auto_renew", False)
    if automatic and not isinstance(broker, FutuBroker):
        raise GatewayError("自动续期仅支持富途沪深模拟账户。")
    if getattr(args, "until", None) and not automatic:
        raise GatewayError("设置自动续期截止日需要 --auto-renew。")
    if args.command == "authorize" and broker.name not in EXECUTION_BROKERS:
        raise GatewayError("该渠道仅支持只读同步，不能授权交易。")
    accounts = await broker.list_accounts()
    matches = [row for row in accounts if args.account in (row["broker_account_id"], row["account_ref"])]
    if len(matches) != 1:
        raise GatewayError("account is missing or ambiguous in the current broker authorization")
    account = matches[0]
    previous = settings.load().get("accounts", {}).get(account["account_ref"], {})
    if (account["broker"] != settings.data["broker"] or account["broker"] != broker.name
            or account["environment"] != "SIMULATE"):
        raise GatewayError("broker or simulation account mismatch")
    policy = {key: account[key] for key in ("account_ref", "broker_account_id", "broker", "environment", "market")}
    policy.update(allowed_run_id=None, execution_enabled=False, binding_epoch=1)
    if args.command == "authorize":
        if broker.name == "tiger_paper" and (
                not args.enable_trading or not args.run.strip() or account["market"] != "CN"
                or any(previous.get(key) != value for key, value in policy.items()
                       if key in ("account_ref", "broker_account_id", "broker", "environment", "market"))):
            raise GatewayError("请先在独立老虎网关选择相同的沪深 PAPER 模拟账户，再授权具体运行。")
        if getattr(args, "futu_cn_simulate", False):
            if (not isinstance(broker, FutuBroker) or not args.enable_trading or not args.run.strip()
                    or account.get("market_id") != 3 or account["market"] != "CN"
                    or account["environment"] != "SIMULATE" or account["broker"] != "futu"
                    or any(previous.get(key) != account[key] for key in
                           ("account_ref", "broker_account_id", "market", "broker", "environment"))):
                raise GatewayError("请核对已在本机选定的富途沪深模拟账户和运行编号。")
            if not broker.oauth.quote_only_login():
                raise AuthenticationRequired("此模式仅适用于只列行情范围的富途登录。请用 doctor 核对，勿选择真实账户。")
            policy["futu_cn_simulate"] = True
        elif isinstance(broker, FutuBroker):
            permissions = broker.oauth.trade_permissions()
            if not permissions["trade_read"] or not permissions["trade_write"]:
                raise AuthenticationRequired(
                    "未确认富途查询和模拟下单权限。本次未修改本地授权。请运行 doctor，"
                    "核对 trade:read、trade:write 和账户范围。已选沪深模拟账户且仅有行情范围时，"
                    "请核对本地限额后使用 --futu-cn-simulate，不要选择真实账户。"
                )
        if not 1 <= args.days <= 30:
            raise GatewayError("authorization must expire within 1–30 days and use a positive binding epoch")
        if previous.get("allowed_run_id") not in (None, args.run):
            ledger = Store(settings.directory / "ledger.db")
            if ledger.commands(account["account_ref"], True):
                raise GatewayError("cannot rebind while previous orders are unresolved or working")
        epoch = int(previous.get("binding_epoch", 1)) + int(previous.get("allowed_run_id") != args.run)
        if args.binding_epoch is not None and args.binding_epoch != epoch:
            raise GatewayError(f"binding epoch must be {epoch} for this local binding")
        symbols = [normalize_symbol(item.strip(), policy["market"]) for item in args.symbols.split(",") if item.strip()]
        if not symbols:
            raise GatewayError("at least one explicitly allowed symbol is required")
        lot_size = args.lot_size or {"CN": 100, "US": 1}.get(policy["market"])
        if not lot_size or lot_size < 1:
            raise GatewayError("specify the broker's equity lot size for this market")
        policy.update(allowed_run_id=args.run, execution_enabled=True, binding_epoch=epoch, allowed_symbols=sorted(set(symbols)), max_order_notional=str(decimal_value(args.max_order, True)), max_daily_notional=str(decimal_value(args.max_daily, True)), max_position_notional=str(decimal_value(args.max_position, True)), lot_size=lot_size, tick_size=str(decimal_value(args.tick_size, True)), authorization_expires_at=(datetime.now(timezone.utc) + timedelta(days=args.days)).isoformat())
    elif previous.get("allowed_run_id"):
        # Selecting an already bound account pauses it but never silently drops its binding.
        policy = dict(previous, execution_enabled=False)
    if automatic:
        configure_auto_renew(settings, args, candidate=policy, previous=previous)
    else:
        settings.set_policy(account["account_ref"], policy)
    result = {k: policy[k] for k in ("account_ref", "market", "allowed_run_id", "execution_enabled", "broker")}
    if automatic:
        result.update(auto_renew=True, auto_renew_until=args.until)
    return result


async def doctor(settings: Settings, broker) -> dict:
    credentials = read_private(settings.credentials_path)
    report = {"url": settings.data["url"], "paired": bool(credentials.get("confirmed")), "broker": settings.data["broker"], "selected_accounts": len(settings.data.get("accounts", {}))}
    try:
        # Handshake only; no auth, no external trade, no false claim of ready.
        async with connect_socket(settings.data["url"]):
            report["transport"] = "handshake_ok"
    except Exception:
        report["transport"] = "unavailable"
    try:
        report["broker_account_count"] = len(await broker.list_accounts())
        report["broker_auth"] = "ok"
    except Exception:
        report["broker_auth"] = "unavailable"
    else:
        if isinstance(broker, FutuBroker):
            report["broker_scopes"] = broker.oauth.trade_permissions()
    return report


async def _login_tiger_paper(settings: Settings, config: dict) -> None:
    from .tiger_oauth import login

    active = settings.directory / "tiger-oauth-paper"
    backup = settings.directory / ".tiger-oauth-paper-previous"
    if active.is_symlink() or backup.exists() or backup.is_symlink():
        raise GatewayError("请先在本机核对老虎授权目录及上一份备份。")
    with tempfile.TemporaryDirectory(dir=settings.directory) as staging:
        candidate = Settings(Path(staging))
        candidate.data["broker"] = "tiger_paper"
        broker = make_broker(candidate)
        try:
            login(candidate.directory, paper_trading=True)
            secure_write(candidate.directory / "tiger.json", config)
            rows = await broker.list_accounts()
            if (len(rows) != 1 or rows[0]["broker_account_id"] != config["paper_account"]
                    or rows[0]["environment"] != "SIMULATE" or rows[0]["market"] != "CN"):
                raise AuthenticationRequired("未确认唯一的老虎 PAPER 模拟账户。")
        except GatewayError:
            raise AuthenticationRequired("未能核验老虎模拟授权，本次凭证未启用。如误授其他账户，请在老虎开发者中心撤销。") from None
        finally:
            await broker.close()
        staged = candidate.directory / active.name
        if staged.is_symlink() or not staged.is_dir():
            raise AuthenticationRequired("老虎模拟授权目录缺失。")
        secure_write(settings.directory / "tiger.json", config)
        if active.exists():
            active.rename(backup)
        try:
            staged.rename(active)
        except OSError:
            if backup.exists():
                backup.rename(active)
            raise GatewayError("未能保存老虎模拟授权。") from None
        if backup.exists():
            shutil.rmtree(backup)


async def login_tiger(settings: Settings, paper_trading: bool = False) -> None:
    if settings.data["broker"] != ("tiger_paper" if paper_trading else "tiger"):
        raise GatewayError("login-tiger 需要独立的老虎网关目录。仅 tiger_paper 目录需加 --paper-trading。")
    mode = "oauth2_paper" if paper_trading else "oauth2"
    from .tiger_oauth import login

    path = settings.directory / "tiger.json"
    if path.exists() or path.is_symlink():
        config = read_private(path)
        if path.is_symlink() or set(config) != {"auth", "paper_account"} or config["auth"] != mode:
            raise GatewayError("已有其他老虎配置，请为 OAuth 初始化独立目录。")
        account = config["paper_account"]
    else:
        account = getpass.getpass("老虎 17 位 PAPER 模拟账号（隐藏输入）: ").strip()
    if not isinstance(account, str) or not re.fullmatch(r"[0-9]{17}", account):
        raise GatewayError("需要 17 位数字的老虎 PAPER 模拟账号。")
    if any(p.get("broker_account_id") != account for p in settings.data.get("accounts", {}).values()):
        raise GatewayError("模拟账号与本机已选账户不一致。")
    if paper_trading:
        print("仅限本人核对并授权唯一的 PAPER 模拟账户查询及交易。若涉及真实账户或范围不清，请取消。", flush=True)
        await _login_tiger_paper(settings, {"auth": mode, "paper_account": account})
        print("老虎 PAPER 模拟账户已核验，执行仍受本机运行授权限制。")
        return
    print("请在老虎官方页面仅选择该模拟账户和查询权限。若要求真实账户或交易写入，请取消。", flush=True)
    login(settings.directory)
    first_login = not path.exists()
    broker = make_broker(settings)
    config = {"auth": mode, "paper_account": account}
    if first_login:
        secure_write(path, config)
    verified = False
    try:
        rows = await broker.list_accounts()
        if len(rows) != 1 or rows[0].get("broker_account_id") != account or rows[0].get("environment") != "SIMULATE":
            raise AuthenticationRequired("未确认老虎 PAPER 模拟账户。")
        verified = True
    finally:
        if first_login and not verified and read_private(path) == config:
            path.unlink()
        await broker.close()
    print("老虎 PAPER 模拟账户已核验，限只读查询。")


async def run_command(args) -> None:
    if args.command == "channels":
        print(json.dumps(channel_report(args.broker), ensure_ascii=False, indent=2))
        return
    settings = Settings(args.state_dir)
    if args.command == "init":
        if settings.path.exists():
            raise GatewayError("configuration already exists; edit it locally instead of overwriting authorization")
        settings.data.update(url=validate_url(args.url), name=args.name[:100], broker=args.broker)
        settings.save()
        print("网关已初始化，交易默认关闭。", settings.path)
        return
    if not settings.path.exists():
        raise GatewayError("run init first")
    if args.command == "renew":
        await renew(settings, args, make_broker)
        return
    if args.command == "auto-renew":
        configure_auto_renew(settings, args)
        return
    if args.command == "login-tiger":
        with FileLock(settings.directory / "gateway.lock", timeout=0, mode=0o600):
            await login_tiger(settings, args.paper_trading)
        return
    if args.command == "pair":
        code = getpass.getpass("平台临时配对码（隐藏输入）: ").strip()
        if not code:
            raise GatewayError("pairing code is required")
        print(json.dumps(await pair(settings, code), ensure_ascii=False, indent=2))
        return
    if args.command == "pause":
        for ref, policy in list(settings.load().get("accounts", {}).items()):
            if args.account is None or args.account in (ref, policy["broker_account_id"]):
                settings.set_policy(ref, dict(policy, execution_enabled=False))
        print("本地新委托已暂停；已有券商挂单仍需查询或撤单。")
        return
    if args.command == "status":
        credentials = read_private(settings.credentials_path)
        accounts = []
        for ref, p in settings.data.get("accounts", {}).items():
            rule = settings.data.get("auto_renew", {}).get(ref)
            accounts.append({"account_ref": ref, "market": p["market"],
                             "allowed_run_id": p.get("allowed_run_id"),
                             "execution_enabled": p.get("execution_enabled", False),
                             "authorization_expires_at": p.get("authorization_expires_at"),
                             "auto_renew": bool(rule),
                             "auto_renew_until": rule.get("until") if rule else None})
        print(json.dumps({"url": settings.data["url"], "name": settings.data["name"], "broker": settings.data["broker"],
                          "gateway_id": credentials.get("gateway_id"), "owner": credentials.get("owner"),
                          "paired": credentials.get("confirmed", False), "expires_at": credentials.get("expires_at"),
                          "accounts": accounts}, ensure_ascii=False, indent=2))
        return
    broker = make_broker(settings)
    try:
        if args.command == "login-futu":
            if settings.data["broker"] != "futu":
                raise GatewayError("login-futu requires broker=futu")
            await broker.oauth.login()
            print("券商授权已保存在本机。")
        elif args.command == "accounts":
            print(json.dumps(await broker.list_accounts(), ensure_ascii=False, indent=2))
        elif args.command == "day-activity":
            if broker.name != "gmtrade":
                raise GatewayError("day-activity 仅用于本机已选掘金仿真账户。")
            with FileLock(settings.directory / "gateway.lock", timeout=0, mode=0o600):
                print(json.dumps(await broker.day_activity(settings.policy(args.account)), ensure_ascii=False, indent=2))
        elif args.command in ("select-account", "authorize"):
            print(json.dumps(await approve_account(settings, args, broker), ensure_ascii=False, indent=2))
        elif args.command == "doctor":
            print(json.dumps(await doctor(settings, broker), ensure_ascii=False, indent=2))
        elif args.command == "run":
            lock = FileLock(settings.directory / "gateway.lock", timeout=0, mode=0o600)
            with lock:
                store = Store(settings.directory / "ledger.db")
                engine = ExecutionEngine(settings, store, broker)
                confirmation = nullcontext()
                if broker.name == "futu":
                    from .term_page import serve_terms
                    confirmation = serve_terms(settings, make_broker)
                with confirmation:
                    await GatewayClient(settings, store, engine).run()
    finally:
        await broker.close()


def main() -> None:
    os.umask(0o077)
    args = build_parser().parse_args()
    try:
        asyncio.run(run_command(args))
    except KeyboardInterrupt:
        print("网关已停止。已有券商挂单不会自动撤销。")
    except Timeout:
        raise SystemExit("同一状态目录已有网关进程运行。") from None
    except AuthenticationRequired as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(78) from None
    except GatewayError as error:
        raise SystemExit(str(error)) from None
