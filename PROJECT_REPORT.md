---
title: "Inventory & Sales Management System with Analytics Dashboard"
subtitle: "GreenLeaf Grocers — Python Developer Project (Flask + SQLite + pandas)"
author: "Vaishnavi — BCA, BV Raju College, Bhimavaram"
---

# 1. Introduction
GreenLeaf Grocers tracked stock and sales on paper and in scattered spreadsheets. This caused stock-outs of fast-moving items, expiry losses on slow-moving items, billing errors, and no quick view of top sellers. This project delivers one web application that manages products, stock, billing and sales analytics.

# 2. Objectives
- Central database of products, suppliers, users and sales.
- Automatic stock deduction after every bill.
- Low-stock and near-expiry (15 days) alerts.
- Sales reports by day, month, product and category with charts and CSV export.
- Role-based access: **admin** manages products and reports; **cashier** can only bill.

# 3. Technology
Python 3, Flask (web framework), SQLite (database), pandas (analysis), matplotlib (charts), werkzeug (password hashing), pytest (testing), HTML/CSS/JavaScript (interface).

# 4. Database Design
Five tables in third normal form. `sale_items.price` stores the price at the time of sale, so later price changes never alter past sales.

| Table | Key columns |
|---|---|
| users | user_id (PK), username (unique), password_hash, role (admin/cashier) |
| suppliers | supplier_id (PK), name, phone, email |
| products | product_id (PK), name (unique), category, unit_price (>0), stock_qty (≥0), reorder_level, expiry_date, supplier_id (FK) |
| sales | sale_id (PK), sale_date, sale_time, user_id (FK), discount_pct, total_amount |
| sale_items | sale_item_id (PK), sale_id (FK), product_id (FK), quantity (>0), price |

Relationships: a user creates many sales; a sale has many sale items; a product appears in many sale items; a supplier supplies many products. CHECK, UNIQUE and FOREIGN KEY constraints protect data integrity.

# 5. System Design
The code is split into modules: `database` (connection, schema), `models` (business rules), `routes` (web pages), `reports` (pandas analytics and charts), `utils` (validation, login checks, CSV helpers). Billing is one transaction: every line is validated, the sale is saved, stock is reduced with a guarded update (`stock_qty >= quantity`), and everything is rolled back if any step fails.

# 6. Features and Screenshots
**Login and dashboard.** The admin dashboard shows KPIs plus low-stock and expiry alerts.

![Dashboard](docs/screenshots/dashboard.png){ width=95% }

**Product management.** Add, edit, delete, search, filter, import from CSV and export to CSV.

![Products](docs/screenshots/products.png){ width=95% }

**Validation.** Invalid input shows a friendly message and never crashes the app.

![Validation error](docs/screenshots/validation_error.png){ width=80% }

**Billing.** Multiple items, discount, live total and automatic stock deduction.

![Billing](docs/screenshots/billing.png){ width=90% }

![Bill](docs/screenshots/bill.png){ width=80% }

**Reports.** Date-range selector, Revenue/Quantity switch, four charts, report tables and CSV exports.

![Reports](docs/screenshots/reports.png){ width=70% }

**Role-based access.** A cashier opening the Products page is redirected with a permission message.

![Cashier blocked](docs/screenshots/cashier_blocked.png){ width=80% }

# 7. Data Analysis and Results
A sample dataset of 54 products and about 650 sales over 150 days was generated with `seed_data.py` (Python `random`, fixed seed). pandas was used for the calculations below.

| KPI | Definition | Sample result (150 days) |
|---|---|---|
| Total Revenue | Sum of bill totals after discount | ₹3,90,757 |
| Average Bill Value | Revenue ÷ number of bills | ₹606.77 (644 bills) |
| Stock Turnover | Units sold ÷ units on hand | 1.61 |
| Low-Stock Items | Stock ≤ reorder level | 6 |
| Top Category Share | Best category's share of revenue | Snacks, 22.9% |

Top sellers by revenue were Chocolate Bar, Shampoo 180ml and Cheese Slices. Category shares were led by Snacks (22.9%), Dairy (16.2%) and Personal Care (16.1%). Ten products were flagged as slow-moving (two units or fewer sold in 30 days) and twelve were expiring within 15 days. These lists help the owner decide what to reorder, discount or stop buying.

# 8. Testing
18 automated tests (pytest) run on a separate temporary database for each test. They cover login and wrong passwords, password hashing, role access, bill totals and discounts, stock deduction, overselling, negative and zero quantities, expired products, rollback on failure, invalid dates, duplicate products, search, CSV import, deleting a product that has sales, report KPIs and report pages. **Result: 18 passed.**

![Test results](docs/screenshots/tests_passed.png){ width=85% }

# 9. Challenges
1. **Correct stock with simultaneous billing.** Solved with a guarded SQL update and a full rollback if any line fails.
2. **Deleting products with sales history.** Deleting would break old reports, so the app blocks it and suggests setting stock to 0.
3. **Charts on a server.** matplotlib's non-interactive backend creates the charts, which are embedded in the page as images.
4. **Realistic test data.** Weighted random sampling produced best-sellers and slow-moving products, so the reports show meaningful results.

# 10. Learnings
Keeping business logic separate from the routes made the code easy to test. Validating input in one place gives consistent error messages. Database constraints act as a second safety net. I also learned pandas grouping for reports and how to structure a Flask project.

# 11. Future Scope
7-day sales forecasting, barcode input, email alerts for low stock, CSRF protection and a production server, and Docker deployment.

# 12. Conclusion
The system meets the project goals: a central database, automatic billing and stock updates, alerts, role-based access, analytics with charts and CSV export, validation and testing. It moves the store from paper records to a data-backed application.
