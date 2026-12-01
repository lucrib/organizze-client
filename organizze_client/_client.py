"""Python wrapper over the Organizze public REST API (v2).

Reference: https://github.com/organizze/api-doc

Conventions of the API worth knowing:

* Money is always in integer cents (``amount_cents``). Expenses are negative.
* Dates are ``YYYY-MM-DD`` strings (``datetime.date`` objects are accepted too).
* Every request must send a ``User-Agent`` identifying the app and a contact email.
"""
import datetime
import os
from urllib.parse import urljoin

import requests
from requests.auth import HTTPBasicAuth


class OrganizzeError(Exception):
    """Raised when the API answers with an error status.

    It subclasses :class:`Exception`, so code that caught the generic
    ``Exception`` raised by older versions keeps working.
    """

    def __init__(self, message, status_code=None, errors=None, response=None):
        super().__init__(message)
        self.status_code = status_code
        self.errors = errors or {}
        self.response = response


def _fmt_date(value):
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.strftime('%Y-%m-%d')
    return value


def _clean(params):
    """Drops ``None`` values and formats dates."""
    return {k: _fmt_date(v) for k, v in params.items() if v is not None}


class OrganizzeClient:
    # Endpoints. They cannot start with slashes (/)
    # Users
    USERS = 'users/'
    USER = USERS + '{user_id}'
    # Accounts
    ACCOUNTS = 'accounts/'
    ACCOUNT = ACCOUNTS + '{account_id}'
    # Budgets
    BUDGETS = 'budgets/'
    BUDGET = BUDGETS + '{budget_id}'
    BUDGETS_YEAR = BUDGETS + '{year}'
    BUDGETS_MONTH = BUDGETS + '{year}/{month:02d}'
    # Categories
    CATEGORIES = 'categories/'
    CATEGORY = CATEGORIES + '{category_id}'
    # Credit Cards
    CREDIT_CARDS = 'credit_cards/'
    CREDIT_CARD = CREDIT_CARDS + '{credit_card_id}/'
    CREDIT_CARD_INVOICES = CREDIT_CARD + 'invoices'
    CREDIT_CARD_INVOICE = CREDIT_CARD_INVOICES + '/{invoice_id}/'
    CREDIT_CARD_INVOICE_PAYMENTS = CREDIT_CARD_INVOICE + 'payments'
    # Transactions
    TRANSACTIONS = 'transactions/'
    TRANSACTION = TRANSACTIONS + '{transaction_id}'
    # Transfers
    TRANSFERS = 'transfers/'
    TRANSFER = TRANSFERS + '{transfer_id}'

    # Configs
    BASE_URL = 'https://api.organizze.com.br/rest/v2/'
    CONTENT_TYPE = {'Content-Type': 'application/json; charset=utf-8'}
    PERIODICITIES = ('monthly', 'yearly', 'weekly', 'biweekly', 'bimonthly', 'trimonthly')

    def __init__(self, email, token, user_agent=None, timeout=30):
        if not email:
            raise ValueError('Missing email.')
        if not token:
            raise ValueError('Missing auth token.')
        self.email = email
        self.token = token
        self.timeout = timeout
        self.def_ua = user_agent or f'Organizze Python Client ({self.email})'
        self.session = requests.Session()
        self.session.auth = HTTPBasicAuth(username=self.email, password=self.token)
        self.session.headers.update(self.CONTENT_TYPE)
        self.session.headers.update({'User-Agent': self.def_ua})

    @classmethod
    def from_env(cls, email_var='ORGANIZZE_EMAIL', token_var='ORGANIZZE_API_KEY', **kwargs):
        """Builds a client from environment variables."""
        return cls(os.environ.get(email_var), os.environ.get(token_var), **kwargs)

    def __str__(self):
        return f'{self.__class__.__name__}[{self.def_ua}]'

    def __repr__(self):
        return f'{self.__class__.__name__}(email={self.email}, token=***)'

    @classmethod
    def url_for(cls, endpoint, *args, **kwargs):
        return urljoin(cls.BASE_URL, endpoint.format(*args, **kwargs))

    # ------------------------------------------------------------------ core
    def _request(self, method, endpoint, params=None, json=None, **fmt):
        url = self.url_for(endpoint, **fmt)
        r = self.session.request(method, url,
                                 params=(_clean(params) or None) if params else None,
                                 json=_clean(json) if json is not None else None,
                                 timeout=self.timeout)
        if r.ok:
            return r.json() if r.content else None
        try:
            body = r.json()
        except ValueError:
            body = {}
        errors = body.get('errors') if isinstance(body, dict) else None
        message = (body.get('error') if isinstance(body, dict) else None) or errors or r.text
        raise OrganizzeError(f'{r.status_code}: {message}', status_code=r.status_code,
                             errors=errors, response=r)

    def _get(self, endpoint, params=None, **fmt):
        return self._request('GET', endpoint, params=params, **fmt)

    def _post(self, endpoint, data, **fmt):
        return self._request('POST', endpoint, json=data, **fmt)

    def _put(self, endpoint, data, **fmt):
        return self._request('PUT', endpoint, json=data, **fmt)

    def _delete(self, endpoint, data=None, **fmt):
        return self._request('DELETE', endpoint, json=data, **fmt)

    # ----------------------------------------------------------------- users
    def get_users(self):
        return self._get(self.USERS)

    def get_user(self, user_id):
        return self._get(self.USER, user_id=user_id)

    # -------------------------------------------------------------- accounts
    def get_accounts(self):
        return self._get(self.ACCOUNTS)

    def get_account(self, account_id):
        return self._get(self.ACCOUNT, account_id=account_id)

    def create_account(self, name, type='checking', description=None, default=None):
        """``type``: ``checking``, ``savings`` or ``other``."""
        return self._post(self.ACCOUNTS, dict(name=name, type=type,
                                              description=description, default=default))

    def update_account(self, account_id, **fields):
        return self._put(self.ACCOUNT, fields, account_id=account_id)

    def delete_account(self, account_id):
        return self._delete(self.ACCOUNT, account_id=account_id)

    # --------------------------------------------------------------- budgets
    def get_budgets(self, year=None, month=None):
        """Current month by default; a whole ``year``; or one ``year``/``month``."""
        if year is None:
            return self._get(self.BUDGETS)
        if month is None:
            return self._get(self.BUDGETS_YEAR, year=year)
        return self._get(self.BUDGETS_MONTH, year=year, month=int(month))

    # ------------------------------------------------------------ categories
    def get_categories(self):
        return self._get(self.CATEGORIES)

    def get_category(self, category_id):
        return self._get(self.CATEGORY, category_id=category_id)

    def create_category(self, name, **fields):
        return self._post(self.CATEGORIES, dict(name=name, **fields))

    def update_category(self, category_id, **fields):
        return self._put(self.CATEGORY, fields, category_id=category_id)

    def delete_category(self, category_id, replacement_id=None):
        """Transactions move to ``replacement_id`` (or to the default category)."""
        data = {'replacement_id': replacement_id} if replacement_id else None
        return self._delete(self.CATEGORY, data, category_id=category_id)

    # ---------------------------------------------------------- credit cards
    def get_credit_cards(self):
        return self._get(self.CREDIT_CARDS)

    def get_credit_card(self, credit_card_id):
        return self._get(self.CREDIT_CARD, credit_card_id=credit_card_id)

    def create_credit_card(self, name, due_day, closing_day, limit_cents=None,
                           card_network=None, **fields):
        return self._post(self.CREDIT_CARDS, dict(name=name, due_day=due_day,
                                                  closing_day=closing_day,
                                                  limit_cents=limit_cents,
                                                  card_network=card_network, **fields))

    def update_credit_card(self, credit_card_id, update_invoices_since=None, **fields):
        """``update_invoices_since``: date from which invoices follow the new days."""
        fields['update_invoices_since'] = update_invoices_since
        return self._put(self.CREDIT_CARD, fields, credit_card_id=credit_card_id)

    def delete_credit_card(self, credit_card_id):
        return self._delete(self.CREDIT_CARD, credit_card_id=credit_card_id)

    # -------------------------------------------------------------- invoices
    def get_credit_card_invoices(self, credit_card_id, start_date=None, end_date=None):
        """Defaults to the current year."""
        return self._get(self.CREDIT_CARD_INVOICES,
                         params=dict(start_date=start_date, end_date=end_date),
                         credit_card_id=credit_card_id)

    def get_credit_card_invoice(self, credit_card_id, invoice_id):
        """Invoice with its ``transactions`` and ``payments``."""
        return self._get(self.CREDIT_CARD_INVOICE,
                         credit_card_id=credit_card_id, invoice_id=invoice_id)

    def get_credit_card_invoice_payments(self, credit_card_id, invoice_id):
        return self._get(self.CREDIT_CARD_INVOICE_PAYMENTS,
                         credit_card_id=credit_card_id, invoice_id=invoice_id)

    def find_credit_card_invoice(self, credit_card_id, due_date):
        """Returns the invoice whose due ``date`` is ``due_date`` (or ``None``)."""
        due = _fmt_date(due_date)
        year = int(due[:4])
        invoices = self.get_credit_card_invoices(credit_card_id, f'{year}-01-01', f'{year}-12-31')
        return next((i for i in invoices if i['date'] == due), None)

    # ---------------------------------------------------------- transactions
    def get_transactions(self, start_date=None, end_date=None, account_id=None):
        """Defaults to the current month. Dates are widened to whole months by the API."""
        return self._get(self.TRANSACTIONS, params=dict(start_date=start_date,
                                                         end_date=end_date,
                                                         account_id=account_id))

    def get_transaction(self, transaction_id):
        return self._get(self.TRANSACTION, transaction_id=transaction_id)

    def create_transaction(self, description, date, amount_cents, category_id=None,
                           account_id=None, credit_card_id=None, paid=None, notes=None,
                           tags=None, installments=None, recurrence=None,
                           periodicity='monthly', **fields):
        """Creates a transaction (negative ``amount_cents`` = expense).

        * ``installments=N``: N installments. ``amount_cents`` is the TOTAL
          value, which Organizze splits between the installments.
        * ``recurrence=True``: a fixed (recurring) transaction.
        * ``tags``: list of names, e.g. ``['trip', 'kids']``.
        """
        data = dict(description=description, date=date, amount_cents=amount_cents,
                    category_id=category_id, account_id=account_id,
                    credit_card_id=credit_card_id, paid=paid, notes=notes, **fields)
        if tags:
            data['tags'] = [{'name': t} for t in tags]
        if installments:
            data['installments_attributes'] = {'periodicity': periodicity, 'total': installments}
        if recurrence:
            data['recurrence_attributes'] = {'periodicity': periodicity}
        return self._post(self.TRANSACTIONS, data)

    def update_transaction(self, transaction_id, update_future=None, update_all=None, **fields):
        """``update_future``/``update_all`` apply to recurring or installment series."""
        if 'tags' in fields and fields['tags'] and isinstance(fields['tags'][0], str):
            fields['tags'] = [{'name': t} for t in fields['tags']]
        fields.update(update_future=update_future, update_all=update_all)
        return self._put(self.TRANSACTION, fields, transaction_id=transaction_id)

    def delete_transaction(self, transaction_id, update_future=None, update_all=None):
        data = _clean(dict(update_future=update_future, update_all=update_all)) or None
        return self._delete(self.TRANSACTION, data, transaction_id=transaction_id)

    # ------------------------------------------------------------- transfers
    def get_transfers(self):
        return self._get(self.TRANSFERS)

    def get_transfer(self, transfer_id):
        return self._get(self.TRANSFER, transfer_id=transfer_id)

    def create_transfer(self, credit_account_id, debit_account_id, amount_cents, date,
                        paid=None, tags=None, **fields):
        """Moves money between bank accounts (credit cards are not allowed).

        Per the API examples, ``credit_account_id`` is the account the money
        leaves and ``debit_account_id`` the one it enters. ``amount_cents`` is
        positive.
        """
        data = dict(credit_account_id=credit_account_id, debit_account_id=debit_account_id,
                    amount_cents=amount_cents, date=date, paid=paid, **fields)
        if tags:
            data['tags'] = [{'name': t} for t in tags]
        return self._post(self.TRANSFERS, data)

    def update_transfer(self, transfer_id, **fields):
        return self._put(self.TRANSFER, fields, transfer_id=transfer_id)

    def delete_transfer(self, transfer_id):
        return self._delete(self.TRANSFER, transfer_id=transfer_id)
