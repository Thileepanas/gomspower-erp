import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "goms_erp_new.db")

conn = sqlite3.connect(DATABASE)
cursor = conn.cursor()

# 'M' கேட்டகரில இருக்கற பழைய செலவுகளை டெலீட் பண்றோம்
cursor.execute("DELETE FROM accounts WHERE category = 'M'")
conn.commit()

print(f"Deleted {cursor.rowcount} old Material Issue expenses from Accounts.")
conn.close()