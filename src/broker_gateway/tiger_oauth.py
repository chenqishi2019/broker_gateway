"""Local-only Tiger OAuth. The pinned SDK normally requests *all* advertised scopes."""
from __future__ import annotations

import os
import webbrowser
from importlib.metadata import version
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx

from .config import read_private
from .errors import AuthenticationRequired

_ISSUER = "https://openapi-oauth2.tigerfintech.com"
_SCOPES = "api.account:read api.basic:read api.trade:read"
_RENEW = "请在本机运行 login-tiger，仅授权老虎 PAPER 模拟账户的读取权限。"


def _check_token(token, client_id: str) -> None:
    if (token.issuer != _ISSUER or token.client_id != client_id or token.schema_version != 1
            or token.token_type.lower() != "bearer" or type(token.expires_at) is not int
            or not isinstance(token.access_token, str) or not token.access_token.strip()
            or not isinstance(token.scope, str) or sorted(token.scope.split()) != _SCOPES.split()):
        raise AuthenticationRequired(_RENEW)


def _session(directory: Path):
    if any(k.startswith("TIGEROPEN_") for k in os.environ) or version("tigeropen") != "3.9.5":
        raise AuthenticationRequired(_RENEW)
    from tigeropen import __VERSION__
    from tigeropen.auth.oauth2 import (
        OAuth2ClientRegistration, OAuth2SessionManager, OAuth2Token, OAuth2TokenStore,
    )

    if __VERSION__ != "3.9.5":
        raise AuthenticationRequired(_RENEW)
    home = directory / "tiger-oauth"
    for path in (directory, home, home / "clients", home / "tokens"):
        if path.is_symlink() or (path.exists() and (not path.is_dir() or path.stat().st_mode & 0o077)):
            raise AuthenticationRequired(_RENEW)
        path.mkdir(mode=0o700, exist_ok=True)

    class _PrivateStore(OAuth2TokenStore):
        # The SDK restricts permissions on writes but doesn't verify them on reads.
        def load_client_registration(self, issuer):
            data = read_private(Path(self._client_file(issuer)))
            registration = OAuth2ClientRegistration.from_dict(data)
            if registration and (registration.issuer != _ISSUER or not registration.client_id):
                raise AuthenticationRequired(_RENEW)
            return registration

        def load_token(self, client_id, expected_issuer=None):
            token = OAuth2Token.from_dict(read_private(Path(self._token_file(client_id))))
            if token is not None:
                _check_token(token, client_id)
            return token

    class _ReadSession(OAuth2SessionManager):
        def _metadata_of(self):
            metadata = super()._metadata_of()
            if (metadata.issuer != _ISSUER or metadata.token_endpoint != _ISSUER + "/oauth2/token"
                    or metadata.authorization_endpoint != _ISSUER + "/oauth2/authorize"
                    or metadata.registration_endpoint != _ISSUER + "/oauth2/register"
                    or not set(_SCOPES.split()).issubset(metadata.scopes_supported)):
                raise AuthenticationRequired(_RENEW)
            return metadata

        def _scopes(self):
            return _SCOPES

        def _exchange(self, form, requested_scopes, client_id):
            # SDK 3.9.5 follows redirects and silently fills a missing scope from
            # the request. Require an explicit grant for both code and refresh.
            response = httpx.post(self._metadata_of().token_endpoint, data=form, timeout=15,
                                  follow_redirects=False, trust_env=False)
            data = response.json()
            if (response.status_code != 200 or data.get("error") or not data.get("scope")
                    or type(data.get("expires_in")) is not int or data["expires_in"] <= 0):
                raise AuthenticationRequired(_RENEW)
            token = self._to_token(data, requested_scopes, client_id)
            _check_token(token, client_id)
            return token

        def get_access_token(self):
            try:
                return super().get_access_token()
            except Exception:
                raise AuthenticationRequired(_RENEW) from None

        def refresh_after_unauthorized(self, failed_access_token):
            # Returning None tells OAuth2Authentication to decline the retry
            # without logging the server exception or its traceback.
            try:
                return super().refresh_after_unauthorized(failed_access_token)
            except Exception:
                return None

    store = _PrivateStore(home=str(home), surface="broker-gateway")
    return _ReadSession(issuer=_ISSUER, store=store, client_name="Quant Broker Gateway (read only)")


def _open_browser(url: str) -> None:
    parsed = urlsplit(url)
    query = parse_qs(parsed.query)
    if (parsed._replace(query="").geturl() != _ISSUER + "/oauth2/authorize"
            or query.get("scope") != [_SCOPES] or query.get("code_challenge_method") != ["S256"]
            or not webbrowser.open(url)):
        raise AuthenticationRequired(_RENEW)


def login(directory: Path) -> None:
    """Explicit PKCE flow. Never print the authorization URL or server response."""
    try:
        _session(directory).login(_open_browser)
    except Exception:
        raise AuthenticationRequired("老虎只读授权未完成。请检查本机浏览器、网络和所选读取权限。") from None


def authentication(directory: Path):
    """Load an existing private read grant; never start a login from the service."""
    try:
        session = _session(directory)
        if session.status() is None:
            raise AuthenticationRequired(_RENEW)
        from tigeropen.auth.oauth2 import OAuth2Authentication
        return OAuth2Authentication(session)
    except Exception:
        raise AuthenticationRequired(_RENEW) from None
