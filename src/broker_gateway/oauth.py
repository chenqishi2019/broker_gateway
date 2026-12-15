"""Futunn public-client PKCE; all tokens and callbacks remain on the user's host."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import secrets
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx

from .config import read_private, secure_write
from .errors import AuthenticationRequired, GatewayError

FUTU_HOST = "https://webapi.futunn.com"
CALLBACK = "http://localhost:60355/callback"


class CallbackHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        query = parse_qs(urlsplit(self.path).query)
        valid = urlsplit(self.path).path == "/callback" and secrets.compare_digest(query.get("state", [""])[0], self.server.oauth_state)
        if valid and query.get("code"):
            self.server.oauth_code = query["code"][0]
            body = b"Authorization received. Return to broker-gateway."
            self.send_response(200)
        else:
            body = b"Invalid authorization callback."
            self.send_response(400)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        # Callback query contains a one-time OAuth code; never log it.
        return


class OAuthSession:
    def __init__(self, settings, client: httpx.AsyncClient | None = None):
        self.path = settings.oauth_path
        self.client = client or httpx.AsyncClient(timeout=15, follow_redirects=False)
        self.lock = asyncio.Lock()
        self._scopes: frozenset[str] = frozenset()

    def trade_permissions(self) -> dict:
        """Summarize the most recent request's token without exposing account IDs."""
        scopes = self._scopes
        account_scope = "unspecified"
        if "accid:*" in scopes:
            account_scope = "all_authorized"
        elif any(item.startswith("accid:") and item[6:].isdigit() for item in scopes):
            account_scope = "specified"
        return {
            "quote_read": "quote:read" in scopes if scopes else None,
            "quote_write": "quote:write" in scopes if scopes else None,
            "trade_read": "trade:read" in scopes if scopes else None,
            "trade_write": "trade:write" in scopes if scopes else None,
            "account_scope": account_scope,
        }

    def quote_only_login(self) -> bool:
        """Identify the tested login profile, independently of local trade approval."""
        return "quote:read" in self._scopes and self._scopes <= {"quote:read", "quote:write"}

    async def register(self) -> dict:
        data = read_private(self.path)
        if not data.get("client_id"):
            response = await self.client.post(f"{FUTU_HOST}/oauth2/register", json={
                "redirect_uris": [CALLBACK], "token_endpoint_auth_method": "none",
                "grant_types": ["authorization_code", "refresh_token"],
                "response_types": ["code"], "client_name": "User-owned Quant Broker Gateway",
            })
            if response.status_code != 200 and response.status_code != 201:
                raise AuthenticationRequired("OAuth client registration failed")
            result = response.json()
            data = {"client_id": result["client_id"]}
            secure_write(self.path, data)
        return data

    def save_tokens(self, data: dict, tokens: dict, initial: bool = False) -> None:
        if not tokens.get("access_token"):
            raise AuthenticationRequired("broker authorization must be renewed locally")
        data.update(access_token=tokens["access_token"], expires_at=time.time() + int(tokens.get("expires_in", 7200)), scope=tokens.get("scope", ""))
        if initial:
            if not tokens.get("refresh_token"):
                raise AuthenticationRequired("missing broker refresh token")
            data.update(refresh_token=tokens["refresh_token"], refresh_expires_at=time.time() + 14 * 86400)
        secure_write(self.path, data)

    async def access_token(self) -> str:
        async with self.lock:
            self._scopes = frozenset()
            data = read_private(self.path)
            if not data.get("access_token") or data.get("expires_at", 0) <= time.time() + 60:
                if not data.get("refresh_token") or data.get("refresh_expires_at", 0) <= time.time():
                    raise AuthenticationRequired("run login-futu locally to authorize the broker")
                response = await self.client.post(f"{FUTU_HOST}/oauth2/token", data={
                    "grant_type": "refresh_token", "refresh_token": data["refresh_token"], "client_id": data["client_id"],
                })
                if response.status_code != 200:
                    raise AuthenticationRequired("broker authorization must be renewed locally")
                self.save_tokens(data, response.json())
            scope = data.get("scope")
            if isinstance(scope, str):
                self._scopes = frozenset(scope.split())
            return data["access_token"]

    async def login(self) -> None:
        data = await self.register()
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        url = f"{FUTU_HOST}/oauth2/authorize/confirm?" + urlencode({
            "client_id": data["client_id"], "code_challenge": challenge,
            "code_challenge_method": "S256", "redirect_uri": CALLBACK,
            "response_type": "code", "state": state,
        })
        server = HTTPServer(("127.0.0.1", 60355), CallbackHandler)
        server.oauth_state, server.oauth_code, server.timeout = state, None, 1
        try:
            print("在券商官方页面选择账户和权限；令牌只保存到本机。")
            print("若浏览器没有打开，请在本机浏览器访问：", url)
            webbrowser.open(url)
            deadline = time.monotonic() + 600
            while server.oauth_code is None and time.monotonic() < deadline:
                await asyncio.to_thread(server.handle_request)
            if server.oauth_code is None:
                raise GatewayError("broker authorization timed out")
            response = await self.client.post(f"{FUTU_HOST}/oauth2/token", data={
                "grant_type": "authorization_code", "code": server.oauth_code,
                "client_id": data["client_id"], "redirect_uri": CALLBACK, "code_verifier": verifier,
            })
            if response.status_code != 200:
                raise AuthenticationRequired("broker authorization exchange failed")
            self.save_tokens(data, response.json(), initial=True)
        finally:
            server.server_close()
