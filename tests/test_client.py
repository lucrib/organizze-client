import datetime
from unittest import mock

import pytest
import requests

from organizze_client import OrganizzeClient, OrganizzeError

BASE = 'https://api.organizze.com.br/rest/v2/'


def fake_response(status=200, body=None, links=None):
    r = mock.Mock()
    r.status_code = status
    r.ok = 200 <= status < 400
    r.content = b'' if body is None else b'x'
    r.json.return_value = body
    r.links = links or {}
    r.text = str(body)
    return r


@pytest.fixture
def client():
    c = OrganizzeClient('me@example.com', 'token')
    c.session.request = mock.Mock(return_value=fake_response(body={'ok': True}))
    return c


def last_call(c):
    args, kwargs = c.session.request.call_args
    return args[0], args[1][len(BASE):], kwargs


# ----------------------------------------------------------------- contract
# Every operation of the official spec (developers.organizze.com.br, v2.0.0):
# (operationId, client call, HTTP method, path)
OPERATIONS = [
    ('listAccounts', lambda c: c.list_accounts(), 'GET', 'accounts'),
    ('createAccount', lambda c: c.create_account('Itaú'), 'POST', 'accounts'),
    ('getAccount', lambda c: c.get_account(1), 'GET', 'accounts/1'),
    ('updateAccount', lambda c: c.update_account(1, name='X'), 'PUT', 'accounts/1'),
    ('deleteAccount', lambda c: c.delete_account(1), 'DELETE', 'accounts/1'),
    ('archiveAccount', lambda c: c.archive_account(1), 'PUT', 'accounts/1/archive'),
    ('unarchiveAccount', lambda c: c.unarchive_account(1), 'PUT', 'accounts/1/unarchive'),
    ('listCreditCards', lambda c: c.list_credit_cards(), 'GET', 'credit_cards'),
    ('createCreditCard', lambda c: c.create_credit_card('Visa', 7, 30), 'POST', 'credit_cards'),
    ('getCreditCard', lambda c: c.get_credit_card(2), 'GET', 'credit_cards/2'),
    ('updateCreditCard', lambda c: c.update_credit_card(2, name='V'), 'PUT', 'credit_cards/2'),
    ('deleteCreditCard', lambda c: c.delete_credit_card(2), 'DELETE', 'credit_cards/2'),
    ('archiveCreditCard', lambda c: c.archive_credit_card(2), 'PUT', 'credit_cards/2/archive'),
    ('unarchiveCreditCard', lambda c: c.unarchive_credit_card(2), 'PUT', 'credit_cards/2/unarchive'),
    ('listInvoices', lambda c: c.list_invoices(2), 'GET', 'credit_cards/2/invoices'),
    ('getInvoice', lambda c: c.get_invoice(2, 3), 'GET', 'credit_cards/2/invoices/3'),
    ('listInvoicePayments', lambda c: c.list_invoice_payments(2, 3), 'GET',
     'credit_cards/2/invoices/3/payments'),
    ('createInvoicePayment', lambda c: c.create_invoice_payment(2, 3, 100), 'POST',
     'credit_cards/2/invoices/3/payments'),
    ('listTransactions', lambda c: c.list_transactions(page=1), 'GET', 'transactions'),
    ('createTransaction', lambda c: c.create_transaction('X', '2026-12-01', -1), 'POST', 'transactions'),
    ('getTransaction', lambda c: c.get_transaction(4), 'GET', 'transactions/4'),
    ('updateTransaction', lambda c: c.update_transaction(4, paid=True), 'PUT', 'transactions/4'),
    ('deleteTransaction', lambda c: c.delete_transaction(4), 'DELETE', 'transactions/4'),
    ('listOccurrences', lambda c: c.list_occurrences(4, page=1), 'GET', 'transactions/4/occurrences'),
    ('listTransfers', lambda c: c.list_transfers(page=1), 'GET', 'transfers'),
    ('createTransfer', lambda c: c.create_transfer(debit_account_id=1, credit_account_id=2, amount_cents=100,
                                                   date='2026-12-01'), 'POST', 'transfers'),
    ('getTransfer', lambda c: c.get_transfer(5), 'GET', 'transfers/5'),
    ('updateTransfer', lambda c: c.update_transfer(5, notes='n'), 'PUT', 'transfers/5'),
    ('deleteTransfer', lambda c: c.delete_transfer(5), 'DELETE', 'transfers/5'),
    ('listCategories', lambda c: c.list_categories(), 'GET', 'categories'),
    ('createCategory', lambda c: c.create_category('SEO'), 'POST', 'categories'),
    ('listCategoryColors', lambda c: c.list_category_colors(), 'GET', 'categories/colors'),
    ('getCategory', lambda c: c.get_category(6), 'GET', 'categories/6'),
    ('updateCategory', lambda c: c.update_category(6, name='M'), 'PUT', 'categories/6'),
    ('deleteCategory', lambda c: c.delete_category(6), 'DELETE', 'categories/6'),
    ('listBudgets', lambda c: c.list_budgets(), 'GET', 'budgets'),
    ('listBudgetsByYear', lambda c: c.list_budgets_by_year(2026), 'GET', 'budgets/2026'),
    ('listBudgetsByMonth', lambda c: c.list_budgets_by_month(2026, 8), 'GET', 'budgets/2026/08'),
    ('getBalances', lambda c: c.get_balances(), 'GET', 'balances'),
    ('listAccountConnections', lambda c: c.list_account_connections(), 'GET', 'account_connections'),
    ('createAccountConnection', lambda c: c.create_account_connection('p1'), 'POST', 'account_connections'),
    ('updateAccountConnection', lambda c: c.update_account_connection(7, pluggy_item_id='i'), 'PUT',
     'account_connections/7'),
    ('deleteAccountConnection', lambda c: c.delete_account_connection(7), 'DELETE', 'account_connections/7'),
    ('listInstitutions', lambda c: c.list_institutions(), 'GET', 'institutions'),
    ('listUsers', lambda c: c.list_users(), 'GET', 'users'),
    ('getUser', lambda c: c.get_user(8), 'GET', 'users/8'),
    ('listEntities', lambda c: c.list_entities(), 'GET', 'entities'),
    ('getEntity', lambda c: c.get_entity(9), 'GET', 'entities/9'),
    ('getStatus', lambda c: c.get_status(), 'GET', 'status'),
]


def test_every_spec_operation_is_covered():
    assert len(OPERATIONS) == 49
    assert len({op[0] for op in OPERATIONS}) == 49


@pytest.mark.parametrize('operation_id,call,method,path', OPERATIONS, ids=[o[0] for o in OPERATIONS])
def test_operation_hits_spec_route(client, operation_id, call, method, path):
    assert call(client) == {'ok': True}
    assert last_call(client)[:2] == (method, path)


# -------------------------------------------------------------------- setup
def test_requires_credentials():
    with pytest.raises(ValueError):
        OrganizzeClient('', 'x')
    with pytest.raises(ValueError):
        OrganizzeClient('x', '')


def test_auth_user_agent_and_repr():
    c = OrganizzeClient('me@example.com', 'secret')
    assert c.session.auth.username == 'me@example.com'
    assert 'me@example.com' in c.session.headers['User-Agent']
    assert 'secret' not in repr(c)
    c2 = OrganizzeClient('me@example.com', 'secret', user_agent='App (x@y.z)')
    assert c2.session.headers['User-Agent'] == 'App (x@y.z)'


def test_from_env(monkeypatch):
    monkeypatch.setenv('ORGANIZZE_EMAIL', 'a@b.c')
    monkeypatch.setenv('ORGANIZZE_API_KEY', 'k')
    assert OrganizzeClient.from_env().email == 'a@b.c'


def test_custom_base_url(client):
    client.base_url = 'http://localhost:8000/rest/v2/'
    client.list_accounts()
    assert client.session.request.call_args.args[1] == 'http://localhost:8000/rest/v2/accounts'


# ------------------------------------------------------------- parameters
def test_none_values_are_dropped_and_dates_formatted(client):
    client.list_transactions(datetime.date(2026, 11, 1), '2026-11-30', account_id=7, page=2)
    params = last_call(client)[2]['params']
    assert params == {'start_date': '2026-11-01', 'end_date': '2026-11-30', 'account_id': 7, 'page': 2}
    client.list_invoices(2)
    assert last_call(client)[2]['params'] is None


def test_create_transaction_installments_and_tags(client):
    client.create_transaction('Shoes', '2026-11-14', -6758, credit_card_id=1, installments=2,
                              tags=['a', {'name': 'b'}])
    body = last_call(client)[2]['json']
    assert body['installments_attributes'] == {'periodicity': 'monthly', 'total': 2}
    assert body['tags'] == [{'name': 'a'}, {'name': 'b'}]
    assert 'account_id' not in body


def test_create_transaction_recurrence_and_validation(client):
    client.create_transaction('Gym', '2026-11-27', -11990, recurrence=True, periodicity='yearly')
    assert last_call(client)[2]['json']['recurrence_attributes'] == {'periodicity': 'yearly'}
    with pytest.raises(ValueError):
        client.create_transaction('X', '2026-11-27', -1, installments=2, recurrence=True)
    with pytest.raises(ValueError):
        client.create_transaction('X', '2026-11-27', -1, recurrence=True, periodicity='daily')


def test_update_and_delete_series_scope(client):
    client.update_transaction(5, amount_cents=-100, update_future=True)
    assert last_call(client)[2]['json'] == {'amount_cents': -100, 'update_future': True}
    client.delete_transaction(5, update_all=True)
    assert last_call(client)[2]['json'] == {'update_all': True}
    client.delete_transaction(5)
    assert last_call(client)[2]['json'] is None


def test_transfer_direction(client):
    client.create_transfer(debit_account_id=1, credit_account_id=2, amount_cents=1000, date='2026-12-01')
    body = last_call(client)[2]['json']
    assert (body['debit_account_id'], body['credit_account_id']) == (1, 2)


def test_transfer_rejects_positional_accounts(client):
    # older versions took (credit, debit) positionally: fail loudly instead of reversing money
    with pytest.raises(TypeError):
        client.create_transfer(1, 2, 1000, '2026-12-01')


def test_delete_category_replacement_goes_in_query(client):
    client.delete_category(3, replacement_id=9)
    _, _, kw = last_call(client)
    assert kw['params'] == {'replacement_id': 9} and kw['json'] is None


def test_archive_sends_empty_body(client):
    client.archive_account(1)
    assert last_call(client)[2]['json'] == {}


def test_invoice_payment_body(client):
    client.create_invoice_payment(2, 3, 1716487, date='2026-12-07', account_id=10)
    assert last_call(client)[2]['json'] == {'amount_cents': 1716487, 'date': '2026-12-07', 'account_id': 10}


def test_balances_periodicity(client):
    client.get_balances('2026-01-01', '2026-12-31', periodicity='monthly')
    assert last_call(client)[2]['params']['periodicity'] == 'monthly'
    with pytest.raises(ValueError):
        client.get_balances(periodicity='hourly')


def test_account_connection_wraps_body(client):
    client.create_account_connection('acc', organizze_account_id=1)
    assert last_call(client)[2]['json'] == {
        'account_connection': {'pluggy_account_id': 'acc', 'organizze_account_id': 1}}
    client.update_account_connection(7, disconnected_at=None)
    assert last_call(client)[2]['json'] == {'account_connection': {'disconnected_at': None}}


def sent_requests(c, call):
    """Runs ``call`` through the real requests machinery and returns the prepared requests."""
    sent = []

    def send(adapter, request, **kwargs):
        sent.append(request)
        r = requests.Response()
        r.status_code, r._content, r.url = 200, b'{}', request.url
        return r

    with mock.patch.object(requests.adapters.HTTPAdapter, 'send', send):
        call(c)
    return sent


def test_status_with_key_sends_no_credentials():
    c = OrganizzeClient('me@example.com', 'secret')
    (req,) = sent_requests(c, lambda c: c.get_status(key='shared'))
    assert 'Authorization' not in req.headers
    assert req.headers['User-Agent'] == c.user_agent
    assert req.url.endswith('/status?key=shared')


def test_regular_calls_send_credentials():
    c = OrganizzeClient('me@example.com', 'secret')
    (req,) = sent_requests(c, lambda c: c.get_status())
    assert req.headers['Authorization'].startswith('Basic ')


def test_institutions_conditional_request(client):
    client.session.request.return_value = fake_response(status=304)
    assert client.list_institutions(etag='"abc"') is None
    assert last_call(client)[2]['headers'] == {'If-None-Match': '"abc"'}


def test_find_invoice(client):
    client.session.request.return_value = fake_response(body=[
        {'id': 1, 'date': '2026-11-07'}, {'id': 2, 'date': '2026-12-07'}])
    assert client.find_invoice(9, datetime.date(2026, 12, 7))['id'] == 2
    assert last_call(client)[2]['params'] == {'start_date': '2026-01-01', 'end_date': '2026-12-31'}
    assert client.find_invoice(9, '2026-01-07') is None


# --------------------------------------------------------------- pagination
# The real API always sends rel="next" (even after the last page) and builds a
# malformed URL when there is a query string, e.g.
# transfers?start_date=2026-11-01&end_date=2026-11-30?end_date=...&page=2
BROKEN_NEXT = {'next': {'url': BASE + 'transfers?start_date=x?start_date=x&page=2'}}


def test_pagination_requests_pages_until_empty(client):
    client.session.request.side_effect = [
        fake_response(body=[{'id': 1}], links=BROKEN_NEXT),
        fake_response(body=[{'id': 2}], links=BROKEN_NEXT),
        fake_response(body=[], links=BROKEN_NEXT),
    ]
    assert client.list_transactions('2026-11-01') == [{'id': 1}, {'id': 2}]
    calls = client.session.request.call_args_list
    assert [c.kwargs['params']['page'] for c in calls] == [1, 2, 3]
    assert all(c.args[1] == BASE + 'transactions' for c in calls)  # never the broken link
    assert all(c.kwargs['params']['start_date'] == '2026-11-01' for c in calls)


def test_pagination_stops_without_next_link(client):
    client.session.request.return_value = fake_response(body=[{'id': 1}])
    assert client.list_occurrences(4) == [{'id': 1}]
    assert client.session.request.call_count == 1


def test_pagination_stops_when_page_repeats(client):
    client.session.request.return_value = fake_response(body=[{'id': 1}], links=BROKEN_NEXT)
    assert client.list_transfers() == [{'id': 1}]
    assert client.session.request.call_count == 2


def test_pagination_has_a_safety_cap(client):
    client.MAX_PAGES = 3
    client.session.request.side_effect = [
        fake_response(body=[{'id': n}], links=BROKEN_NEXT) for n in range(4)]
    with pytest.raises(OrganizzeError, match='exceeded 3 pages'):
        client.list_transactions()


def test_pagination_exactly_at_the_cap_is_fine(client):
    client.MAX_PAGES = 3
    client.session.request.side_effect = [
        fake_response(body=[{'id': n}], links=BROKEN_NEXT) for n in range(3)] + [fake_response(body=[])]
    assert len(client.list_transactions()) == 3


def test_pagination_stops_on_empty_body(client):
    client.session.request.side_effect = [
        fake_response(body=[{'id': 1}], links=BROKEN_NEXT), fake_response(status=204)]
    assert client.list_transactions() == [{'id': 1}]


def fake_api(items, page_size, shuffle_ties=False):
    """Serves ``items`` like the real API: filtered by date, newest first, ``page_size``
    per page. With ``shuffle_ties`` the order of same-date items changes on every request,
    as the real API does, so walking pages repeats some items and skips others."""
    calls = []

    def request(method, url, params=None, **kwargs):
        calls.append(dict(params))
        start = params.get('start_date', '0000-00-00')
        end = params.get('end_date', '9999-99-99')
        page = params['page']
        rows = [i for i in items if start <= i['date'] <= end]
        flip = shuffle_ties and len(calls) % 2 == 0
        rows.sort(key=lambda i: (i['date'], -i['id'] if flip else i['id']), reverse=True)
        batch = rows[(page - 1) * page_size:page * page_size]
        return fake_response(body=batch, links=BROKEN_NEXT)
    return request, calls


def tx(id, date):
    return {'id': id, 'date': date}


def test_naive_paging_of_unstable_pages_loses_items(client):
    """Documents the API bug the date windows work around."""
    items = [tx(n, '2026-11-%02d' % (1 + n // 4)) for n in range(12)]  # 4 per day
    client.session.request.side_effect, _ = fake_api(items, page_size=5, shuffle_ties=True)
    got = client._list('transactions', {'start_date': '2026-11-01', 'end_date': '2026-11-03'})
    assert sorted(i['id'] for i in got) != list(range(12))


def test_date_range_is_split_until_each_window_fits_in_a_page(client):
    items = [tx(n, '2026-11-%02d' % (1 + n // 4)) for n in range(40)]  # 4 per day, 10 days
    client.session.request.side_effect, calls = fake_api(items, page_size=5, shuffle_ties=True)
    got = client.list_transactions('2026-11-01', '2026-11-10')
    assert sorted(i['id'] for i in got) == list(range(40))  # nothing repeated or lost
    assert [i['date'] for i in got] == sorted((i['date'] for i in got), reverse=True)
    assert all(c['page'] in (1, 2) for c in calls)  # never relies on page 3+
    assert all(c['start_date'] <= c['end_date'] for c in calls)


def test_range_that_fits_costs_two_requests_then_one_once_page_size_is_known(client):
    items = [tx(n, '2026-11-%02d' % (1 + n)) for n in range(8)]
    client.session.request.side_effect, calls = fake_api(items, page_size=5)
    assert len(client.list_transfers('2026-11-01', '2026-11-30')) == 8
    assert client._page_size == 5
    calls.clear()
    assert len(client.list_transfers('2026-11-01', '2026-11-03')) == 3
    assert len(calls) == 1


def test_date_objects_are_accepted_for_windows(client):
    items = [tx(n, '2026-11-%02d' % (1 + n)) for n in range(8)]
    client.session.request.side_effect, calls = fake_api(items, page_size=5)
    got = client.list_transactions(datetime.date(2026, 11, 1), datetime.date(2026, 11, 30))
    assert len(got) == 8
    assert {c['start_date'] for c in calls} >= {'2026-11-01'}


def test_single_day_over_a_page_falls_back_to_paging_with_warning(client):
    items = [tx(n, '2026-11-05') for n in range(7)]
    client.session.request.side_effect, _ = fake_api(items, page_size=5)
    with pytest.warns(UserWarning, match='more than 5 items on 2026-11-05'):
        got = client.list_transactions('2026-11-05', '2026-11-05')
    assert sorted(i['id'] for i in got) == list(range(7))


def test_paging_drops_repeated_ids(client):
    client.session.request.side_effect = [
        fake_response(body=[{'id': 1}, {'id': 2}], links=BROKEN_NEXT),
        fake_response(body=[{'id': 2}, {'id': 3}], links=BROKEN_NEXT),
        fake_response(body=[], links=BROKEN_NEXT),
    ]
    assert client.list_occurrences(9) == [{'id': 1}, {'id': 2}, {'id': 3}]


def test_single_page_when_page_given(client):
    client.session.request.return_value = fake_response(body=[{'id': 1}], links={'next': {'url': 'x'}})
    assert client.list_transfers(page=1) == [{'id': 1}]
    assert client.session.request.call_count == 1


# ------------------------------------------------------------------- errors
@pytest.mark.parametrize('status,body,errors', [
    (401, {'error': 'Não autorizado'}, {}),
    (403, {'error': 'Esta API Key é somente leitura'}, {}),
    (404, {'error': 'registro não encontrado'}, {}),
    (422, {'errors': {'name': ['não pode estar em branco']}}, {'name': ['não pode estar em branco']}),
])
def test_errors_raise_organizze_error(client, status, body, errors):
    client.session.request.return_value = fake_response(status=status, body=body)
    with pytest.raises(OrganizzeError) as e:
        client.create_account('')
    assert e.value.status_code == status
    assert e.value.errors == errors


def test_error_without_json_body(client):
    r = fake_response(status=500)
    r.json.side_effect = ValueError
    r.text = 'boom'
    client.session.request.return_value = r
    with pytest.raises(OrganizzeError, match='500: boom'):
        client.list_accounts()


# ------------------------------------------------------------- body rules
def test_update_can_clear_fields_with_none(client):
    client.update_category(6, parent_id=None)
    assert last_call(client)[2]['json'] == {'parent_id': None}
    client.update_transaction(4, notes=None)
    assert last_call(client)[2]['json'] == {'notes': None}  # scope flags omitted when not given
    client.update_credit_card(2, name='V')
    assert last_call(client)[2]['json'] == {'name': 'V'}


def test_create_omits_unset_optionals_but_keeps_explicit_fields(client):
    client.create_account('Itaú', default=None)
    assert last_call(client)[2]['json'] == {'name': 'Itaú', 'type': 'checking', 'default': None}


def test_nested_and_datetime_values_are_serialized(client):
    when = datetime.datetime(2026, 12, 1, 10, 30, tzinfo=datetime.timezone.utc)
    client.update_account_connection(7, disconnected_at=when)
    assert last_call(client)[2]['json'] == {
        'account_connection': {'disconnected_at': '2026-12-01T10:30:00+00:00'}}
    client.update_transaction(4, date=datetime.date(2026, 12, 7))
    assert last_call(client)[2]['json'] == {'date': '2026-12-07'}


def test_if_modified_since_is_an_http_date(client):
    client.list_institutions(if_modified_since=datetime.datetime(2026, 11, 1, 12, 0))
    assert last_call(client)[2]['headers'] == {'If-Modified-Since': 'Sun, 01 Nov 2026 12:00:00 GMT'}
    client.list_institutions(if_modified_since=datetime.date(2026, 11, 1))
    assert last_call(client)[2]['headers'] == {'If-Modified-Since': 'Sun, 01 Nov 2026 00:00:00 GMT'}
    client.list_institutions(if_modified_since='Sun, 01 Nov 2026 00:00:00 GMT')
    assert last_call(client)[2]['headers'] == {'If-Modified-Since': 'Sun, 01 Nov 2026 00:00:00 GMT'}


def test_periodicity_only_matters_for_series(client):
    client.create_transaction('Coffee', '2026-12-01', -500, periodicity=None)
    assert 'recurrence_attributes' not in last_call(client)[2]['json']
