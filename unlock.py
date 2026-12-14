import sqlite3

conn = sqlite3.connect('goms_erp_new.db')
conn.execute("UPDATE work_progress SET is_billed_supply=0, is_billed_erection=0")

conn.commit()
conn.close()

print("Success! All Work Progress entries are now unlocked.")