import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "goms_erp_new.db")

conn = sqlite3.connect(DATABASE)
cursor = conn.cursor()

# நாம க்ளீன் பண்ண வேண்டிய டேபிள்கள் மட்டும்
tables_to_clear = [
    'accounts', 'bills', 'bill_items', 'purchases', 'purchase_items', 
    'po', 'po_items', 'poq', 'work_progress', 'material_issues', 
    'material_issue_items', 'stock', 'stock_ledger', 'subcon_bills', 
    'subcon_bill_items', 'credit_notes', 'credit_note_items', 'indents', 
    'indent_items', 'vendor_quotes', 'quote_items', 'parties', 'projects',
    'payroll', 'employee_documents'
]

print("--- Clearing Old Transactional Data ---")
for table in tables_to_clear:
    try:
        cursor.execute(f"DELETE FROM {table}")
        print(f"Cleared {table}")
    except Exception as e:
        print(f"Skipped {table}: {e}")

conn.commit()
conn.close()
print("✅ All old data cleared successfully! You can now import fresh Tally data.")