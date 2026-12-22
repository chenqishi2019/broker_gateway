"""On-device confirmation of changes to an existing Futu simulation term."""
import asyncio
import re
import secrets
import sys
import threading
import time
from contextlib import contextmanager
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qsl

from .term_change import TermPreview, apply_term, preview_term

_TTL = 180
_MAX_PREVIEWS = 16
_COOKIE = "gateway_term"
_RESULTS = {"auto": "已开启长期自动续期", "fixed": "已改为指定天数", "off": "已停止自动续期"}
_CSS = """
*{box-sizing:border-box}body{margin:0;background:#f3f6fa;color:#192b43;font:16px/1.6 system-ui,sans-serif}
main{width:min(560px,100%);margin:clamp(0px,5vh,64px) auto;padding:clamp(20px,5vw,36px);
background:white;border:1px solid #dbe4ed;border-radius:18px;box-shadow:0 12px 40px #28406a0a}
header{font-size:14px;font-weight:600;color:#106957}h1{font-size:24px;line-height:1.4;margin:10px 0 20px}
section{background:#eef5ff;border-radius:12px;padding:14px 16px}strong{color:#1d4b90;font-size:18px}
p{font-size:14px;margin:4px 0;color:#47596e}dl{margin:18px 0;display:grid;grid-template-columns:auto 1fr;
column-gap:14px;row-gap:7px;font-size:14px}dt{color:#55667b}dd{margin:0;font-variant-numeric:tabular-nums;
text-align:right;font-weight:550;overflow-wrap:anywhere}code{font-size:13px}
button{display:block;border:none;border-radius:10px;width:100%;padding:13px 10px;margin:20px 0 10px;
background:#265797;color:white;font:600 16px system-ui,sans-serif;cursor:pointer}
button:hover{background:#19457d}footer{font-size:13px;text-align:center;color:#55667b}
"""


def _page(title: str, content: str) -> bytes:
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · 本机网关</title><style>{_CSS}</style></head>
<body><main><header>本机网关　/　富途沪深模拟</header>
<h1>{escape(title)}</h1>{content}</main></body></html>""".encode()


def _confirmation(p: TermPreview, nonce: str) -> str:
    if p.mode == "auto":
        action = "开启长期自动续期"
        note = "本期到期前 24 小时内自动延长 7 天，之后每期照此续期。关闭续期或网关收到暂停指令后停止。"
    elif p.mode == "fixed":
        action = f"改为从现在起 {p.days} 天"
        note = "从本次确认起重新计算有效期，可能缩短原期限。关闭自动续期，到期停止新委托。"
    else:
        action = "停止自动续期"
        note = "保留本期到期时间。策略在本期内仍可提交模拟委托，到期后停止新委托。"
    return f"""<section><strong>{action}</strong><p>{note}</p></section>
<dl><dt>模拟账户</dt><dd>尾号 {escape(p.suffix)}</dd>
<dt>本期至（北京时间）</dt><dd>{escape(p.expires)}</dd>
<dt>当前自动续期</dt><dd>{'已开启' if p.renewing else '未开启'}</dd>
<dt>股票范围</dt><dd>{p.symbols} 只</dd>
<dt>单笔上限</dt><dd>{escape(p.order_limit)} 元</dd>
<dt>每日买卖累计上限</dt><dd>{escape(p.daily_limit)} 元</dd>
<dt>总持仓上限</dt><dd>{escape(p.position_limit)} 元</dd>
<dt>运行编号</dt><dd><code>{escape(p.run)}</code></dd></dl>
<p>只调整此运行的模拟交易授权期限。股票范围和限额不变，富途登录和设备配对仍需单独管理。</p>
<form method="post" action="/term/confirm"><input type="hidden" name="nonce" value="{nonce}">
<button type="submit">确认{action}</button></form>
<footer>3 分钟内有效。若非本人发起，请直接关闭此页。</footer>"""


class _TermServer(HTTPServer):
    # One request at a time keeps consume-before-apply atomic, off the gateway loop.
    allow_reuse_port = False

    def service_actions(self):
        now = time.monotonic()
        for key, (expiry, _) in list(self.pending.items()):
            if expiry <= now:
                del self.pending[key]

    def handle_error(self, request, client_address):
        # Never print a request, the saved previews or an internal traceback.
        pass


class _TermHandler(BaseHTTPRequestHandler):
    timeout = 3

    def log_message(self, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        self._reply(code, "请求无效")

    def _reply(self, code, title, content="<p>请返回实盘页面，核对网关与授权状态后重新选择。</p>", cookie=None):
        body = _page(title, content)
        self.send_response_only(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'; "
                         "form-action 'self'; style-src 'unsafe-inline'; base-uri 'none'")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        # A no-referrer form also strips Origin on browser POST. Only send the
        # origin, never the path or query, when submitting this local form.
        self.send_header("Referrer-Policy", "strict-origin" if cookie else "no-referrer")
        if cookie:
            self.send_header("Set-Cookie", f"{_COOKIE}={cookie}; Path=/term/confirm; "
                             f"Max-Age={_TTL}; SameSite=Strict; HttpOnly")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _trusted_host(self):
        return (self.headers.get_all("Host") == [f"127.0.0.1:{self.server.server_port}"]
                and "Transfer-Encoding" not in self.headers)

    def do_GET(self):
        if (not self._trusted_host() or self.headers.get("Sec-Fetch-Mode", "navigate") != "navigate"
                or self.headers.get("Sec-Fetch-Dest", "document") != "document"):
            return self._reply(403, "请在本机浏览器打开")
        path, _, query = self.path.partition("?")
        if path != "/term" or len(query) > 256:
            return self._reply(404, "找不到确认页")
        try:
            fields = parse_qsl(query, keep_blank_values=True, strict_parsing=True, max_num_fields=3)
            params = dict(fields)
            mode = params.get("mode")
            keys = {"run", "mode", "days"} if mode == "fixed" else {"run", "mode"}
            if (len(fields) != len(keys) or params.keys() != keys or mode not in ("auto", "off", "fixed")
                    or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", params["run"])
                    or (mode == "fixed" and not re.fullmatch(r"[1-9]|[12][0-9]|30", params["days"]))):
                return self._reply(400, "期限选项无效")
            days = int(params["days"]) if mode == "fixed" else None
            preview = preview_term(self.server.settings, params["run"], mode, days)
            nonce, cookie = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
            content = _confirmation(preview, nonce)
        except Exception:
            return self._reply(409, "无法核对本机模拟授权")
        pending = self.server.pending
        if len(pending) >= _MAX_PREVIEWS:
            del pending[next(iter(pending))]
        pending[nonce, cookie] = (time.monotonic() + _TTL, preview)
        self._reply(200, "确认调整授权期限", content, cookie)

    def do_POST(self):
        origin = f"http://127.0.0.1:{self.server.server_port}"
        lengths = self.headers.get_all("Content-Length", [])
        if (not self._trusted_host() or self.path != "/term/confirm"
                or self.headers.get_all("Origin") != [origin]
                or self.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin"
                or self.headers.get_all("Content-Type") != ["application/x-www-form-urlencoded"]
                or len(lengths) != 1 or not re.fullmatch(r"[1-9]\d?", lengths[0], re.ASCII)):
            return self._reply(403, "请求来源或格式无效")
        cookies = [part.strip().removeprefix(_COOKIE + "=")
                   for value in self.headers.get_all("Cookie", []) for part in value.split(";")
                   if part.strip().startswith(_COOKIE + "=")]
        body = self.rfile.read(int(lengths[0]))
        token = re.fullmatch(rb"nonce=([a-zA-Z0-9_-]{43})", body)
        if len(cookies) != 1 or not token or len(body) != int(lengths[0]):
            return self._reply(403, "确认信息无效")
        item = self.server.pending.pop((token[1].decode(), cookies[0]), None)
        if not item or item[0] <= time.monotonic():
            return self._reply(403, "确认页已失效或已提交")
        preview = item[1]
        try:
            asyncio.run(apply_term(self.server.settings, preview, self.server.make_broker))
        except Exception:
            return self._reply(409, "未能确认变更")
        self._reply(200, _RESULTS[preview.mode],
                    f"<p>富途沪深模拟账户尾号 {escape(preview.suffix)}，股票范围和限额不变。</p>"
                    "<p>请关闭此页，回到实盘页面，等待网关同步后核对授权期限。</p>")


@contextmanager
def serve_terms(settings, make_broker, *, port=60356):
    try:
        server = _TermServer(("127.0.0.1", port), _TermHandler)
    except OSError:
        print(f"本机网关无法监听 127.0.0.1:{port}。期限确认页不可用，请核对端口占用。原网关继续运行。", file=sys.stderr)
        yield None
        return
    with server:
        server.settings, server.make_broker, server.pending = settings, make_broker, {}
        worker = threading.Thread(target=server.serve_forever, args=(0.15,), name="term-page", daemon=True)
        worker.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            worker.join()
            server.pending.clear()
