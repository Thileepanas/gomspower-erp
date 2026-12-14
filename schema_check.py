import sqlite3
import os

DB_PATH = r"C:\Users\Accounts-1\OneDrive\Desktop\THILEEPAN\GOMS_ERP\goms_erp_new.db"

print("DB exists?", os.path.exists(DB_PATH))
print("Full path:", os.path.abspath(DB_PATH))

if not os.path.exists(DB_PATH):
    print("\n❌ DB file இல்ல!")
else:
    conn = sqlite3.connect(DB_PATH)
    for t in ("work_progress", "poq", "projects"):
        row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE name=?", (t,)
        ).fetchone()
        print(f"\n===== {t} =====")
        print(row[0] if row else "TABLE NOT FOUND")
    conn.close()