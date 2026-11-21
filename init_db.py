"""Creates the evgrid database, tables and sample data.  Usage: python init_db.py [--no-sample]"""
import sys
from pathlib import Path

import pymysql

from config import Config


def run_script(cur, path):
    sql = Path(path).read_text(encoding="utf-8")
    lines = [l for l in sql.splitlines() if not l.strip().startswith("--")]
    for stmt in "\n".join(lines).split(";\n"):
        if stmt.strip().rstrip(";"):
            cur.execute(stmt.strip().rstrip(";"))


def main():
    conn = pymysql.connect(host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_USER,
                           password=Config.DB_PASSWORD, charset="utf8mb4", autocommit=True)
    with conn.cursor() as cur:
        run_script(cur, "database/schema.sql")
        print("Schema created.")
        if "--no-sample" not in sys.argv:
            run_script(cur, "database/sample_data.sql")
            print("Sample data loaded.")
            print("Admin login: admin@evgrid.com / Admin@123   |   User login: rahul@example.com / User@1234")
    conn.close()


if __name__ == "__main__":
    main()
