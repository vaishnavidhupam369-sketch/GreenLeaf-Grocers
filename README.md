# 🌿 GreenLeaf Grocers — Inventory & Sales Management System

Flask + SQLite web app for products, stock, billing and sales analytics (pandas + matplotlib).

## Setup
```bash
python -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
python seed_data.py        # creates greenleaf.db with 54 products + ~650 sales
python app.py              # open http://127.0.0.1:5000
```
| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `admin123` |
| Cashier | `cashier1` | `cashier123` |

## Features
- Role-based login (hashed passwords): **admin** = products + reports + billing, **cashier** = billing only
- Product add / edit / delete / search / category filter, CSV import (`sample_data/products_import.csv`) and export
- Multi-item billing with discount, live total, automatic stock deduction (atomic; rolls back on error)
- Printable bill (Print → Save as PDF) and bill CSV download
- Low-stock and near-expiry (15 days) alerts on the dashboard
- Reports page: date-range picker, **Revenue ⇄ Quantity** switch, 4 charts, daily/monthly/low-stock/expiry/slow-moving tables, CSV export of each
- Validation: negative/zero quantity, invalid dates, overselling, expired items, bad CSV rows → friendly messages, no crashes

## Project structure
```
app.py          app factory + error pages        models.py    users, products, billing logic
database.py     connection + schema setup        reports.py   pandas analytics + charts
routes.py       all routes                       utils.py     validators, decorators, CSV helpers
schema.sql      tables & constraints             seed_data.py sample data generator
templates/ static/ tests/ sample_data/
```

## ER diagram
```mermaid
erDiagram
  users ||--o{ sales : "bills"
  sales ||--|{ sale_items : contains
  products ||--o{ sale_items : "sold as"
  suppliers ||--o{ products : supplies
  users { int user_id PK  text username  text password_hash  text role }
  suppliers { int supplier_id PK  text name  text phone  text email }
  products { int product_id PK  text name  text category  real unit_price  int stock_qty  int reorder_level  text expiry_date  int supplier_id FK }
  sales { int sale_id PK  text sale_date  text sale_time  int user_id FK  real discount_pct  real total_amount }
  sale_items { int sale_item_id PK  int sale_id FK  int product_id FK  int quantity  real price }
```
Normalized to 3NF: `sale_items.price` stores the price *at time of sale*, so later price changes never alter history.

## KPI definitions
- **Total Revenue** = sum of bill totals (after discount) in the period
- **Average Bill Value** = revenue ÷ number of bills
- **Stock Turnover** = units sold in period ÷ units currently on hand
- **Low-Stock Items** = products with stock ≤ reorder level
- **Top Category Share** = best category's % of revenue (or quantity) in the period
- **Slow-moving** = ≤ 2 units sold in the last 30 days and still in stock

## Tests
```bash
python -m pytest -v        # 18 tests, each uses its own temporary test database
```
Covers login, role access, billing totals, stock deduction, rollback, overselling, negative quantity, expired items, date validation, CSV import, search, and report KPIs. Output is saved in `TEST_REPORT.txt`.

## Screenshots
| Login | Dashboard |
|---|---|
| ![Login](docs/screenshots/login.png) | ![Dashboard](docs/screenshots/dashboard.png) |

**Products (search)**
![Products](docs/screenshots/products.png)

**Validation error (negative price rejected)**
![Validation](docs/screenshots/validation_error.png)

**Billing** and **printable bill**
![Billing](docs/screenshots/billing.png)
![Bill](docs/screenshots/bill.png)

**Reports (revenue view / quantity view)**
![Reports](docs/screenshots/reports.png)
![Reports quantity](docs/screenshots/reports_quantity.png)

**Role-based access (cashier blocked from Products)**
![Cashier](docs/screenshots/cashier_blocked.png)

**Unit tests: 18 passed**
![Tests](docs/screenshots/tests_passed.png)

## Bonus ideas
7-day sales forecast (pandas rolling mean), barcode input (text field + Enter), SMTP low-stock emails, Dockerfile.
