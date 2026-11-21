"""MEMBER 4 - Tariffs table. Price changes create a new row so history stays intact."""
from models.db import execute, fetch_all, fetch_one, transaction
from utils import BusinessError, to_decimal_str


def list_all():
    return fetch_all("SELECT t.*, (SELECT COUNT(*) FROM Charging_Sessions cs WHERE cs.tariff_id=t.tariff_id) AS sessions_used "
                     "FROM Tariffs t ORDER BY t.is_active DESC, t.tariff_id DESC")


def get_active():
    return fetch_one("SELECT * FROM Tariffs WHERE is_active=1 ORDER BY tariff_id DESC LIMIT 1")


def create(name, price, activate):
    if not name:
        raise BusinessError("Tariff name is required.")
    price = to_decimal_str(price, "Price per kWh", maximum=1000)
    with transaction() as cur:
        if activate:
            cur.execute("UPDATE Tariffs SET is_active=0")
        cur.execute("INSERT INTO Tariffs (tariff_name, price_per_kwh, is_active) VALUES (%s,%s,%s)",
                    (name, price, 1 if activate else 0))


def update_price(tariff_id, price):
    price = to_decimal_str(price, "Price per kWh", maximum=1000)
    with transaction() as cur:
        cur.execute("SELECT * FROM Tariffs WHERE tariff_id=%s FOR UPDATE", (tariff_id,))
        old = cur.fetchone()
        if not old:
            raise BusinessError("Tariff not found.")
        if float(old["price_per_kwh"]) == price:
            raise BusinessError("The price is unchanged.")
        cur.execute("SELECT COUNT(*) AS n FROM Charging_Sessions WHERE tariff_id=%s", (tariff_id,))
        if cur.fetchone()["n"] == 0:
            cur.execute("UPDATE Tariffs SET price_per_kwh=%s WHERE tariff_id=%s", (price, tariff_id))
        else:  # keep the old row for historical bills; add a new version
            cur.execute("UPDATE Tariffs SET is_active=0 WHERE tariff_id=%s", (tariff_id,))
            if old["is_active"]:
                cur.execute("UPDATE Tariffs SET is_active=0")
            cur.execute("INSERT INTO Tariffs (tariff_name, price_per_kwh, is_active) VALUES (%s,%s,%s)",
                        (old["tariff_name"], price, old["is_active"]))


def set_active(tariff_id, active):
    with transaction() as cur:
        if active:
            cur.execute("UPDATE Tariffs SET is_active=0")
        cur.execute("UPDATE Tariffs SET is_active=%s WHERE tariff_id=%s", (1 if active else 0, tariff_id))
