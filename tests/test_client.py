import datetime
from unittest import mock

import pytest

from organizze_client import OrganizzeClient, OrganizzeError


def make_client():
    c = OrganizzeClient('me@example.com', 'token')
    resp = mock.Mock(ok=True, content=b'{}', status_code=200)
    resp.json.return_value = {'ok': True}
    c.session.request = mock.Mock(return_value=resp)
    return c


def call_args(c):
    args, kwargs = c.session.request.call_args
    return args[0], args[1], kwargs


def test_requires_credentials():
    with pytest.raises(ValueError):
        OrganizzeClient('', 'x')
    with pytest.raises(ValueError):
        OrganizzeClient('x', '')


def test_user_agent_and_auth():
    c = OrganizzeClient('me@example.com', 'token')
    assert 'me@example.com' in c.session.headers['User-Agent']
    assert c.session.auth.username == 'me@example.com'
    c2 = OrganizzeClient('me@example.com', 'token', user_agent='App (x@y.z)')
    assert c2.session.headers['User-Agent'] == 'App (x@y.z)'


def test_from_env(monkeypatch):
    monkeypatch.setenv('ORGANIZZE_EMAIL', 'a@b.c')
    monkeypatch.setenv('ORGANIZZE_API_KEY', 'k')
    assert OrganizzeClient.from_env().email == 'a@b.c'


def test_legacy_methods_keep_signature():
    c = make_client()
    c.get_credit_card_invoice(10, 20)
    method, url, _ = call_args(c)
    assert method == 'GET'
    assert url.endswith('/rest/v2/credit_cards/10/invoices/20/')
    c.get_transactions()
    assert call_args(c)[2]['params'] is None


def test_transactions_filters_and_dates():
    c = make_client()
    c.get_transactions(datetime.date(2026, 11, 1), '2026-11-30', account_id=7)
    _, url, kw = call_args(c)
    assert url.endswith('/transactions/')
    assert kw['params'] == {'start_date': '2026-11-01', 'end_date': '2026-11-30', 'account_id': 7}


def test_create_installments_and_tags():
    c = make_client()
    c.create_transaction('X', '2026-11-14', -6758, credit_card_id=1, installments=2, tags=['a'])
    method, _, kw = call_args(c)
    assert method == 'POST'
    body = kw['json']
    assert body['installments_attributes'] == {'periodicity': 'monthly', 'total': 2}
    assert body['tags'] == [{'name': 'a'}]
    assert 'account_id' not in body  # None values are dropped


def test_create_recurring():
    c = make_client()
    c.create_transaction('Gym', '2026-11-27', -11990, recurrence=True, periodicity='yearly')
    assert call_args(c)[2]['json']['recurrence_attributes'] == {'periodicity': 'yearly'}


def test_update_and_delete_series_flags():
    c = make_client()
    c.update_transaction(5, amount_cents=-100, update_future=True)
    method, url, kw = call_args(c)
    assert (method, kw['json']) == ('PUT', {'amount_cents': -100, 'update_future': True})
    c.delete_transaction(5, update_all=True)
    method, url, kw = call_args(c)
    assert (method, kw['json']) == ('DELETE', {'update_all': True})
    c.delete_transaction(5)
    assert call_args(c)[2]['json'] is None


def test_budgets_paths():
    c = make_client()
    c.get_budgets(2026, 8)
    assert call_args(c)[1].endswith('/budgets/2026/08')
    c.get_budgets(2026)
    assert call_args(c)[1].endswith('/budgets/2026')


def test_category_delete_replacement():
    c = make_client()
    c.delete_category(3, replacement_id=9)
    assert call_args(c)[2]['json'] == {'replacement_id': 9}


def test_transfer_body():
    c = make_client()
    c.create_transfer(1, 2, 1000, '2026-11-01', paid=True)
    _, url, kw = call_args(c)
    assert url.endswith('/transfers/')
    assert kw['json']['credit_account_id'] == 1 and kw['json']['amount_cents'] == 1000


def test_error_raises_organizze_error():
    c = make_client()
    resp = mock.Mock(ok=False, status_code=422, text='bad')
    resp.json.return_value = {'errors': {'name': ['não pode estar em branco']}}
    c.session.request.return_value = resp
    with pytest.raises(OrganizzeError) as e:
        c.create_account('')
    assert e.value.status_code == 422
    assert e.value.errors == {'name': ['não pode estar em branco']}
    assert isinstance(e.value, Exception)  # legacy `except Exception` still works
