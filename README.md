# EVGrid – Smart EV Charging Network

B.Tech DBMS project: Flask + MySQL web app with two roles (USER / ADMIN), reservations, simulated charging,
billing, simulated payments, maintenance tracking and Pandas/Plotly analytics.

## 1. Run it locally (VS Code)

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows   (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```
Set your MySQL password (or edit `config.py`):
```bash
set EVGRID_DB_PASSWORD=your_mysql_password       # Windows   (Mac/Linux: export ...)
python init_db.py                 # creates database, 10 tables and sample data
python app.py                     # open http://127.0.0.1:5000
```
Alternatively open `database/schema.sql` then `database/sample_data.sql` in MySQL Workbench and run them.
Needs MySQL 8.0.16+ (CHECK constraints are enforced) or MariaDB 10.5+. Bootstrap/Plotly load from CDN, so internet is needed in the browser.

| Role  | Login | Password |
|-------|-------|----------|
| Admin | admin@evgrid.com | Admin@123 |
| User  | rahul@example.com (also priya@, amit@, sneha@, karan@example.com) | User@1234 |

Admins are created only in the database; public registration always creates a USER.
Test: `python tests/test_smoke.py` (writes test rows – run `python init_db.py` again afterwards).

## 2. Architecture

| Layer | Where |
|-------|-------|
| Presentation | `templates/`, `static/` (Bootstrap 5, custom CSS, Plotly charts) |
| Application  | `routes/` (HTTP, validation, access control) + `models/` (business logic, SQL) + `utils.py` |
| Database     | MySQL – `database/schema.sql` |

Security: password hashing (PBKDF2-SHA256), server-side sessions with role re-read from the DB on every request,
`@admin_required` / `@user_required` on every route (admins → 403 for customers), per-user ownership checks in SQL
(`WHERE user_id = ...`), CSRF tokens on all POST forms, parameterised SQL everywhere, `Cache-Control: no-store`.

## 3. Database design (3NF)

```mermaid
erDiagram
    Users ||--o{ Vehicles : owns
    Users ||--o{ Reservations : makes
    Vehicles ||--o{ Reservations : "used in"
    Stations ||--o{ Chargers : contains
    Chargers ||--o{ Reservations : "booked in"
    Chargers ||--o{ Maintenance_Records : "serviced by"
    Reservations ||--o| Charging_Sessions : "starts"
    Tariffs ||--o{ Charging_Sessions : "priced by"
    Charging_Sessions ||--|| Bills : generates
    Bills ||--o{ Payments : "paid by"
```

Relational schema (PK underlined by `*`, FK → table):
```
Users(*user_id, full_name, email UNIQUE, phone, password_hash, role, created_at)
Vehicles(*vehicle_id, user_id→Users, vehicle_name, vehicle_model, registration_no UNIQUE, vehicle_type)
Stations(*station_id, station_name, address, city, status)                  UNIQUE(station_name, city)
Chargers(*charger_id, station_id→Stations, charger_code, charger_type, power_kw, status)  UNIQUE(station_id, charger_code)
Tariffs(*tariff_id, tariff_name, price_per_kwh, is_active, created_at)
Reservations(*reservation_id, user_id→Users, vehicle_id→Vehicles, charger_id→Chargers, reservation_date, start_time, end_time, status, created_at)
Charging_Sessions(*session_id, reservation_id→Reservations UNIQUE, tariff_id→Tariffs, start_time, end_time, energy_kwh, status)
Bills(*bill_id, session_id→Charging_Sessions UNIQUE, total_amount, bill_status, generated_at)
Payments(*payment_id, bill_id→Bills, amount, method, payment_status, paid_at)   -- only ONE 'Success' per bill (generated column + UNIQUE)
Maintenance_Records(*maintenance_id, charger_id→Chargers, description, maintenance_date, status)
```
Design notes (explain these in the viva):
* Charger counts are **derived** (`COUNT`/`SUM` over Chargers), never stored → no redundancy.
* A session has no `user_id`/`charger_id`: both are reachable through its reservation (removes a transitive dependency → 3NF). "Charger ↔ sessions" is therefore one-to-many through Reservations.
* `Charging_Sessions.tariff_id` freezes the rate used. Changing a price creates a **new tariff row** when the old one was already used, so old bills never change.
* `CHECK` constraints: end_time > start_time, power > 0, price > 0, energy > 0, total ≥ 0. FKs use `RESTRICT` (so history can't be deleted by accident); only deleting a user's vehicle cascades from Users.
* Transactions (`models/db.transaction`) with `SELECT … FOR UPDATE` are used for: booking (prevents double-booking races), starting/completing a session, paying a bill, maintenance status changes, tariff activation.
* `database/queries.sql` has JOIN, aggregate, GROUP BY / HAVING, subquery and transaction examples.

## 4. Business rules implemented
(Section 14 of the original brief was cut off in the uploaded file, so these were derived from sections 1–13. Please compare with your copy.)

1. **Reservations**: date not in the past; end after start; 15 min – 4 h; vehicle must belong to the user; charger must not be Maintenance/Inactive and station must be Active; no overlap with Pending/Confirmed bookings on the same charger and date (back-to-back is allowed). New reservations start as **Pending**; an admin can **Confirm** them. Users can cancel Pending/Confirmed reservations that have no session.
2. **Starting charging**: only on the reservation date, for a Pending/Confirmed reservation with no session yet, charger must be *Available*, and an active tariff must exist. The charger becomes *Occupied* and the active tariff is frozen into the session.
3. **Completing charging**: user enters kWh (0.01–200; a simulated suggestion = charger kW × hours is pre-filled). One transaction: session Completed → bill = kWh × frozen rate → reservation Completed → charger Available (unless an admin changed it meanwhile).
4. **Payments**: simulated; one successful payment per bill (row lock + DB unique constraint); amount is taken from the bill, never from the browser.
5. **Maintenance**: opening a record sets the charger to *Maintenance* (refused while Occupied); status can only move Pending → In Progress → Completed; completing the last open record returns the charger to *Available*.
6. **Deletion**: a station with chargers can't be deleted; a vehicle with reservations can't be removed; chargers are never deleted (set Inactive instead).
7. **Tariffs**: exactly one active tariff at a time; activating one deactivates the others.
8. Utilization (reports) = charging hours in the last 30 days ÷ (12 operating hours × 30 days).

## 5. Team split (5 members – one app, one database)

| Member | Owns | Files |
|---|---|---|
| **1 – Auth, Users, Vehicles** | Tables Users, Vehicles. Register, login/logout, hashing, sessions, role redirect, profile, vehicle CRUD, user dashboard | `utils.py` (decorators, CSRF), `models/user.py`, `models/vehicle.py`, `routes/auth.py`, `routes/user_routes.py`, `routes/vehicle_routes.py`, `templates/auth/*`, `templates/user/{dashboard,profile,vehicles,vehicle_form}.html` |
| **2 – Stations & Chargers** | Tables Stations, Chargers. Search/filter, details, availability, admin CRUD, status | `models/station.py`, `models/charger.py`, `routes/station_routes.py`, `templates/user/{stations,station_detail}.html`, `templates/admin/{stations,station_form,chargers,charger_form}.html` |
| **3 – Reservations** | Table Reservations. Booking form, overlap check, cancel, history, admin filters/confirm | `models/reservation.py`, `routes/reservation_routes.py`, `templates/user/{reservation_new,reservations}.html`, `templates/shared/reservation_detail.html`, `templates/admin/reservations.html` |
| **4 – Sessions, Tariffs, Billing** | Tables Charging_Sessions, Tariffs, Bills, Payments. Start/complete, bill calculation, simulated payment, tariff admin | `models/charging_session.py`, `models/tariff.py`, `models/billing.py`, `routes/charging_routes.py`, `routes/billing_routes.py`, `templates/user/{sessions,bills,bill_detail}.html`, `templates/shared/session_detail.html`, `templates/admin/{sessions,tariffs,bills}.html` |
| **5 – Maintenance, Analytics, Integration** | Table Maintenance_Records. Admin dashboard, Pandas/Plotly reports, testing, documentation | `models/maintenance.py`, `routes/maintenance_routes.py`, `routes/admin_routes.py`, `analytics/reports.py`, `templates/admin/{dashboard,maintenance,reports}.html`, `tests/test_smoke.py` |

Shared (agree changes as a team): `database/schema.sql`, `models/db.py`, `templates/base.html`, layouts, `static/css/style.css`.

Git flow: branches `main`, `member-1-auth`, `member-2-stations`, `member-3-reservations`, `member-4-billing`, `member-5-analytics`; each member commits on their branch, opens a Pull Request, and merges after the smoke test passes.

## 6. Routes (customer = `/…`, admin = `/admin/…`)

| Area | Routes |
|---|---|
| Auth | `/login`, `/register`, `/logout` (POST) |
| User | `/dashboard`, `/profile`, `/vehicles` (+`/new`, `/<id>/edit`, `/<id>/delete`), `/stations`, `/stations/<id>`, `/reservations` (+`/new`, `/<id>`, `/<id>/cancel`), `/sessions` (+`/start`, `/<id>`, `/<id>/complete`), `/bills` (+`/<id>`, `/<id>/pay`) |
| Admin | `/admin/dashboard`, `/admin/stations*`, `/admin/chargers*`, `/admin/reservations*`, `/admin/sessions*`, `/admin/tariffs*`, `/admin/bills`, `/admin/maintenance*`, `/admin/reports` |
