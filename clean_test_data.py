import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "goms_erp_new.db")

conn = sqlite3.connect(DATABASE)
cursor = conn.cursor()
cursor.execute("DELETE FROM accounts WHERE category IN ('Staff', 'Salary')")
conn.commit()

print(f"Deleted {cursor.rowcount} old test entries from Accounts.")
conn.close()