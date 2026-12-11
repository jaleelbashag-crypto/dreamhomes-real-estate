# DreamHomes Sales Portal (Member 5 – Sales Module)

Built with HTML, CSS, JavaScript, Python Flask and MySQL. It follows the same stack, `.env` settings,
database (`dreamhomes`) and navy/gold design as the login and registration module, so it can be merged later.

## What it covers
| Responsibility | Page (route) |
|---|---|
| Sales dashboard | `/portal/sales/dashboard` |
| Sales Manager workspace | `/portal/sales/manager` (Manager, Admin) |
| Sales Executive workspace | `/portal/sales/workspace` (Executive) |
| Lead management | `/portal/sales/leads` |
| Customer enquiries | `/portal/sales/enquiries` |
| Follow-up management | `/portal/sales/followups` |
| Site visit scheduling | `/portal/sales/site-visits` |
| Quotations | `/portal/sales/quotations` |
| Booking requests | `/portal/sales/bookings` |
| Sales performance reports | `/portal/sales/reports` |

## Who can do what
- **Sales Executive** (role `Sales Agent` or `Sales Executive`): sees and edits only the records assigned to them. Can request bookings. Cannot delete, reassign or approve bookings.
- **Sales Manager** and **Admin**: see everything, assign leads, delete records, approve or reject bookings, see team performance.
- **Broker, Customer**: see an access-denied page.

Business rules built in: converting an enquiry creates a lead; scheduling a site visit moves an early-stage lead to "Site Visit"; approving a booking marks the lead "Won"; reassigning a lead moves its follow-ups, visits, quotations and bookings; quotation total = (base price − discount) + GST.

## Run it alone (while building your module)
1. MySQL Workbench: open `schema_sales.sql` and run it (lightning icon). The script creates the `sales_*` tables and adds/normalizes `users.role`, `users.mobile`, and `users.city` if needed. It does not replace existing user accounts.
2. Rename `.env.example` to `.env` and set `MYSQL_PASSWORD`. This project reads `MYSQL_DB` (not `MYSQL_DATABASE`) for the database name.
3. PowerShell:
```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py seed_demo.py      # optional: demo data and demo users
py app.py
```
4. Open http://127.0.0.1:5000 and sign in:
   - Manager: `manager@dreamhomes.test`
   - Executive: `agent1@dreamhomes.test` (or `agent2@...`)
   - Password: `Sales@123`

`app.py` and `templates/dev_login.html` are only a test server. They are not needed after the merge.

## Merge into the main project (after everyone finishes)
1. Copy the whole `sales_portal/` folder into the main project (next to the main `app.py`).
2. In the main `app.py` add:
```python
from sales_portal import sales_bp
app.register_blueprint(sales_bp)
```
3. In the main login function, store the role in the session (the portal also falls back to reading `users.role`):
```python
session["role"] = user["role"]      # add `role` to the SELECT query
```
4. Run `schema_sales.sql` on the shared database. It only creates `sales_*` tables. If `users` has no `role` column yet:
   `ALTER TABLE users ADD COLUMN role VARCHAR(30) NOT NULL DEFAULT 'Customer';`
5. Role names in `users.role` must be `Admin`, `Sales Manager`, `Sales Agent` (or `Sales Executive`).
6. The main app must keep `POST /api/logout` (returns `{"redirect": ...}`) and a login endpoint named `login_page`.
   If the login endpoint has another name, set `app.config["SALES_LOGIN_ENDPOINT"] = "your_endpoint"`.
7. Add a link to `/portal/sales/dashboard` in the main navigation or in the role-based redirect after login.

Nothing clashes with other modules: blueprint name `sales`, URL prefix `/portal/sales`, tables start with `sales_`,
templates live in `templates/sales/`, static files under `/portal/sales/static`.

## Project structure
```
app.py                     standalone test server (login/logout for testing only)
schema_sales.sql           tables for the module
seed_demo.py               demo users and sample data
sales_portal/
  __init__.py              blueprint (this is what you register)
  pages.py                 HTML routes
  api.py                   JSON API, validation, business rules
  guards.py                login and role checks
  db.py                    MySQL connection (same .env keys as the auth module)
  templates/sales/         base, list, dashboard, reports, manager, workspace, 403
  static/css/sales.css     styling
  static/js/sales.js       all front-end behaviour
```

## Notes
- Charts use Chart.js from a CDN, so the dashboard and reports pages need an internet connection.
- Demo records are made up. Delete them before real use.
- Before production: enable `COOKIE_SECURE=true` behind HTTPS, add CSRF protection and rate limiting (same advice as the auth module).


## Existing main-project users table
For integration, the existing `users` table must already contain `id`, `full_name`, `email`, and `password_hash`.
The SQL migration adds `role` (and optional demo fields `mobile` / `city`) when absent. If your authentication table uses different column names or a different `id` type, adjust the migration/foreign-key column types to match before running it.
