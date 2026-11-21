"""Generates database/sample_data.sql (run once; output is committed).
Dates are relative to NOW() so charts always have recent data."""
import random
from werkzeug.security import generate_password_hash

random.seed(42)
H = lambda p: generate_password_hash(p, method="pbkdf2:sha256")
out = ["USE evgrid;", ""]
q = lambda s: "'" + s.replace("'", "''") + "'"

out.append("-- Users (admin: admin@evgrid.com / Admin@123 ; customers: password User@1234)")
users = [("Admin User", "admin@evgrid.com", "9000000001", "Admin@123", "ADMIN"),
         ("Rahul Sharma", "rahul@example.com", "9876500001", "User@1234", "USER"),
         ("Priya Nair", "priya@example.com", "9876500002", "User@1234", "USER"),
         ("Amit Verma", "amit@example.com", "9876500003", "User@1234", "USER"),
         ("Sneha Kulkarni", "sneha@example.com", "9876500004", "User@1234", "USER"),
         ("Karan Mehta", "karan@example.com", "9876500005", "User@1234", "USER")]
out.append("INSERT INTO Users (user_id, full_name, email, phone, password_hash, role, created_at) VALUES")
out.append(",\n".join(f"({i+1}, {q(n)}, {q(e)}, {q(p)}, {q(H(pw))}, {q(r)}, DATE_SUB(NOW(), INTERVAL {200-i*10} DAY))"
                      for i, (n, e, p, pw, r) in enumerate(users)) + ";")

vehicles = [(2, "My Nexon", "Tata Nexon EV Max", "MH12EV1001", "Car"), (2, "City Scooter", "Ather 450X", "MH12EV1002", "Scooter"),
            (3, "Tiago", "Tata Tiago EV", "MH14EV2001", "Car"), (4, "Zs", "MG ZS EV", "KA01EV3001", "Car"),
            (5, "Ola", "Ola S1 Pro", "MH12EV4001", "Scooter"), (6, "Kona", "Hyundai Kona Electric", "DL01EV5001", "Car")]
out += ["", "INSERT INTO Vehicles (vehicle_id, user_id, vehicle_name, vehicle_model, registration_no, vehicle_type) VALUES",
        ",\n".join(f"({i+1}, {u}, {q(n)}, {q(m)}, {q(r)}, {q(t)})" for i, (u, n, m, r, t) in enumerate(vehicles)) + ";"]

stations = [("GreenVolt Hub", "Baner Road, Near City Mall", "Pune"), ("EcoCharge Point", "FC Road, Shivajinagar", "Pune"),
            ("PowerPlug Central", "Andheri East, Link Road", "Mumbai"), ("Voltway Station", "Whitefield Main Road", "Bengaluru")]
out += ["", "INSERT INTO Stations (station_id, station_name, address, city, status) VALUES",
        ",\n".join(f"({i+1}, {q(n)}, {q(a)}, {q(c)}, 'Active')" for i, (n, a, c) in enumerate(stations)) + ";"]

chargers = []  # (station, code, type, kw, status)
for sid in range(1, 5):
    for n in range(1, 4):
        chargers.append((sid, f"CH-0{n}", "DC Fast" if n == 1 else "AC", 50 if n == 1 else 7.4, "Available"))
chargers[11] = (4, "CH-03", "AC", 7.4, "Maintenance")  # Voltway CH-03 under maintenance
out += ["", "INSERT INTO Chargers (charger_id, station_id, charger_code, charger_type, power_kw, status) VALUES",
        ",\n".join(f"({i+1}, {s}, {q(c)}, {q(t)}, {k}, {q(st)})" for i, (s, c, t, k, st) in enumerate(chargers)) + ";"]

out += ["", "INSERT INTO Tariffs (tariff_id, tariff_name, price_per_kwh, is_active, created_at) VALUES",
        "(1, 'Standard 2025', 12.00, 0, DATE_SUB(NOW(), INTERVAL 240 DAY)),",
        "(2, 'Standard 2026', 14.50, 1, DATE_SUB(NOW(), INTERVAL 90 DAY));"]

res, sess, bills, pays = [], [], [], []
rid = sid = 0
owner_vehicle = {2: [1, 2], 3: [3], 4: [4], 5: [5], 6: [6]}
for _ in range(36):
    rid += 1; sid += 1
    days_ago = random.randint(3, 170)
    uid = random.choice(list(owner_vehicle)); veh = random.choice(owner_vehicle[uid])
    ch = random.randint(1, 11)
    hour = random.randint(7, 20); mins = random.choice([30, 45, 60, 90, 120])
    kw = float(chargers[ch - 1][3]); kwh = round(min(kw * mins / 60 * random.uniform(0.55, 0.85), 60), 2)
    tariff, rate = (1, 12.0) if days_ago > 90 else (2, 14.5)
    total = round(kwh * rate, 2)
    st = f"DATE_ADD(DATE_SUB(CURDATE(), INTERVAL {days_ago} DAY), INTERVAL {hour} HOUR)"
    en = f"DATE_ADD({st}, INTERVAL {mins} MINUTE)"
    res.append(f"({rid}, {uid}, {veh}, {ch}, DATE_SUB(CURDATE(), INTERVAL {days_ago} DAY), '{hour:02d}:00', "
               f"'{(hour*60+mins)//60:02d}:{(hour*60+mins)%60:02d}', 'Completed', DATE_SUB({st}, INTERVAL 1 DAY))")
    sess.append(f"({sid}, {rid}, {tariff}, {st}, {en}, {kwh}, 'Completed')")
    paid = days_ago > 5 or sid % 2 == 0
    bills.append(f"({sid}, {sid}, {total}, {q('Paid' if paid else 'Unpaid')}, {en})")
    if paid:
        if sid == 7:  # a failed attempt before the successful one
            pays.append(f"({len(pays)+1}, {sid}, {total}, 'Card', 'Failed', {en})")
        pays.append(f"({len(pays)+1}, {sid}, {total}, {q(random.choice(['UPI','Card','Net Banking']))}, 'Success', DATE_ADD({en}, INTERVAL 5 MINUTE))")

# upcoming / other-state reservations (relative to today)
extra = [(2, 1, 1, "DATE_ADD(CURDATE(), INTERVAL 1 DAY)", "10:00", "11:00", "Pending"),
         (3, 3, 2, "DATE_ADD(CURDATE(), INTERVAL 2 DAY)", "14:00", "15:30", "Confirmed"),
         (4, 4, 4, "CURDATE()", "23:00", "23:59", "Confirmed"),
         (5, 5, 7, "DATE_SUB(CURDATE(), INTERVAL 1 DAY)", "09:00", "10:00", "Cancelled")]
for uid, veh, ch, d, s, e, stt in extra:
    rid += 1
    res.append(f"({rid}, {uid}, {veh}, {ch}, {d}, '{s}', '{e}', '{stt}', NOW())")

out += ["", "INSERT INTO Reservations (reservation_id, user_id, vehicle_id, charger_id, reservation_date, start_time, end_time, status, created_at) VALUES",
        ",\n".join(res) + ";",
        "", "INSERT INTO Charging_Sessions (session_id, reservation_id, tariff_id, start_time, end_time, energy_kwh, status) VALUES",
        ",\n".join(sess) + ";",
        "", "INSERT INTO Bills (bill_id, session_id, total_amount, bill_status, generated_at) VALUES", ",\n".join(bills) + ";",
        "", "INSERT INTO Payments (payment_id, bill_id, amount, method, payment_status, paid_at) VALUES", ",\n".join(pays) + ";",
        "", "INSERT INTO Maintenance_Records (charger_id, description, maintenance_date, status) VALUES",
        "(12, 'Connector overheating - replace cable assembly', CURDATE(), 'In Progress'),",
        "(1, 'Quarterly inspection and firmware update', DATE_SUB(CURDATE(), INTERVAL 30 DAY), 'Completed'),",
        "(5, 'Display replacement', DATE_SUB(CURDATE(), INTERVAL 60 DAY), 'Completed');"]
open("database/sample_data.sql", "w").write("\n".join(out) + "\n")
print("written", rid, "reservations")
