import asyncio
from unittest.mock import AsyncMock, Mock

import pytest
from filelock import FileLock, Timeout

from broker_gateway import cli, tiger_oauth
from broker_gateway.config import Settings, read_private, secure_write
from broker_gateway.errors import AuthenticationRequired, GatewayError


PAPER = '12345678901234567'


def test_login_tiger(tmp_path, monkeypatch, capsys):
    settings = Settings(tmp_path)
    settings.data['broker'] = 'tiger'
    settings.save()
    prompt = Mock(return_value=PAPER)
    monkeypatch.setattr(cli.getpass, 'getpass', prompt)
    login = Mock()
    monkeypatch.setattr(tiger_oauth, 'login', login)
    broker = AsyncMock()
    monkeypatch.setattr(cli, 'make_broker', Mock(return_value=broker))
    args = cli.build_parser().parse_args(['--state-dir', str(tmp_path), 'login-tiger'])
    rows = [{'broker_account_id': PAPER, 'environment': 'SIMULATE'}]
    broker.list_accounts.side_effect = [[], rows, rows, AuthenticationRequired('expired')]
    with pytest.raises(AuthenticationRequired):
        asyncio.run(cli.run_command(args))
    assert not (tmp_path / 'tiger.json').exists()
    for _ in range(2):
        asyncio.run(cli.run_command(args))
    with pytest.raises(AuthenticationRequired):
        asyncio.run(cli.run_command(args))
    assert login.call_count == broker.list_accounts.await_count == 4
    assert prompt.call_count == 2
    assert read_private(tmp_path / 'tiger.json') == {'auth': 'oauth2', 'paper_account': PAPER}
    assert not settings.load()['accounts'] and not settings.credentials_path.exists()
    assert PAPER not in capsys.readouterr().out


@pytest.mark.parametrize('case', ['channel', 'invalid', 'signed', 'denied', 'busy', 'changed'])
def test_refuses_unsafe_login(case, tmp_path, monkeypatch):
    settings = Settings(tmp_path)
    settings.data['broker'] = 'futu' if case == 'channel' else 'tiger'
    if case == 'changed':
        settings.data['accounts'] = {'ref': {'broker_account_id': 'other'}}
    settings.save()
    path = tmp_path / 'tiger.json'
    original = {'private_key': 'fixture'} if case == 'signed' else {}
    if original:
        secure_write(path, original)
    monkeypatch.setattr(cli.getpass, 'getpass', Mock(return_value='123' if case == 'invalid' else PAPER))
    login = Mock(side_effect=AuthenticationRequired('denied'))
    monkeypatch.setattr(tiger_oauth, 'login', login)
    args = cli.build_parser().parse_args(['--state-dir', str(tmp_path), 'login-tiger'])
    with FileLock(tmp_path / ('gateway.lock' if case == 'busy' else 'test.lock')):
        with pytest.raises(Timeout if case == 'busy' else (AuthenticationRequired, GatewayError)):
            asyncio.run(cli.run_command(args))
    assert login.call_count == int(case == 'denied')
    assert read_private(path) == original
