Organizze Client
================

[![tests](https://github.com/lucrib/organizze-client/actions/workflows/tests.yml/badge.svg)](https://github.com/lucrib/organizze-client/actions/workflows/tests.yml)

Python client for the [Organizze REST API v2](https://developers.organizze.com.br/) (spec 2.0.0).
It covers all 49 operations of the official spec.

## Install

```bash
pip install git+https://github.com/lucrib/organizze-client
```

Requires Python 3.10+.

## Usage

```python
from organizze_client import OrganizzeClient, OrganizzeError

client = OrganizzeClient('you@example.com', 'your-api-key')
# or read ORGANIZZE_EMAIL / ORGANIZZE_API_KEY from the environment
client = OrganizzeClient.from_env()

client.list_accounts()
client.list_transactions('2026-11-01', '2026-11-30', account_id=123)  # follows every page
client.get_balances('2026-01-01', '2026-12-31', periodicity='monthly')

# credit card invoices
invoice = client.find_invoice(card_id, due_date='2026-12-07')
client.get_invoice(card_id, invoice['id'])                      # with transactions and payments
client.create_invoice_payment(card_id, invoice['id'], 1716487, date='2026-12-07', account_id=acc_id)

# money is always in cents; expenses are negative
client.create_transaction('Market', '2026-11-29', -8369, credit_card_id=card_id, category_id=42)
client.create_transaction('Shoes', '2026-11-14', -6758, credit_card_id=card_id, installments=2)  # TOTAL value
client.create_transaction('Gym', '2026-11-27', -11990, credit_card_id=card_id, recurrence=True)
client.update_transaction(tx_id, amount_cents=-11990, update_future=True)
client.delete_transaction(tx_id)

# transfers: money leaves debit_account_id and enters credit_account_id
client.create_transfer(debit_account_id=from_id, credit_account_id=to_id, amount_cents=10000, date='2026-12-01')
```

API keys can be **read-only**: any write then raises `OrganizzeError` with `status_code == 403`.

### Request bodies and `None`

Optional arguments a method declares (e.g. `category_id=None`) are left out of the request when
`None`. Values passed as extra keyword fields are sent as given, so `None` becomes JSON `null`
and **clears** the field:

```python
client.update_category(cat_id, parent_id=None)   # moves a subcategory to the top level
client.update_transaction(tx_id, notes=None)     # clears the notes
```

`datetime.date` values are sent as `YYYY-MM-DD` and `datetime.datetime` as ISO 8601, also inside
nested objects.

## Endpoints

| Resource | Methods |
|---|---|
| Accounts | `list_accounts`, `get_account`, `create_account`, `update_account`, `delete_account`, `archive_account`, `unarchive_account` |
| Credit cards | `list_credit_cards`, `get_credit_card`, `create_credit_card`, `update_credit_card`, `delete_credit_card`, `archive_credit_card`, `unarchive_credit_card` |
| Invoices | `list_invoices`, `get_invoice`, `list_invoice_payments`, `create_invoice_payment`, `find_invoice` (helper) |
| Transactions | `list_transactions`, `get_transaction`, `create_transaction`, `update_transaction`, `delete_transaction`, `list_occurrences` |
| Transfers | `list_transfers`, `get_transfer`, `create_transfer`, `update_transfer`, `delete_transfer` |
| Categories | `list_categories`, `list_category_colors`, `get_category`, `create_category`, `update_category`, `delete_category` |
| Budgets (read-only) | `list_budgets`, `list_budgets_by_year`, `list_budgets_by_month` |
| Balances | `get_balances` |
| Bank connections | `list_account_connections`, `create_account_connection`, `update_account_connection`, `delete_account_connection` |
| Institutions | `list_institutions` (supports `etag` / `if_modified_since`; `None` means 304) |
| Users | `list_users`, `get_user` |
| Entities | `list_entities`, `get_entity` |
| Status | `get_status` (with `key=` it skips auth) |

### Pagination

`list_transactions`, `list_transfers` and `list_occurrences` return **every page** by
default, or a single one with `page=N`. The API's `Link` header is not followed: it always
announces a next page and builds a malformed URL when the request has a query string. So the
client requests `page=1, 2, ...` until an empty page.

Pages are also **not stable**: the API sorts by date with no tiebreak, so items that share a
date can swap places between page requests, and walking the pages returns some items twice
while silently skipping others (seen with 13 of 8011 transactions over 17 pages). So when
`list_transactions` / `list_transfers` get both `start_date` and `end_date`, the client splits
the range in halves until each window fits in one page (a window that fits is consistent),
then merges the windows newest first. Every list drops repeated ids. A single day with more
than one page of items cannot be split; it falls back to plain paging with a warning.

## Errors

Any error status raises `OrganizzeError` (a subclass of `Exception`) with `status_code`,
`errors` (field errors of a 422) and the raw `response`.

## Migrating from 0.x

Method names now follow the official spec. Old names were removed:

| Before | Now |
|---|---|
| `get_accounts()` | `list_accounts()` |
| `get_credit_cards()` | `list_credit_cards()` |
| `get_credit_card_invoices(card)` | `list_invoices(card)` |
| `get_credit_card_invoice(card, inv)` | `get_invoice(card, inv)` |
| `get_credit_card_invoice_payments(card, inv)` | `list_invoice_payments(card, inv)` |
| `find_credit_card_invoice(card, due)` | `find_invoice(card, due)` |
| `get_transactions()` | `list_transactions()` |
| `get_transfers()` | `list_transfers()` |
| `get_categories()` | `list_categories()` |
| `get_users()` | `list_users()` |
| `get_budgets()` / `get_budgets(year)` / `get_budgets(year, month)` | `list_budgets()` / `list_budgets_by_year(year)` / `list_budgets_by_month(year, month)` |
| `create_transfer(credit_account_id, debit_account_id, ...)` | `create_transfer(debit_account_id=..., credit_account_id=..., amount_cents=..., date=...)`: **keyword-only**, so the direction is always explicit (`debit_account_id` is the source, per the spec) |
| `client.def_ua` | `client.user_agent` |
| endpoint constants (`OrganizzeClient.ACCOUNTS`, ...) | removed; use `client.url_for(path)` |

## Tests

```bash
pip install . pytest
python -m pytest tests
```

The suite runs on GitHub Actions for Python 3.10 to 3.14. It includes a contract test that
checks every one of the 49 spec operations hits the right HTTP method and route.
