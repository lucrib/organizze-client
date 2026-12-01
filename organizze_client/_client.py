"""Python client for the Organizze REST API v2 (spec 2.0.0).

Official reference: https://developers.organizze.com.br/

Conventions of the API:

* HTTP Basic auth: account email + API key. A ``User-Agent`` is mandatory.
* Money is always in integer cents (``amount_cents``). Expenses are negative.
* Dates are ``YYYY-MM-DD`` strings (``datetime.date`` objects are accepted too).
* Lists of transactions, transfers and occurrences are paginated through the
  ``Link`` header. Without ``page`` the client follows every page.
* Read-only API keys get ``403`` on any write.
"""
import datetime
import os
from urllib.parse import urljoin

import requests
from requests.auth import HTTPBasicAuth

PERIODICITIES = ('monthly', 'yearly', 'weekly', 'biweekly', 'bimonthly', 'trimonthly')
BALANCE_PERIODICITIES = ('daily', 'weekly', 'monthly', 'yearly')
ACCOUNT_TYPES = ('checking', 'savings', 'other', 'credit_card')


class OrganizzeError(Exception):
    """Raised when the API answers with an error status.

    ``status_code`` is the HTTP status and ``errors`` the field errors of a
    ``422`` (``{"name": ["não pode estar em branco"]}``).
    """

    def __init__(self, message, status_code=None, errors=None, response=None):
        super().__init__(message)
        self.status_code = status_code
        self.errors = errors or {}
        self.response = response


def _fmt(value):
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.strftime('%Y-%m-%d')
    return value


def _clean(data):
    """Drops ``None`` values and formats dates (top level only)."""
    return {k: _fmt(v) for k, v in data.items() if v is not None}


def _tags(tags):
    if tags is None:
        return None
    return [t if isinstance(t, dict) else {'name': t} for t in tags]


def _series(installments, recurrence, periodicity):
    data = {}
    if installments and recurrence:
        raise ValueError('Use either installments or recurrence, not both.')
    if periodicity not in PERIODICITIES:
        raise ValueError(f'periodicity must be one of {PERIODICITIES}.')
    if installments:
        data['installments_attributes'] = {'periodicity': periodicity, 'total': installments}
    if recurrence:
        data['recurrence_attributes'] = {'periodicity': periodicity}
    return data


class OrganizzeClient:
    BASE_URL = 'https://api.organizze.com.br/rest/v2/'
    CONTENT_TYPE = {'Content-Type': 'application/json; charset=utf-8'}

    def __init__(self, email, token, user_agent=None, timeout=30, base_url=None):
        if not email:
            raise ValueError('Missing email.')
        if not token:
            raise ValueError('Missing auth token.')
        self.email = email
        self.token = token
        self.timeout = timeout
        self.base_url = base_url or self.BASE_URL
        self.user_agent = user_agent or f'Organizze Python Client ({self.email})'
        self.session = requests.Session()
        self.session.auth = HTTPBasicAuth(username=self.email, password=self.token)
        self.session.headers.update(self.CONTENT_TYPE)
        self.session.headers.update({'User-Agent': self.user_agent})

    @classmethod
    def from_env(cls, email_var='ORGANIZZE_EMAIL', token_var='ORGANIZZE_API_KEY', **kwargs):
        """Builds a client from environment variables."""
        return cls(os.environ.get(email_var), os.environ.get(token_var), **kwargs)

    def __str__(self):
        return f'{self.__class__.__name__}[{self.user_agent}]'

    def __repr__(self):
        return f'{self.__class__.__name__}(email={self.email}, token=***)'

    # ================================================================== core
    def url_for(self, path):
        return urljoin(self.base_url, path.lstrip('/'))

    def _send(self, method, url, params=None, json=None, headers=None, auth=True):
        kwargs = dict(params=_clean(params) or None if params else None,
                      json=_clean(json) if json is not None else None,
                      headers=headers, timeout=self.timeout)
        if not auth:
            kwargs['auth'] = None
        r = self.session.request(method, url, **kwargs)
        if r.ok or r.status_code == 304:
            return r
        try:
            body = r.json()
        except ValueError:
            body = {}
        errors = body.get('errors') if isinstance(body, dict) else None
        message = (body.get('error') if isinstance(body, dict) else None) or errors or r.text
        raise OrganizzeError(f'{r.status_code}: {message}', status_code=r.status_code,
                             errors=errors, response=r)

    def _request(self, method, path, params=None, json=None, **kwargs):
        r = self._send(method, self.url_for(path), params=params, json=json, **kwargs)
        if r.status_code == 304 or not r.content:
            return None
        return r.json()

    MAX_PAGES = 500

    def _list(self, path, params=None, page=None):
        """GET a paginated list: one ``page``, or every page.

        The API's ``Link`` header can't be followed as-is: it always carries a
        ``rel="next"`` (even after the last page) and its URL is malformed when
        the request has a query string. So pages are requested by number until
        an empty page, a page without ``rel="next"``, or a repeated page.
        """
        params = dict(params or {})
        if page is not None:
            params['page'] = page
            return self._request('GET', path, params=params)
        items, previous = [], None
        for number in range(1, self.MAX_PAGES + 1):
            r = self._send('GET', self.url_for(path), params=dict(params, page=number))
            batch = r.json() or []
            if not batch or batch == previous:
                break
            items.extend(batch)
            if 'next' not in r.links:
                break
            previous = batch
        else:
            raise OrganizzeError(f'Pagination of {path} exceeded {self.MAX_PAGES} pages.')
        return items

    def _get(self, path, params=None):
        return self._request('GET', path, params=params)

    def _post(self, path, data):
        return self._request('POST', path, json=data)

    def _put(self, path, data=None):
        return self._request('PUT', path, json=data if data is not None else {})

    def _delete(self, path, data=None, params=None):
        return self._request('DELETE', path, params=params, json=data)

    # ============================================================== accounts
    def list_accounts(self):
        return self._get('accounts')

    def get_account(self, account_id):
        return self._get(f'accounts/{account_id}')

    def create_account(self, name, type='checking', description=None, institution_id=None,
                       institution_name=None, **fields):
        """``type``: ``checking``, ``savings``, ``other`` or ``credit_card``."""
        return self._post('accounts', dict(name=name, type=type, description=description,
                                           institution_id=institution_id,
                                           institution_name=institution_name, **fields))

    def update_account(self, account_id, **fields):
        return self._put(f'accounts/{account_id}', fields)

    def delete_account(self, account_id):
        return self._delete(f'accounts/{account_id}')

    def archive_account(self, account_id):
        return self._put(f'accounts/{account_id}/archive')

    def unarchive_account(self, account_id):
        return self._put(f'accounts/{account_id}/unarchive')

    # ========================================================== credit cards
    def list_credit_cards(self):
        return self._get('credit_cards')

    def get_credit_card(self, credit_card_id):
        return self._get(f'credit_cards/{credit_card_id}')

    def create_credit_card(self, name, due_day, closing_day, limit_cents=None, card_network=None,
                           **fields):
        return self._post('credit_cards', dict(name=name, due_day=due_day, closing_day=closing_day,
                                               limit_cents=limit_cents, card_network=card_network,
                                               **fields))

    def update_credit_card(self, credit_card_id, update_invoices_since=None, **fields):
        """``update_invoices_since``: date from which invoices follow new due/closing days."""
        fields['update_invoices_since'] = update_invoices_since
        return self._put(f'credit_cards/{credit_card_id}', fields)

    def delete_credit_card(self, credit_card_id):
        return self._delete(f'credit_cards/{credit_card_id}')

    def archive_credit_card(self, credit_card_id):
        return self._put(f'credit_cards/{credit_card_id}/archive')

    def unarchive_credit_card(self, credit_card_id):
        return self._put(f'credit_cards/{credit_card_id}/unarchive')

    # ============================================================== invoices
    def list_invoices(self, credit_card_id, start_date=None, end_date=None):
        """Defaults to the current year. The list does not embed transactions/payments."""
        return self._get(f'credit_cards/{credit_card_id}/invoices',
                         params=dict(start_date=start_date, end_date=end_date))

    def get_invoice(self, credit_card_id, invoice_id):
        """Invoice with its ``transactions`` and ``payments``."""
        return self._get(f'credit_cards/{credit_card_id}/invoices/{invoice_id}')

    def find_invoice(self, credit_card_id, due_date):
        """The invoice (list form) whose due ``date`` is ``due_date``, or ``None``."""
        due = _fmt(due_date)
        year = due[:4]
        invoices = self.list_invoices(credit_card_id, f'{year}-01-01', f'{year}-12-31')
        return next((i for i in invoices if i['date'] == due), None)

    def list_invoice_payments(self, credit_card_id, invoice_id):
        return self._get(f'credit_cards/{credit_card_id}/invoices/{invoice_id}/payments')

    def create_invoice_payment(self, credit_card_id, invoice_id, amount_cents, date=None,
                               account_id=None, description=None, category_id=None, notes=None,
                               billing_date=None):
        """Registers a payment. ``account_id`` is the source account (hidden account if omitted)."""
        return self._post(f'credit_cards/{credit_card_id}/invoices/{invoice_id}/payments',
                          dict(amount_cents=amount_cents, date=date, account_id=account_id,
                               description=description, category_id=category_id, notes=notes,
                               billing_date=billing_date))

    # ========================================================== transactions
    def list_transactions(self, start_date=None, end_date=None, account_id=None, page=None):
        """Defaults to the current month. Follows every page unless ``page`` is given."""
        return self._list('transactions', dict(start_date=start_date, end_date=end_date,
                                               account_id=account_id), page)

    def get_transaction(self, transaction_id):
        return self._get(f'transactions/{transaction_id}')

    def create_transaction(self, description, date, amount_cents, category_id=None,
                           account_id=None, credit_card_id=None, credit_card_invoice_id=None,
                           paid=None, notes=None, tags=None, installments=None, recurrence=False,
                           periodicity='monthly', **fields):
        """Creates a transaction (negative ``amount_cents`` = expense).

        * ``installments=N``: N installments. ``amount_cents`` is the TOTAL
          value; Organizze splits it between the installments.
        * ``recurrence=True``: an infinite (recurring) series.
        * ``tags``: names (``['trip']``) or dicts (``[{'name': 'trip'}]``).
        """
        data = dict(description=description, date=date, amount_cents=amount_cents,
                    category_id=category_id, account_id=account_id, credit_card_id=credit_card_id,
                    credit_card_invoice_id=credit_card_invoice_id, paid=paid, notes=notes,
                    tags=_tags(tags), **fields)
        data.update(_series(installments, recurrence, periodicity))
        return self._post('transactions', data)

    def update_transaction(self, transaction_id, update_future=None, update_all=None, **fields):
        """``update_future``/``update_all`` choose the scope on recurring/installment series."""
        if 'tags' in fields:
            fields['tags'] = _tags(fields['tags'])
        fields.update(update_future=update_future, update_all=update_all)
        return self._put(f'transactions/{transaction_id}', fields)

    def delete_transaction(self, transaction_id, update_future=None, update_all=None):
        data = _clean(dict(update_future=update_future, update_all=update_all)) or None
        return self._delete(f'transactions/{transaction_id}', data)

    def list_occurrences(self, transaction_id, page=None):
        """Every occurrence of a recurring transaction."""
        return self._list(f'transactions/{transaction_id}/occurrences', page=page)

    # ============================================================= transfers
    def list_transfers(self, start_date=None, end_date=None, account_id=None, page=None):
        """Defaults to the current month. Follows every page unless ``page`` is given."""
        return self._list('transfers', dict(start_date=start_date, end_date=end_date,
                                            account_id=account_id), page)

    def get_transfer(self, transfer_id):
        return self._get(f'transfers/{transfer_id}')

    def create_transfer(self, debit_account_id, credit_account_id, amount_cents, date,
                        description=None, paid=None, category_id=None, notes=None, tags=None,
                        installments=None, recurrence=False, periodicity='monthly', **fields):
        """Moves money from ``debit_account_id`` (source) to ``credit_account_id`` (destination)."""
        data = dict(debit_account_id=debit_account_id, credit_account_id=credit_account_id,
                    amount_cents=amount_cents, date=date, description=description, paid=paid,
                    category_id=category_id, notes=notes, tags=_tags(tags), **fields)
        data.update(_series(installments, recurrence, periodicity))
        return self._post('transfers', data)

    def update_transfer(self, transfer_id, update_future=None, update_all=None, **fields):
        if 'tags' in fields:
            fields['tags'] = _tags(fields['tags'])
        fields.update(update_future=update_future, update_all=update_all)
        return self._put(f'transfers/{transfer_id}', fields)

    def delete_transfer(self, transfer_id):
        return self._delete(f'transfers/{transfer_id}')

    # ============================================================ categories
    def list_categories(self):
        return self._get('categories')

    def list_category_colors(self):
        return self._get('categories/colors')

    def get_category(self, category_id):
        return self._get(f'categories/{category_id}')

    def create_category(self, name, color=None, parent_id=None, group_id=None):
        return self._post('categories', dict(name=name, color=color, parent_id=parent_id,
                                             group_id=group_id))

    def update_category(self, category_id, **fields):
        return self._put(f'categories/{category_id}', fields)

    def delete_category(self, category_id, replacement_id=None):
        """Transactions move to ``replacement_id`` (or to the default category)."""
        return self._delete(f'categories/{category_id}',
                            params=dict(replacement_id=replacement_id))

    # =============================================================== budgets
    def list_budgets(self):
        """Budgets of the current month. Budgets are read-only in the API."""
        return self._get('budgets')

    def list_budgets_by_year(self, year):
        return self._get(f'budgets/{int(year)}')

    def list_budgets_by_month(self, year, month):
        return self._get(f'budgets/{int(year)}/{int(month):02d}')

    # ============================================================== balances
    def get_balances(self, start_date=None, end_date=None, periodicity=None, account_id=None):
        """Aggregated totals plus a per-period breakdown (``daily``/``weekly``/``monthly``/``yearly``)."""
        if periodicity is not None and periodicity not in BALANCE_PERIODICITIES:
            raise ValueError(f'periodicity must be one of {BALANCE_PERIODICITIES}.')
        return self._get('balances', params=dict(start_date=start_date, end_date=end_date,
                                                 periodicity=periodicity, account_id=account_id))

    # =================================================== account connections
    def list_account_connections(self):
        return self._get('account_connections')

    def create_account_connection(self, pluggy_account_id, pluggy_item_id=None,
                                  organizze_account_id=None, organizze_credit_card_id=None):
        return self._post('account_connections', {'account_connection': _clean(dict(
            pluggy_account_id=pluggy_account_id, pluggy_item_id=pluggy_item_id,
            organizze_account_id=organizze_account_id,
            organizze_credit_card_id=organizze_credit_card_id))})

    def update_account_connection(self, connection_id, **fields):
        """Accepts the connection fields plus ``disconnected_at``."""
        return self._put(f'account_connections/{connection_id}', {'account_connection': fields})

    def delete_account_connection(self, connection_id):
        """Soft-disconnects a bank connection."""
        return self._delete(f'account_connections/{connection_id}')

    # ========================================================== institutions
    def list_institutions(self, etag=None, if_modified_since=None):
        """Supported institutions. With ``etag``/``if_modified_since``, ``None`` means not modified (304)."""
        headers = {}
        if etag:
            headers['If-None-Match'] = etag
        if if_modified_since:
            headers['If-Modified-Since'] = if_modified_since
        return self._request('GET', 'institutions', headers=headers or None)

    # ================================================================= users
    def list_users(self):
        """Users of the current entity."""
        return self._get('users')

    def get_user(self, user_id):
        return self._get(f'users/{user_id}')

    # ============================================================== entities
    def list_entities(self):
        """Entities (financial spaces) the user can access."""
        return self._get('entities')

    def get_entity(self, entity_id):
        return self._get(f'entities/{entity_id}')

    # ================================================================ status
    def get_status(self, key=None):
        """Health check. With the shared ``key`` it is called without auth."""
        if key:
            return self._request('GET', 'status', params={'key': key}, auth=False)
        return self._get('status')
