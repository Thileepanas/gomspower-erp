import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "goms_erp_new.db")

if not os.path.exists(DATABASE):
    print("❌ Database file not found! Please run 'python app.py' first to create it.")
    exit()

conn = sqlite3.connect(DATABASE)

# டேபிள்ல ஏற்கனவே அந்த காலம் (Column) இருக்கான்னு செக் பண்ற ஃபங்க்ஷன்
def add_column(table, column, col_type):
    try:
        cursor = conn.execute(f"PRAGMA table_info({table})")
        columns = [info[1] for info in cursor.fetchall()]
        
        if column not in columns:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
            print(f"✅ Added '{column}' column to '{table}' table.")
        else:
            print(f"ℹ️ '{column}' already exists in '{table}' table.")
    except sqlite3.OperationalError as e:
        print(f"⚠️ Error updating {table}: {e}")

print("⏳ Updating Database, Please wait...")
print("--------------------------------------")

# 1. பழைய டேபிள்களில் புது காலம்களை ஆட் பண்றோம்
add_column("purchases", "po_number", "TEXT")
add_column("labour", "project_name", "TEXT")
add_column("accounts", "project_name", "TEXT")
add_column("accounts", "paid_name", "TEXT")
add_column("accounts", "category", "TEXT")
add_column("po", "delivery_address", "TEXT")
add_column("po", "quotation_no", "TEXT")
add_column("po_items", "unit", "TEXT") 
add_column("poq", "unit", "TEXT")
add_column("poq", "rate", "REAL")
add_column("poq", "amount", "REAL")
add_column("work_progress", "is_billed", "INTEGER DEFAULT 0")
add_column("poq", "unit", "TEXT")
add_column("poq", "rate", "REAL")
add_column("poq", "amount", "REAL")
add_column("po_items", "unit", "TEXT")
add_column("purchases", "md_approval", "TEXT DEFAULT 'Pending'")
add_column("poq", "amount", "REAL")

# --------------------------------------------------

# 2. புது டேபிள்களை உருவாக்குறோம் (இவை ஏற்கனவே இருந்தா ஸ்கிப் பண்ணும்)

# Parties (Client & Vendor)
conn.execute("""
    CREATE TABLE IF NOT EXISTS parties (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        party_name TEXT NOT NULL,
        party_type TEXT NOT NULL, 
        contact_number TEXT,
        email TEXT,
        gstin TEXT,
        address TEXT,
        opening_balance REAL DEFAULT 0
    )
""")
print("✅ Checked 'parties' table.")

# POQ
conn.execute("""
    CREATE TABLE IF NOT EXISTS poq (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_name TEXT NOT NULL,
        material_name TEXT NOT NULL,
        quantity REAL DEFAULT 0,
        req_date TEXT,
        status TEXT DEFAULT 'Pending'
    )
""")
print("✅ Checked 'poq' table.")

# PO Header
conn.execute("""
    CREATE TABLE IF NOT EXISTS po (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_name TEXT NOT NULL,
        vendor_name TEXT NOT NULL,
        po_date TEXT,
        delivery_address TEXT,
        quotation_no TEXT,
        status TEXT DEFAULT 'Ordered'
    )
""")
print("✅ Checked 'po' table.")

# PO Items
conn.execute("""
    CREATE TABLE IF NOT EXISTS po_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        po_id INTEGER NOT NULL,
        material_name TEXT NOT NULL,
        hsn_code TEXT,
        quantity REAL DEFAULT 0,
        unit TEXT,
        rate REAL DEFAULT 0
    )
""")
print("✅ Checked 'po_items' table.")

# Labour Attendance
conn.execute("""
    CREATE TABLE IF NOT EXISTS labour_attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        labour_id INTEGER NOT NULL,
        attendance_date TEXT NOT NULL,
        status TEXT NOT NULL,
        project_name TEXT
    )
""")
print("✅ Checked 'labour_attendance' table.")

# Sales Bills Header
conn.execute("""
    CREATE TABLE IF NOT EXISTS bills (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_name TEXT NOT NULL,
        bill_no TEXT NOT NULL,
        bill_date TEXT,
        total_value REAL DEFAULT 0
    )
""")
print("✅ Checked 'bills' table.")

# Sales Bill Items (Multi-item)
conn.execute("""
    CREATE TABLE IF NOT EXISTS bill_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bill_id INTEGER NOT NULL,
        description TEXT NOT NULL,
        hsn_sac TEXT,
        quantity REAL DEFAULT 0,
        rate REAL DEFAULT 0,
        gst_rate REAL DEFAULT 0,
        basic_amount REAL DEFAULT 0,
        gst_amount REAL DEFAULT 0,
        total_amount REAL DEFAULT 0
    )
""")
print("✅ Checked 'bill_items' table.")

# Stock Ledger
conn.execute("""
    CREATE TABLE IF NOT EXISTS stock_ledger (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        material_name TEXT NOT NULL,
        transaction_date TEXT,
        transaction_type TEXT NOT NULL,
        invoice_no TEXT,
        project_name TEXT,
        quantity REAL DEFAULT 0,
        rate REAL DEFAULT 0
    )
""")
print("✅ Checked 'stock_ledger' table.")

# Material Issue Header
conn.execute("""
    CREATE TABLE IF NOT EXISTS material_issues (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_name TEXT NOT NULL,
        issue_date TEXT,
        issued_to TEXT
    )
""")
print("✅ Checked 'material_issues' table.")

# Material Issue Items
conn.execute("""
    CREATE TABLE IF NOT EXISTS material_issue_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        issue_id INTEGER NOT NULL,
        material_name TEXT NOT NULL,
        quantity REAL DEFAULT 0,
        rate REAL DEFAULT 0,
        amount REAL DEFAULT 0
    )
""")
print("✅ Checked 'material_issue_items' table.")

# Work Progress (Measurement Book)
conn.execute("""
    CREATE TABLE IF NOT EXISTS work_progress (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_name TEXT NOT NULL,
        boq_item_id INTEGER NOT NULL,
        work_date TEXT,
        qty_done REAL DEFAULT 0,
        remarks TEXT
    )
""")
print("✅ Checked 'work_progress' table.")

# Purchases-ல MD Approval Status
add_column("purchases", "md_approval", "TEXT DEFAULT 'Pending'")

# GSTR-2B Data (தனி டேபிள்)
conn.execute("""
    CREATE TABLE IF NOT EXISTS gstr2b_data (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        supplier_gstin TEXT,
        supplier_name TEXT,
        invoice_number TEXT,
        invoice_date TEXT,
        total_value REAL DEFAULT 0,
        match_status TEXT DEFAULT 'Unmatched'
    )
""")
print("✅ Checked 'gstr2b_data' table.")

conn.commit()
conn.close()
print("--------------------------------------")
print("🎉 Database Update Complete! Don't delete DB next time.")