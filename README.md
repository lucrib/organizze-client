Organizze Client
================

Organizze client is a wrapper over [the Organizze public api](https://github.com/organizze/api-doc).

## Install

```bash
pip install git+https://github.com/lucrib/organizze-client
```

## Usage

```python
from organizze_client import OrganizzeClient, OrganizzeError

client = OrganizzeClient('you@example.com', 'your-api-token')
# or read ORGANIZZE_EMAIL / ORGANIZZE_API_KEY from the environment
client = OrganizzeClient.from_env()

client.get_accounts()
client.get_transactions('2026-11-01', '2026-11-30', account_id=123)

# credit card invoices (with their transactions and payments)
invoice = client.find_credit_card_invoice(card_id, due_date='2026-12-07')
client.get_credit_card_invoice(card_id, invoice['id'])

# money is always in cents; expenses are negative
client.create_transaction('Market', '2026-11-29', -8369, credit_card_id=card_id, category_id=42)
client.create_transaction('Shoes', '2026-11-14', -6758, credit_card_id=card_id, installments=2)  # total value, split by Organizze
client.update_transaction(tx_id, amount_cents=-11990, update_future=True)
client.delete_transaction(tx_id)
```

## Endpoints covered

| Resource | Methods |
|---|---|
| Users | `get_users`, `get_user` |
| Accounts | `get_accounts`, `get_account`, `create_account`, `update_account`, `delete_account` |
| Budgets | `get_budgets(year=None, month=None)` |
| Categories | `get_categories`, `get_category`, `create_category`, `update_category`, `delete_category(replacement_id=None)` |
| Credit cards | `get_credit_cards`, `get_credit_card`, `create_credit_card`, `update_credit_card`, `delete_credit_card` |
| Invoices | `get_credit_card_invoices(start_date, end_date)`, `get_credit_card_invoice`, `get_credit_card_invoice_payments`, `find_credit_card_invoice` |
| Transactions | `get_transactions(start_date, end_date, account_id)`, `get_transaction`, `create_transaction`, `update_transaction`, `delete_transaction` |
| Transfers | `get_transfers`, `get_transfer`, `create_transfer`, `update_transfer`, `delete_transfer` |

Errors raise `OrganizzeError` (a subclass of `Exception`) with `status_code` and `errors`.

## Tests

```bash
pip install pytest
python -m pytest tests
```
