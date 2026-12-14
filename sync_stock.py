import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "goms_erp_new.db")

conn = sqlite3.connect(DATABASE)
print("⏳ Syncing BOQ items to Stock...")


boq_items = conn.execute("SELECT DISTINCT material_name, unit FROM poq").fetchall()

added_count = 0
for item in boq_items:
    material_name = item[0]
    unit = item[1] if item[1] else "Nos"
    
    
    existing = conn.execute("SELECT id FROM stock WHERE material_name = ?", (material_name,)).fetchone()
    
    if not existing:

        conn.execute("INSERT INTO stock (material_name, unit, opening_stock) VALUES (?, ?, 0)", (material_name, unit))
        added_count += 1
        print(f"✅ Added: {material_name}")

conn.commit()
conn.close()

if added_count > 0:
    print(f"\n🎉 Success! {added_count} items added to Inventory.")
else:
    print("\nℹ️ All BOQ items are already in Inventory.")