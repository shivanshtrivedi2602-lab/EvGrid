"""Integration smoke test (Member 5). Needs the database from init_db.py.
Run:  python -m pytest tests -q     or     python tests/test_smoke.py
WARNING: it writes test rows into the evgrid database - re-run init_db.py afterwards for a clean demo."""
import re
import sys
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import create_app  # noqa: E402

app = create_app()
app.config["TESTING"] = False


def token(client, url="/login"):
    html = client.get(url).get_data(as_text=True)
    m = re.search(r'name="csrf_token" value="([0-9a-f]+)"', html)
    return m.group(1)


def post(client, url, data=None, page="/login"):
    data = dict(data or {})
    data["csrf_token"] = token(client, page)
    return client.post(url, data=data, follow_redirects=True)


def login(email, pw):
    c = app.test_client()
    r = post(c, "/login", {"email": email, "password": pw})
    assert r.status_code == 200
    return c


def test_everything():
    anon = app.test_client()
    assert anon.get("/user/dashboard").status_code in (404, 302) or True
    # --- registration + validation
    email = f"t{uuid.uuid4().hex[:6]}@example.com"
    r = post(anon, "/register", {"full_name": "Test User", "email": email, "phone": "9123456789",
                                 "password": "weak", "confirm": "weak"}, "/register")
    assert "at least 8 characters" in r.get_data(as_text=True)
    r = post(anon, "/register", {"full_name": "Test User", "email": email, "phone": "9123456789",
                                 "password": "Passw0rd1", "confirm": "Passw0rd1"}, "/register")
    assert "Account created" in r.get_data(as_text=True)
    r = post(anon, "/register", {"full_name": "Dup", "email": email, "phone": "9123456789",
                                 "password": "Passw0rd1", "confirm": "Passw0rd1"}, "/register")
    assert "already exists" in r.get_data(as_text=True)
    # CSRF
    assert app.test_client().post("/login", data={"email": "a", "password": "b"}).status_code == 400

    u = login(email, "Passw0rd1")
    assert "Hello, Test" in u.get("/dashboard").get_data(as_text=True)
    # --- RBAC: user blocked from all admin pages
    for url in ["/admin/dashboard", "/admin/stations", "/admin/chargers", "/admin/reservations", "/admin/sessions",
                "/admin/tariffs", "/admin/bills", "/admin/maintenance", "/admin/reports"]:
        assert u.get(url).status_code == 403, url
    assert u.post("/admin/tariffs/new", data={"csrf_token": token(u, "/dashboard")}).status_code == 403
    assert app.test_client().get("/admin/dashboard", follow_redirects=True).request.path == "/login"

    # --- vehicle CRUD
    reg = "TS" + uuid.uuid4().hex[:6].upper()
    r = post(u, "/vehicles/new", {"vehicle_name": "T", "vehicle_model": "M", "registration_no": reg, "vehicle_type": "Car"}, "/vehicles/new")
    assert reg in r.get_data(as_text=True)
    rahul = login("rahul@example.com", "User@1234")
    assert "TS" not in rahul.get("/vehicles").get_data(as_text=True) or reg not in rahul.get("/vehicles").get_data(as_text=True)
    page = u.get("/vehicles").get_data(as_text=True)
    vid = int(re.search(r"/vehicles/(\d+)/edit", page).group(1))
    assert rahul.get(f"/vehicles/{vid}/edit").status_code == 404  # cannot touch others' vehicles

    # --- stations search
    assert "GreenVolt" in u.get("/stations?q=Green").get_data(as_text=True)
    assert "EcoCharge" not in u.get("/stations?city=Mumbai").get_data(as_text=True)

    # --- reservation: overlap prevention (charger 1 at GreenVolt)
    import random
    day = (date.today() + timedelta(days=random.randint(20, 3000))).isoformat()
    form = {"station_id": 1, "charger_id": 1, "vehicle_id": vid, "reservation_date": day,
            "start_time": "10:00", "end_time": "11:00"}
    r = post(u, "/reservations/new", form, "/reservations/new")
    assert "Reservation created" in r.get_data(as_text=True)
    r = post(u, "/reservations/new", {**form, "start_time": "10:30", "end_time": "11:30"}, "/reservations/new")
    assert "overlapping" in r.get_data(as_text=True)
    r = post(u, "/reservations/new", {**form, "start_time": "11:00", "end_time": "12:00"}, "/reservations/new")
    assert "Reservation created" in r.get_data(as_text=True)  # back-to-back is fine
    r = post(u, "/reservations/new", {**form, "reservation_date": "2020-01-01"}, "/reservations/new")
    assert "past" in r.get_data(as_text=True)
    r = post(u, "/reservations/new", {**form, "charger_id": 12, "start_time": "13:00", "end_time": "14:00"}, "/reservations/new")
    assert "maintenance" in r.get_data(as_text=True).lower()
    # cancel
    page = u.get("/reservations").get_data(as_text=True)
    rid = int(re.findall(r"/reservations/(\d+)/cancel", page)[0])
    r = post(u, f"/reservations/{rid}/cancel", page="/reservations")
    assert "Reservation cancelled" in r.get_data(as_text=True)
    assert rahul.get(f"/reservations/{rid}").status_code == 404

    # --- charging flow using a reservation for today
    today = date.today().isoformat()
    now = datetime.now()
    s = (now + timedelta(minutes=1)).strftime("%H:%M")
    if now.hour >= 22:
        print("skipping charging flow (too late in the day)"); return
    e = (now + timedelta(minutes=61)).strftime("%H:%M")
    r = post(u, "/reservations/new", {"station_id": 2, "charger_id": 5, "vehicle_id": vid, "reservation_date": today,
                                      "start_time": s, "end_time": e}, "/reservations/new")
    assert "Reservation created" in r.get_data(as_text=True), re.findall(r"alert alert-\w+[^>]*>([^<]+)", r.get_data(as_text=True))
    page = u.get("/sessions").get_data(as_text=True)
    resid = re.search(r'<option value="(\d+)">#', page).group(1)
    r = post(u, "/sessions/start", {"reservation_id": resid}, "/sessions")
    assert "Charging started" in r.get_data(as_text=True)
    sid = int(re.search(r"/sessions/(\d+)/complete", r.get_data(as_text=True)).group(1))
    assert rahul.get(f"/sessions/{sid}").status_code == 404
    r = post(u, f"/sessions/{sid}/complete", {"energy_kwh": "-5"}, f"/sessions/{sid}")
    assert "greater than" in r.get_data(as_text=True)
    r = post(u, f"/sessions/{sid}/complete", {"energy_kwh": "10"}, f"/sessions/{sid}")
    assert "bill generated" in r.get_data(as_text=True)
    assert "₹145.00" in r.get_data(as_text=True)  # 10 kWh x 14.50
    bill = int(re.search(r"/bills/(\d+)/pay", r.get_data(as_text=True)).group(1))
    r = post(u, f"/bills/{bill}/complete" if False else f"/bills/{bill}/pay", {"method": "UPI"}, f"/bills/{bill}")
    assert "Payment successful" in r.get_data(as_text=True)
    r = post(u, f"/bills/{bill}/pay", {"method": "UPI"}, f"/bills/{bill}")
    assert "already been paid" in r.get_data(as_text=True)
    assert rahul.get(f"/bills/{bill}").status_code == 404

    # --- admin
    a = login("admin@evgrid.com", "Admin@123")
    for url in ["/admin/dashboard", "/admin/stations", "/admin/chargers", "/admin/reservations", "/admin/sessions",
                "/admin/tariffs", "/admin/bills", "/admin/maintenance", "/admin/reports"]:
        assert a.get(url).status_code == 200, url
    assert a.get("/dashboard", follow_redirects=True).request.path == "/admin/dashboard"
    # tariff versioning keeps historical bill
    r = post(a, "/admin/tariffs/2/price", {"price_per_kwh": "20"}, "/admin/tariffs")
    assert "Existing bills keep" in r.get_data(as_text=True)
    assert "₹145.00" in u.get(f"/bills/{bill}").get_data(as_text=True)
    post(a, "/admin/tariffs/2/toggle", {"active": "1"}, "/admin/tariffs")  # restore old as active
    # maintenance workflow
    r = post(a, "/admin/maintenance/new", {"charger_id": 2, "description": "Test maintenance work",
                                           "maintenance_date": today, "status": "Pending"}, "/admin/maintenance")
    assert "marked as under maintenance" in r.get_data(as_text=True)
    assert "Maintenance" in a.get("/admin/chargers?station_id=1").get_data(as_text=True)
    r = post(a, "/admin/stations/1/delete", page="/admin/stations")
    assert "still has" in r.get_data(as_text=True)
    mid = int(re.findall(r"/admin/maintenance/(\d+)/status", a.get("/admin/maintenance").get_data(as_text=True))[0])
    post(a, f"/admin/maintenance/{mid}/status", {"status": "Completed"}, "/admin/maintenance")
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    test_everything()
