import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "goms_erp_new.db")

conn = sqlite3.connect(DATABASE)
cursor = conn.cursor()
print("⏳ Fixing Database...")

try:
    conn.execute("ALTER TABLE po_items ADD COLUMN unit TEXT")
    print("✅ Added 'unit' column to 'po_items' table.")
except sqlite3.OperationalError:
    pass

try:
    conn.execute("ALTER TABLE poq ADD COLUMN unit TEXT")
    print("✅ Added 'unit' to 'poq' table.")
except sqlite3.OperationalError:
    pass

try:
    conn.execute("ALTER TABLE poq ADD COLUMN rate REAL")
    print("✅ Added 'rate' to 'poq' table.")
except sqlite3.OperationalError:
    pass

try:
    conn.execute("ALTER TABLE poq ADD COLUMN amount REAL")
    print("✅ Added 'amount' to 'poq' table.")
except sqlite3.OperationalError:
    pass

try:
    conn.execute("ALTER TABLE purchases ADD COLUMN round_off REAL DEFAULT 0")
        
    print("✅ Added 'round_off' column to 'purchases' table.")
except sqlite3.OperationalError:
    print("ℹ️ 'round_off' already exists.")

conn.commit()
conn.close()
print("🎉 Database Fixed! Now restart your app.")