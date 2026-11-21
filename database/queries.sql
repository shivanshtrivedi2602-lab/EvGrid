USE evgrid;

-- ===== JOINs =====
-- 1. Reservations with user, station and charger (4-table JOIN)
SELECT r.reservation_id, u.full_name, s.station_name, c.charger_code, r.reservation_date, r.start_time, r.end_time, r.status
FROM Reservations r
JOIN Users u ON u.user_id = r.user_id
JOIN Chargers c ON c.charger_id = r.charger_id
JOIN Stations s ON s.station_id = c.station_id
ORDER BY r.reservation_date DESC LIMIT 10;

-- 2. Full billing chain: session -> tariff -> bill -> successful payment (LEFT JOIN keeps unpaid bills)
SELECT b.bill_id, cs.energy_kwh, t.price_per_kwh, b.total_amount, b.bill_status, p.method, p.paid_at
FROM Bills b
JOIN Charging_Sessions cs ON cs.session_id = b.session_id
JOIN Tariffs t ON t.tariff_id = cs.tariff_id
LEFT JOIN Payments p ON p.bill_id = b.bill_id AND p.payment_status = 'Success';

-- 3. Chargers that have never been used (LEFT JOIN + IS NULL)
SELECT c.charger_id, c.charger_code, s.station_name
FROM Chargers c JOIN Stations s ON s.station_id = c.station_id
LEFT JOIN Reservations r ON r.charger_id = c.charger_id
WHERE r.reservation_id IS NULL;

-- ===== Aggregates / GROUP BY / HAVING =====
-- 4. Chargers per station with availability
SELECT s.station_name, COUNT(c.charger_id) AS total, SUM(c.status = 'Available') AS available
FROM Stations s LEFT JOIN Chargers c ON c.station_id = s.station_id GROUP BY s.station_id, s.station_name;

-- 5. Monthly revenue and energy
SELECT DATE_FORMAT(p.paid_at, '%Y-%m') AS month, SUM(p.amount) AS revenue
FROM Payments p WHERE p.payment_status = 'Success' GROUP BY month ORDER BY month;

-- 6. HAVING: customers who consumed more than 50 kWh in total
SELECT u.full_name, COUNT(cs.session_id) AS sessions, ROUND(SUM(cs.energy_kwh), 2) AS total_kwh
FROM Users u
JOIN Reservations r ON r.user_id = u.user_id
JOIN Charging_Sessions cs ON cs.reservation_id = r.reservation_id
GROUP BY u.user_id, u.full_name HAVING SUM(cs.energy_kwh) > 50 ORDER BY total_kwh DESC;

-- 7. HAVING: stations with at least 5 completed sessions
SELECT s.station_name, COUNT(*) AS sessions
FROM Charging_Sessions cs
JOIN Reservations r ON r.reservation_id = cs.reservation_id
JOIN Chargers c ON c.charger_id = r.charger_id
JOIN Stations s ON s.station_id = c.station_id
WHERE cs.status = 'Completed' GROUP BY s.station_id, s.station_name HAVING COUNT(*) >= 5;

-- ===== Business-rule queries =====
-- 8. Overlap check used before inserting a reservation (new slot 10:00-11:00 on a charger/date)
SELECT 1 FROM Reservations
WHERE charger_id = 1 AND reservation_date = CURDATE() AND status IN ('Pending','Confirmed')
  AND '10:00' < end_time AND '11:00' > start_time;

-- 9. Subquery: users with unpaid bills
SELECT full_name FROM Users WHERE user_id IN (
  SELECT r.user_id FROM Bills b JOIN Charging_Sessions cs ON cs.session_id = b.session_id
  JOIN Reservations r ON r.reservation_id = cs.reservation_id WHERE b.bill_status = 'Unpaid');

-- ===== Transaction example: completing a session =====
-- START TRANSACTION;
--   UPDATE Charging_Sessions SET end_time=NOW(), energy_kwh=10, status='Completed' WHERE session_id=?;
--   INSERT INTO Bills (session_id, total_amount) VALUES (?, 10 * <tariff rate>);
--   UPDATE Reservations SET status='Completed' WHERE reservation_id=?;
--   UPDATE Chargers SET status='Available' WHERE charger_id=?;
-- COMMIT;
