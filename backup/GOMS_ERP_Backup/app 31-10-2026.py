from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash,
    send_file
)
import sqlite3
import os
import hashlib
import hmac
import secrets
from datetime import datetime

# ----------------------------------
# APPLICATION SETTINGS
# ----------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "goms_erp_new.db")

app = Flask(__name__)
app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY",
    "goms-local-development-key-change-before-deployment"
)

# ----------------------------------
# NUMBER TO WORDS CONVERTER
# ----------------------------------
def num_to_words(num):
    units = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]
    
    def two_digit(n):
        if n < 20: return units[n]
        return tens[n // 10] + (" " + units[n % 10] if n % 10 != 0 else "")
        
    def three_digit(n):
        if n < 100: return two_digit(n)
        return units[n // 100] + " Hundred" + (" and " + two_digit(n % 100) if n % 100 != 0 else "")
        
    parts = f"{num:.2f}".split(".")
    rupees = int(parts[0])
    paise = int(parts[1])
    
    words = ""
    if rupees == 0:
        words = "Zero"
    else:
        if rupees >= 10000000:
            words += two_digit(rupees // 10000000) + " Crore "
            rupees %= 10000000
        if rupees >= 100000:
            words += two_digit(rupees // 100000) + " Lakh "
            rupees %= 100000
        if rupees >= 1000:
            words += two_digit(rupees // 1000) + " Thousand "
            rupees %= 1000
        if rupees > 0:
            words += three_digit(rupees)
            
    words = "Rupees " + words.strip()
    if paise > 0:
        words += " and " + two_digit(paise) + " Paise"
    return words + " Only."


# ----------------------------------
# PASSWORD SECURITY
# ----------------------------------

def hash_password(password, salt=None):
    if salt is None:
        salt = secrets.token_hex(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 200000
    ).hex()
    return salt, password_hash

def verify_password(password, salt, expected_hash):
    _, actual_hash = hash_password(password, salt)
    return hmac.compare_digest(actual_hash, expected_hash)

# ----------------------------------
# DATABASE CONNECTION
# ----------------------------------

def get_db():
    conn = sqlite3.connect(DATABASE, timeout=20)
    conn.row_factory = sqlite3.Row
    return conn

# ----------------------------------
# CREATE DATABASE TABLES
# ----------------------------------

def init_db():
    conn = get_db()

    conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, salt TEXT NOT NULL, password_hash TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS projects (id INTEGER PRIMARY KEY AUTOINCREMENT, project_name TEXT NOT NULL, client_name TEXT NOT NULL, work_order TEXT, project_value REAL DEFAULT 0, start_date TEXT, status TEXT DEFAULT 'Planning')")
    conn.execute("CREATE TABLE IF NOT EXISTS purchases (id INTEGER PRIMARY KEY AUTOINCREMENT, po_number TEXT, project_name TEXT NOT NULL, supplier_name TEXT NOT NULL, invoice_number TEXT NOT NULL, invoice_date TEXT, material_description TEXT, quantity REAL DEFAULT 0, rate REAL DEFAULT 0, gst_rate REAL DEFAULT 0, subtotal REAL DEFAULT 0, gst_amount REAL DEFAULT 0, total_amount REAL DEFAULT 0)")
    conn.execute("CREATE TABLE IF NOT EXISTS stock (id INTEGER PRIMARY KEY AUTOINCREMENT, material_code TEXT, material_name TEXT NOT NULL, unit TEXT, opening_stock REAL DEFAULT 0, stock_in REAL DEFAULT 0, stock_out REAL DEFAULT 0, reorder_level REAL DEFAULT 0)")
    conn.execute("CREATE TABLE IF NOT EXISTS labour (id INTEGER PRIMARY KEY AUTOINCREMENT, labour_name TEXT NOT NULL, designation TEXT, daily_wage REAL DEFAULT 0, contact_number TEXT, join_date TEXT, project_name TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS accounts (id INTEGER PRIMARY KEY AUTOINCREMENT, transaction_date TEXT, description TEXT NOT NULL, amount REAL DEFAULT 0, transaction_type TEXT NOT NULL, project_name TEXT, paid_name TEXT, category TEXT)")
    
    # Bills Header
    conn.execute("CREATE TABLE IF NOT EXISTS bills (id INTEGER PRIMARY KEY AUTOINCREMENT, project_name TEXT NOT NULL, bill_no TEXT NOT NULL, bill_date TEXT, total_value REAL DEFAULT 0)")
    
    # Bills Items (Multi-item)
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

    conn.execute("CREATE TABLE IF NOT EXISTS stock_ledger (id INTEGER PRIMARY KEY AUTOINCREMENT, material_name TEXT NOT NULL, transaction_date TEXT, transaction_type TEXT NOT NULL, invoice_no TEXT, project_name TEXT, quantity REAL DEFAULT 0, rate REAL DEFAULT 0)")
    conn.execute("CREATE TABLE IF NOT EXISTS parties (id INTEGER PRIMARY KEY AUTOINCREMENT, party_name TEXT NOT NULL, party_type TEXT NOT NULL, contact_number TEXT, email TEXT, gstin TEXT, address TEXT, opening_balance REAL DEFAULT 0)")
    conn.execute("CREATE TABLE IF NOT EXISTS poq (id INTEGER PRIMARY KEY AUTOINCREMENT, project_name TEXT NOT NULL, material_name TEXT NOT NULL, quantity REAL DEFAULT 0, req_date TEXT, status TEXT DEFAULT 'Pending')")
    conn.execute("CREATE TABLE IF NOT EXISTS po (id INTEGER PRIMARY KEY AUTOINCREMENT, project_name TEXT NOT NULL, vendor_name TEXT NOT NULL, po_date TEXT, delivery_address TEXT, quotation_no TEXT, status TEXT DEFAULT 'Ordered')")
    conn.execute("CREATE TABLE IF NOT EXISTS po_items (id INTEGER PRIMARY KEY AUTOINCREMENT, po_id INTEGER NOT NULL, material_name TEXT NOT NULL, hsn_code TEXT, quantity REAL DEFAULT 0, rate REAL DEFAULT 0)")
    conn.execute("CREATE TABLE IF NOT EXISTS labour_attendance (id INTEGER PRIMARY KEY AUTOINCREMENT, labour_id INTEGER NOT NULL, attendance_date TEXT NOT NULL, status TEXT NOT NULL, project_name TEXT)")

        # Material Issue Header
    conn.execute("""
        CREATE TABLE IF NOT EXISTS material_issues (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_name TEXT NOT NULL,
            issue_date TEXT,
            issued_to TEXT
        )
    """)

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

    conn.commit()

    user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if user_count == 0:
        salt, password_hash = hash_password("ChangeMe@123")
        conn.execute("INSERT INTO users (username, salt, password_hash) VALUES (?, ?, ?)", ("admin", salt, password_hash))
        conn.commit()

    conn.close()


# ----------------------------------
# LOGIN & DASHBOARD
# ----------------------------------

@app.route("/", methods=["GET", "POST"])
def login():
    if session.get("username"):
        return redirect(url_for("dashboard"))

    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = get_db()
        user = conn.execute("SELECT username, salt, password_hash FROM users WHERE username = ?", (username,)).fetchone()
        conn.close()

        if user and verify_password(password, user["salt"], user["password_hash"]):
            session["username"] = user["username"]
            return redirect(url_for("dashboard"))

        error = "Invalid username or password."

    return render_template("login.html", error=error)


@app.route("/dashboard")
def dashboard():
    if not session.get("username"):
        return redirect(url_for("login"))

    conn = get_db()
    try: total_projects = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
    except: total_projects = 0
    try: total_project_value = conn.execute("SELECT SUM(project_value) FROM projects").fetchone()[0] or 0
    except: total_project_value = 0
    try: total_sales = conn.execute("SELECT SUM(total_value) FROM bills").fetchone()[0] or 0
    except: total_sales = 0
    try: total_labour = conn.execute("SELECT COUNT(*) FROM labour").fetchone()[0]
    except: total_labour = 0
    conn.close()

    return render_template("dashboard.html", total_projects=total_projects, total_project_value=total_project_value, total_sales=total_sales, total_labour=total_labour)


# ----------------------------------
# PROJECTS
# ----------------------------------

@app.route("/projects", methods=["GET", "POST"])
def projects():
    if not session.get("username"):
        return redirect(url_for("login"))

    conn = get_db()
    if request.method == "POST":
        project_name = request.form.get("project_name", "").strip()
        client_name = request.form.get("client_name", "").strip()
        work_order = request.form.get("work_order", "").strip()
        start_date = request.form.get("start_date", "")
        status = request.form.get("status", "Planning")

        try:
            project_value = float(request.form.get("project_value") or 0)
            if not project_name or not client_name:
                flash("Project Name and Client Name are required.", "error")
            else:
                conn.execute("INSERT INTO projects (project_name, client_name, work_order, project_value, start_date, status) VALUES (?, ?, ?, ?, ?, ?)", (project_name, client_name, work_order, project_value, start_date, status))
                conn.commit()
                flash("Project saved successfully!", "success")
                conn.close()
                return redirect(url_for("projects"))
        except ValueError:
            flash("Please enter a valid Project Value.", "error")

    project_list = conn.execute("SELECT * FROM projects ORDER BY id DESC").fetchall()
    debtors = conn.execute("SELECT party_name FROM parties WHERE party_type = 'Debtor' ORDER BY party_name").fetchall()
    conn.close()
    return render_template("projects.html", projects=project_list, debtors=debtors)

@app.route("/projects/delete/<int:id>")
def delete_project(id):
    if not session.get("username"):
        return redirect(url_for("login"))
    conn = get_db()
    conn.execute("DELETE FROM projects WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash("Project deleted successfully!", "success")
    return redirect(url_for("projects"))

@app.route("/projects/edit/<int:id>", methods=["GET", "POST"])
def edit_project(id):
    if not session.get("username"):
        return redirect(url_for("login"))
    conn = get_db()
    if request.method == "POST":
        project_name = request.form.get("project_name", "").strip()
        client_name = request.form.get("client_name", "").strip()
        work_order = request.form.get("work_order", "").strip()
        start_date = request.form.get("start_date", "")
        status = request.form.get("status", "Planning")
        try:
            project_value = float(request.form.get("project_value") or 0)
            conn.execute("UPDATE projects SET project_name=?, client_name=?, work_order=?, project_value=?, start_date=?, status=? WHERE id=?", (project_name, client_name, work_order, project_value, start_date, status, id))
            conn.commit()
            flash("Project updated successfully!", "success")
            conn.close()
            return redirect(url_for("projects"))
        except ValueError:
            flash("Invalid Project Value.", "error")
    project = conn.execute("SELECT * FROM projects WHERE id = ?", (id,)).fetchone()
    debtors = conn.execute("SELECT party_name FROM parties WHERE party_type = 'Debtor' ORDER BY party_name").fetchall()
    conn.close()
    return render_template("edit_project.html", project=project, debtors=debtors)


# ----------------------------------
# PURCHASES
# ----------------------------------

@app.route("/purchases", methods=["GET", "POST"])
def purchases():
    if not session.get("username"):
        return redirect(url_for("login"))

    conn = get_db()
    if request.method == "POST":
        po_number = request.form.get("po_number", "").strip()
        project_name = request.form.get("project_name", "").strip()
        supplier_name = request.form.get("supplier_name", "").strip()
        invoice_number = request.form.get("invoice_number", "").strip()
        invoice_date = request.form.get("invoice_date", "")
        material_name = request.form.get("material_name", "").strip()
        material_description = request.form.get("material_description", "").strip()
        
        try:
            quantity = float(request.form.get("quantity") or 0)
            rate = float(request.form.get("rate") or 0)
            gst_rate = float(request.form.get("gst_rate") or 0)
            
            subtotal = round(quantity * rate, 2)
            gst_amount = round(subtotal * (gst_rate / 100), 2)
            total_amount = round(subtotal + gst_amount, 2)

            if not po_number:
                flash("Please select a PO Number.", "error")
            elif not project_name or not supplier_name or not invoice_number:
                flash("Project, Supplier, and Invoice Number are required.", "error")
            else:
                conn.execute("INSERT INTO purchases (po_number, project_name, supplier_name, invoice_number, invoice_date, material_description, quantity, rate, gst_rate, subtotal, gst_amount, total_amount) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (po_number, project_name, supplier_name, invoice_number, invoice_date, material_description, quantity, rate, gst_rate, subtotal, gst_amount, total_amount))
                
                if material_name:
                    conn.execute("INSERT INTO stock_ledger (material_name, transaction_date, transaction_type, invoice_no, project_name, quantity, rate) VALUES (?, ?, ?, ?, ?, ?, ?)", (material_name, invoice_date, 'Receipt', invoice_number, project_name, quantity, rate))

                conn.commit()
                flash("Purchase saved and Stock updated successfully!", "success")
                conn.close()
                return redirect(url_for("purchases"))
        except ValueError:
            flash("Invalid numeric values entered.", "error")

    purchase_list = conn.execute("SELECT * FROM purchases ORDER BY id DESC").fetchall()
    materials = conn.execute("SELECT material_name, unit FROM stock ORDER BY material_name").fetchall()
    
    # இங்க தான் மாற்றம்: PO-வோட ஐட்டம்ஸையும் சேர்த்து எடுக்கிறோம் (JOIN)
    po_items_list = conn.execute("""
        SELECT po.id, po.project_name, po.vendor_name, po_items.material_name, po_items.quantity, po_items.rate
        FROM po
        JOIN po_items ON po.id = po_items.po_id
        ORDER BY po.id DESC
    """).fetchall()
    
    conn.close()
    return render_template("purchases.html", purchases=purchase_list, materials=materials, po_items_list=po_items_list)

@app.route("/purchases/delete/<int:id>")
def delete_purchase(id):
    if not session.get("username"):
        return redirect(url_for("login"))
    conn = get_db()
    conn.execute("DELETE FROM purchases WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash("Purchase record deleted successfully!", "success")
    return redirect(url_for("purchases"))

@app.route("/purchases/edit/<int:id>", methods=["GET", "POST"])
def edit_purchase(id):
    if not session.get("username"):
        return redirect(url_for("login"))
    conn = get_db()
    if request.method == "POST":
        project_name = request.form.get("project_name", "").strip()
        supplier_name = request.form.get("supplier_name", "").strip()
        invoice_number = request.form.get("invoice_number", "").strip()
        invoice_date = request.form.get("invoice_date", "")
        material_description = request.form.get("material_description", "").strip()
        try:
            quantity = float(request.form.get("quantity") or 0)
            rate = float(request.form.get("rate") or 0)
            gst_rate = float(request.form.get("gst_rate") or 0)
            subtotal = round(quantity * rate, 2)
            gst_amount = round(subtotal * (gst_rate / 100), 2)
            total_amount = round(subtotal + gst_amount, 2)

            conn.execute("UPDATE purchases SET project_name=?, supplier_name=?, invoice_number=?, invoice_date=?, material_description=?, quantity=?, rate=?, gst_rate=?, subtotal=?, gst_amount=?, total_amount=? WHERE id=?", (project_name, supplier_name, invoice_number, invoice_date, material_description, quantity, rate, gst_rate, subtotal, gst_amount, total_amount, id))
            conn.commit()
            flash("Purchase updated successfully!", "success")
            conn.close()
            return redirect(url_for("purchases"))
        except ValueError:
            flash("Invalid numeric values.", "error")
    purchase = conn.execute("SELECT * FROM purchases WHERE id = ?", (id,)).fetchone()
    conn.close()
    return render_template("edit_purchase.html", purchase=purchase)


# ----------------------------------
# STOCK
# ----------------------------------

@app.route("/stock", methods=["GET", "POST"])
def stock():
    if not session.get("username"):
        return redirect(url_for("login"))

    conn = get_db()
    if request.method == "POST":
        form_type = request.form.get("form_type")
        if form_type == "material":
            material_code = request.form.get("material_code", "").strip()
            material_name = request.form.get("material_name", "").strip()
            unit = request.form.get("unit", "Nos")
            try:
                opening_stock = float(request.form.get("opening_stock") or 0)
                reorder_level = float(request.form.get("reorder_level") or 0)
                if material_name:
                    conn.execute("INSERT INTO stock (material_code, material_name, unit, opening_stock, reorder_level) VALUES (?, ?, ?, ?, ?)", (material_code, material_name, unit, opening_stock, reorder_level))
                    conn.commit()
                    flash("Material added successfully!", "success")
            except ValueError:
                flash("Invalid numbers entered.", "error")
        elif form_type == "ledger":
            material_name = request.form.get("material_name")
            transaction_date = request.form.get("transaction_date")
            transaction_type = request.form.get("transaction_type")
            invoice_no = request.form.get("invoice_no", "")
            project_name = request.form.get("project_name", "")
            try:
                quantity = float(request.form.get("quantity") or 0)
                rate = float(request.form.get("rate") or 0)
                conn.execute("INSERT INTO stock_ledger (material_name, transaction_date, transaction_type, invoice_no, project_name, quantity, rate) VALUES (?, ?, ?, ?, ?, ?, ?)", (material_name, transaction_date, transaction_type, invoice_no, project_name, quantity, rate))
                conn.commit()
                flash("Stock Entry recorded!", "success")
            except ValueError:
                flash("Invalid quantity or rate.", "error")
        conn.close()
        return redirect(url_for("stock"))

    materials = conn.execute("SELECT * FROM stock").fetchall()
    summary_list = []
    for m in materials:
        receipts = conn.execute("SELECT SUM(quantity) FROM stock_ledger WHERE material_name = ? AND transaction_type = 'Receipt'", (m['material_name'],)).fetchone()[0] or 0
        issues = conn.execute("SELECT SUM(quantity) FROM stock_ledger WHERE material_name = ? AND transaction_type = 'Issue'", (m['material_name'],)).fetchone()[0] or 0
        available = m['opening_stock'] + receipts - issues
        last_rate = conn.execute("SELECT rate FROM stock_ledger WHERE material_name = ? AND transaction_type = 'Receipt' ORDER BY id DESC LIMIT 1", (m['material_name'],)).fetchone()
        current_rate = last_rate[0] if last_rate else 0
        total_value = available * current_rate
        summary_list.append({"material_code": m['material_code'], "material_name": m['material_name'], "unit": m['unit'], "opening_stock": m['opening_stock'], "total_receipts": receipts, "total_issues": issues, "available_stock": available, "current_rate": current_rate, "total_value": total_value, "reorder_level": m['reorder_level']})

    raw_ledger = conn.execute("SELECT * FROM stock_ledger ORDER BY transaction_date ASC, id ASC").fetchall()
    ledger_list = []
    running_balances = {}
    for row in raw_ledger:
        m_name = row['material_name']
        if m_name not in running_balances:
            m_data = conn.execute("SELECT opening_stock FROM stock WHERE material_name = ?", (m_name,)).fetchone()
            running_balances[m_name] = m_data['opening_stock'] if m_data else 0
        if row['transaction_type'] == 'Receipt':
            running_balances[m_name] += row['quantity']
        else:
            running_balances[m_name] -= row['quantity']
        ledger_list.append({"date": row['transaction_date'], "material": m_name, "type": row['transaction_type'], "invoice": row['invoice_no'], "project": row['project_name'], "in_qty": row['quantity'] if row['transaction_type'] == 'Receipt' else 0, "out_qty": row['quantity'] if row['transaction_type'] == 'Issue' else 0, "rate": row['rate'], "balance": running_balances[m_name]})

    low_stock_list = [item for item in summary_list if item['available_stock'] <= item['reorder_level']]
    project_material_report = conn.execute("SELECT project_name, material_name, SUM(quantity) as total_issued FROM stock_ledger WHERE transaction_type = 'Issue' AND project_name != '' AND project_name IS NOT NULL GROUP BY project_name, material_name ORDER BY project_name").fetchall()
    project_list = conn.execute("SELECT project_name FROM projects").fetchall()
    conn.close()

    return render_template("stock.html", summary_list=summary_list, ledger_list=ledger_list, low_stock_list=low_stock_list, project_material_report=project_material_report, project_list=project_list)

# ----------------------------------
# MATERIAL ISSUE (Store to Site)
# ----------------------------------

@app.route("/material_issue", methods=["GET", "POST"])
def material_issue():
    if not session.get("username"):
        return redirect(url_for("login"))
    conn = get_db()

    if request.method == "POST":
        project_name = request.form.get("project_name")
        issue_date = request.form.get("issue_date")
        issued_to = request.form.get("issued_to", "")
        
        try:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO material_issues (project_name, issue_date, issued_to) VALUES (?, ?, ?)", (project_name, issue_date, issued_to))
            issue_id = cursor.lastrowid
            
            material_names = request.form.getlist("material_name[]")
            quantities = request.form.getlist("quantity[]")
            rates = request.form.getlist("rate[]")
            
            total_expense = 0
            
            for i in range(len(material_names)):
                if material_names[i].strip():
                    qty = float(quantities[i]) if quantities[i] else 0
                    rt = float(rates[i]) if rates[i] else 0
                    amt = round(qty * rt, 2)
                    total_expense += amt
                    
                    cursor.execute("INSERT INTO material_issue_items (issue_id, material_name, quantity, rate, amount) VALUES (?, ?, ?, ?, ?)", (issue_id, material_names[i], qty, rt, amt))
                    
                    cursor.execute("""
                        INSERT INTO stock_ledger (material_name, transaction_date, transaction_type, invoice_no, project_name, quantity, rate) 
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (material_names[i], issue_date, 'Issue', f"MIN-{issue_id}", project_name, qty, rt))

            if total_expense > 0:
                cursor.execute("""
                    INSERT INTO accounts (transaction_date, description, amount, transaction_type, project_name, paid_name, category) 
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (issue_date, f"Material Issued (MIN-{issue_id})", total_expense, 'Expense', project_name, 'Store', 'M'))

            conn.commit()
            flash("Material Issued successfully! Stock & Accounts updated.", "success")
        except Exception as e:
            flash(f"Error: {str(e)}", "error")
            
        conn.close()
        return redirect(url_for("material_issue"))

    # GET Data (Safe execution)
    try:
        issue_list = conn.execute("SELECT * FROM material_issues ORDER BY id DESC").fetchall()
    except Exception:
        issue_list = []
        flash("⚠️ Database table missing. Please run 'python update_db.py' in terminal.", "error")
        
    project_list = conn.execute("SELECT project_name FROM projects").fetchall()
    materials = conn.execute("SELECT material_name, unit FROM stock").fetchall()
    
    conn.close()
    return render_template("material_issue.html", issue_list=issue_list, project_list=project_list, materials=materials)


@app.route("/material_issue/print/<int:id>")
def print_material_issue(id):
    if not session.get("username"):
        return redirect(url_for("login"))
    conn = get_db()
    issue = conn.execute("SELECT * FROM material_issues WHERE id = ?", (id,)).fetchone()
    items = conn.execute("SELECT * FROM material_issue_items WHERE issue_id = ?", (id,)).fetchall()
    project = conn.execute("SELECT * FROM projects WHERE project_name = ?", (issue['project_name'],)).fetchone() if issue else None
    conn.close()
    
    if not issue:
        flash("Issue record not found!", "error")
        return redirect(url_for("material_issue"))
        
    return render_template("print_material_issue.html", issue=issue, items=items, project=project)

# ----------------------------------
# LABOUR & ATTENDANCE
# ----------------------------------

@app.route("/labour", methods=["GET", "POST"])
def labour():
    if not session.get("username"):
        return redirect(url_for("login"))

    conn = get_db()
    if request.method == "POST":
        labour_name = request.form.get("labour_name", "").strip()
        designation = request.form.get("designation", "").strip()
        contact_number = request.form.get("contact_number", "").strip()
        join_date = request.form.get("join_date", "")
        project_name = request.form.get("project_name", "").strip()
        try:
            daily_wage = float(request.form.get("daily_wage") or 0)
            if not labour_name:
                flash("Labour Name is required.", "error")
            else:
                conn.execute("INSERT INTO labour (labour_name, designation, daily_wage, contact_number, join_date, project_name) VALUES (?, ?, ?, ?, ?, ?)", (labour_name, designation, daily_wage, contact_number, join_date, project_name))
                conn.commit()
                flash("Labour added successfully!", "success")
                conn.close()
                return redirect(url_for("labour"))
        except ValueError:
            flash("Please enter a valid Wage amount.", "error")

    labour_list = conn.execute("SELECT * FROM labour ORDER BY id DESC").fetchall()
    project_list = conn.execute("SELECT project_name FROM projects ORDER BY project_name").fetchall()
    conn.close()
    return render_template("labour.html", labour_list=labour_list, project_list=project_list)

@app.route("/attendance", methods=["GET", "POST"])
def attendance():
    if not session.get("username"):
        return redirect(url_for("login"))
    
    conn = get_db()
    selected_date = request.args.get("date") or datetime.now().strftime("%Y-%m-%d")
    
    if request.method == "POST":
        date = request.form.get("attendance_date")
        conn.execute("DELETE FROM labour_attendance WHERE attendance_date = ?", (date,))
        for key, value in request.form.items():
            if key.startswith("status_"):
                labour_id = key.split("_")[1]
                project_name = request.form.get(f"project_{labour_id}", "")
                conn.execute("INSERT INTO labour_attendance (labour_id, attendance_date, status, project_name) VALUES (?, ?, ?, ?)", (labour_id, date, value, project_name))
        conn.commit()
        flash("Attendance saved successfully!", "success")
        conn.close()
        return redirect(url_for("attendance", date=date))

    labours = conn.execute("SELECT * FROM labour ORDER BY labour_name").fetchall()
    existing_attendance = conn.execute("SELECT * FROM labour_attendance WHERE attendance_date = ?", (selected_date,)).fetchall()
    att_dict = {str(a['labour_id']): a for a in existing_attendance}
    conn.close()
    return render_template("attendance.html", labours=labours, selected_date=selected_date, att_dict=att_dict)

@app.route("/attendance_report")
def attendance_report():
    if not session.get("username"):
        return redirect(url_for("login"))
    
    conn = get_db()
    selected_month = request.args.get("month") or datetime.now().strftime("%Y-%m")
    labours = conn.execute("SELECT * FROM labour ORDER BY labour_name").fetchall()
    report_data = []
    for l in labours:
        present_days = conn.execute("SELECT COUNT(*) FROM labour_attendance WHERE labour_id = ? AND status = 'Present' AND strftime('%Y-%m', attendance_date) = ?", (l['id'], selected_month)).fetchone()[0]
        total_salary = present_days * l['daily_wage']
        report_data.append({"id": l['id'], "name": l['labour_name'], "designation": l['designation'], "wage": l['daily_wage'], "present_days": present_days, "total_salary": total_salary, "project": l['project_name']})
    conn.close()
    return render_template("attendance_report.html", report_data=report_data, selected_month=selected_month)


# ----------------------------------
# ACCOUNTS (Sales / Purchase Entry)
# ----------------------------------

@app.route("/accounts_entry", methods=["GET", "POST"])
def accounts_entry():
    if not session.get("username"):
        return redirect(url_for("login"))

    conn = get_db()
    selected_project = request.args.get("project", "")

    if request.method == "POST":
        form_type = request.form.get("form_type")
        
        if form_type == "bill":
            bill_no = request.form.get("bill_no", "").strip()
            bill_date = request.form.get("bill_date", "")
            
            try:
                cursor = conn.cursor()
                descriptions = request.form.getlist("description[]")
                hsn_codes = request.form.getlist("hsn_sac[]")
                quantities = request.form.getlist("quantity[]")
                rates = request.form.getlist("rate[]")
                gst_rates = request.form.getlist("gst_rate[]")
                
                grand_total = 0
                items_to_insert = []
                
                for i in range(len(descriptions)):
                    if descriptions[i].strip():
                        qty = float(quantities[i]) if quantities[i] else 0
                        rate = float(rates[i]) if rates[i] else 0
                        gst = float(gst_rates[i]) if gst_rates[i] else 0
                        
                        basic_amt = round(qty * rate, 2)
                        gst_amt = round(basic_amt * (gst / 100), 2)
                        total_amt = round(basic_amt + gst_amt, 2)
                        
                        grand_total += total_amt
                        
                        items_to_insert.append({
                            "description": descriptions[i],
                            "hsn_sac": hsn_codes[i],
                            "quantity": qty,
                            "rate": rate,
                            "gst_rate": gst,
                            "basic_amount": basic_amt,
                            "gst_amount": gst_amt,
                            "total_amount": total_amt
                        })

                if bill_no and selected_project:
                    cursor.execute("INSERT INTO bills (project_name, bill_no, bill_date, total_value) VALUES (?, ?, ?, ?)", (selected_project, bill_no, bill_date, grand_total))
                    bill_id = cursor.lastrowid
                    
                    for item in items_to_insert:
                        cursor.execute("""
                            INSERT INTO bill_items (bill_id, description, hsn_sac, quantity, rate, gst_rate, basic_amount, gst_amount, total_amount)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (bill_id, item["description"], item["hsn_sac"], item["quantity"], item["rate"], item["gst_rate"], item["basic_amount"], item["gst_amount"], item["total_amount"]))
                        
                    conn.commit()
                    flash("Bill added successfully!", "success")
            except Exception as e:
                flash(f"Error: {str(e)}", "error")
                
            conn.close()
            return redirect(url_for("accounts_entry", project=selected_project))
            
        else:
            transaction_date = request.form.get("transaction_date", "")
            description = request.form.get("description", "").strip()
            transaction_type = request.form.get("transaction_type", "Income")
            paid_name = request.form.get("paid_name", "").strip()
            category = request.form.get("category", "")
            try:
                amount = float(request.form.get("amount") or 0)
                if not description:
                    flash("Particulars is required.", "error")
                else:
                    conn.execute("INSERT INTO accounts (transaction_date, description, amount, transaction_type, project_name, paid_name, category) VALUES (?, ?, ?, ?, ?, ?, ?)", (transaction_date, description, amount, transaction_type, selected_project, paid_name, category))
                    conn.commit()
                    flash("Entry recorded successfully!", "success")
                    conn.close()
                    return redirect(url_for("accounts_entry", project=selected_project))
            except ValueError:
                flash("Please enter a valid amount.", "error")

    project_list = conn.execute("SELECT * FROM projects ORDER BY project_name").fetchall()
    project_details = None
    bills_list = []
    accounts_list = []
    total_income = 0
    total_expense = 0
    cumulative_bills = 0

    if selected_project:
        project_details = conn.execute("SELECT * FROM projects WHERE project_name = ?", (selected_project,)).fetchone()
        if project_details:
            bills_list = conn.execute("SELECT * FROM bills WHERE project_name = ? ORDER BY id ASC", (selected_project,)).fetchall()
            cumulative_bills = sum((b['total_value'] or 0) for b in bills_list)
            accounts_list = conn.execute("SELECT * FROM accounts WHERE project_name = ? ORDER BY transaction_date ASC, id ASC", (selected_project,)).fetchall()
            total_income = sum((row['amount'] or 0) for row in accounts_list if row['transaction_type'] == 'Income')
            total_expense = sum((row['amount'] or 0) for row in accounts_list if row['transaction_type'] == 'Expense')

    conn.close()
    return render_template("entry.html", 
                           project_list=project_list, selected_project=selected_project,
                           project_details=project_details, bills=bills_list, 
                           accounts=accounts_list, total_income=total_income, 
                           total_expense=total_expense, cumulative_bills=cumulative_bills)


@app.route("/accounts/delete/<int:id>")
def delete_account_entry(id):
    if not session.get("username"):
        return redirect(url_for("login"))
    project_name = request.args.get("project", "")
    conn = get_db()
    conn.execute("DELETE FROM accounts WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash("Ledger entry deleted successfully!", "success")
    return redirect(url_for("accounts_entry", project=project_name)) 

@app.route("/bills/delete/<int:id>")
def delete_bill(id):
    if not session.get("username"):
        return redirect(url_for("login"))
    project_name = request.args.get("project", "")
    conn = get_db()
    conn.execute("DELETE FROM bill_items WHERE bill_id = ?", (id,))
    conn.execute("DELETE FROM bills WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash("Bill entry deleted successfully!", "success")
    return redirect(url_for("accounts_entry", project=project_name)) 

@app.route("/bill/print/<int:id>")
def print_bill(id):
    if not session.get("username"):
        return redirect(url_for("login"))
    
    conn = get_db()
    bill = conn.execute("SELECT * FROM bills WHERE id = ?", (id,)).fetchone()
    if not bill:
        flash("Bill not found!", "error")
        return redirect(url_for("accounts"))
        
    items = conn.execute("SELECT * FROM bill_items WHERE bill_id = ?", (id,)).fetchall()
    project = conn.execute("SELECT * FROM projects WHERE project_name = ?", (bill['project_name'],)).fetchone()
    client = conn.execute("SELECT * FROM parties WHERE party_name = ? AND party_type = 'Debtor'", (project['client_name'],)).fetchone() if project else None
    conn.close()
    
    amount_in_words = num_to_words(bill['total_value'] or 0)
    
    return render_template("print_bill.html", bill=bill, items=items, project=project, client=client, amount_in_words=amount_in_words)


# ----------------------------------
# PROJECT P&L (Summary View)
# ----------------------------------

@app.route("/accounts", methods=["GET"])
def accounts():
    if not session.get("username"):
        return redirect(url_for("login"))

    conn = get_db()
    all_projects = conn.execute("SELECT * FROM projects").fetchall()
    project_list = conn.execute("SELECT * FROM projects ORDER BY project_name").fetchall()
    
    pnl_list = []
    for p in all_projects:
        p_name = p['project_name']
        p_income = conn.execute("SELECT SUM(amount) FROM accounts WHERE project_name = ? AND transaction_type = 'Income'", (p_name,)).fetchone()[0] or 0
        p_expense = conn.execute("SELECT SUM(amount) FROM accounts WHERE project_name = ? AND transaction_type = 'Expense'", (p_name,)).fetchone()[0] or 0
        p_profit = p_income - p_expense
        pnl_list.append({
            "id": p['id'], "project_name": p_name, "client": p['client_name'], "value": p['project_value'], 
            "income": p_income, "expense": p_expense, "profit": p_profit
        })

    conn.close()
    return render_template("accounts.html", pnl_list=pnl_list, project_list=project_list)


# ----------------------------------
# PARTY MASTER
# ----------------------------------

@app.route("/parties", methods=["GET", "POST"])
def parties():
    if not session.get("username"):
        return redirect(url_for("login"))
    conn = get_db()
    if request.method == "POST":
        party_name = request.form.get("party_name", "").strip()
        party_type = request.form.get("party_type", "Debtor")
        contact_number = request.form.get("contact_number", "").strip()
        email = request.form.get("email", "").strip()
        gstin = request.form.get("gstin", "").strip()
        address = request.form.get("address", "").strip()
        try:
            opening_balance = float(request.form.get("opening_balance") or 0)
            if not party_name:
                flash("Party Name is required.", "error")
            else:
                conn.execute("INSERT INTO parties (party_name, party_type, contact_number, email, gstin, address, opening_balance) VALUES (?, ?, ?, ?, ?, ?, ?)", (party_name, party_type, contact_number, email, gstin, address, opening_balance))
                conn.commit()
                flash("Party created successfully!", "success")
                conn.close()
                return redirect(url_for("parties"))
        except ValueError:
            flash("Invalid Opening Balance amount.", "error")
    party_list = conn.execute("SELECT * FROM parties ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("parties.html", parties=party_list)

@app.route("/parties/delete/<int:id>")
def delete_party(id):
    if not session.get("username"):
        return redirect(url_for("login"))
    conn = get_db()
    conn.execute("DELETE FROM parties WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash("Party deleted successfully!", "success")
    return redirect(url_for("parties"))

@app.route("/parties/edit/<int:id>", methods=["GET", "POST"])
def edit_party(id):
    if not session.get("username"):
        return redirect(url_for("login"))
    conn = get_db()
    if request.method == "POST":
        party_name = request.form.get("party_name", "").strip()
        party_type = request.form.get("party_type", "Debtor")
        contact_number = request.form.get("contact_number", "").strip()
        email = request.form.get("email", "").strip()
        gstin = request.form.get("gstin", "").strip()
        address = request.form.get("address", "").strip()
        try:
            opening_balance = float(request.form.get("opening_balance") or 0)
            conn.execute("UPDATE parties SET party_name=?, party_type=?, contact_number=?, email=?, gstin=?, address=?, opening_balance=? WHERE id=?", (party_name, party_type, contact_number, email, gstin, address, opening_balance, id))
            conn.commit()
            flash("Party updated successfully!", "success")
            conn.close()
            return redirect(url_for("parties"))
        except ValueError:
            flash("Invalid amount.", "error")
    party = conn.execute("SELECT * FROM parties WHERE id = ?", (id,)).fetchone()
    conn.close()
    return render_template("edit_party.html", party=party)


# ----------------------------------
# CLIENT & VENDOR LEDGERS
# ----------------------------------

@app.route("/client_ledger")
def client_ledger():
    if not session.get("username"):
        return redirect(url_for("login"))
    conn = get_db()
    
    clients = conn.execute("SELECT DISTINCT paid_name as name FROM accounts WHERE transaction_type = 'Income' AND paid_name != '' AND paid_name IS NOT NULL UNION SELECT DISTINCT party_name as name FROM parties WHERE party_type = 'Debtor' UNION SELECT DISTINCT client_name as name FROM projects").fetchall()
    
    selected_client = request.args.get("client", "")
    transactions = []
    opening_balance = 0
    
    if selected_client:
        party = conn.execute("SELECT opening_balance, address FROM parties WHERE party_name = ? AND party_type = 'Debtor'", (selected_client,)).fetchone()
        if party:
            opening_balance = party['opening_balance']
            
        bills = conn.execute("SELECT bill_date as date, 'Sales Bill (Inv: ' || bill_no || ')' as particulars, total_value as debit, 0 as credit FROM bills WHERE project_name IN (SELECT project_name FROM projects WHERE client_name = ?) ORDER BY bill_date", (selected_client,)).fetchall()
        payments = conn.execute("SELECT transaction_date as date, 'By ' || description as particulars, 0 as debit, amount as credit FROM accounts WHERE transaction_type = 'Income' AND paid_name = ? ORDER BY transaction_date", (selected_client,)).fetchall()
        
        transactions = [dict(b) for b in bills] + [dict(p) for p in payments]
        transactions.sort(key=lambda x: x['date'] if x['date'] else '9999-12-31')
        
    conn.close()
    return render_template("client_ledger.html", clients=clients, transactions=transactions, selected_client=selected_client, opening_balance=opening_balance)


@app.route("/vendor_ledger")
def vendor_ledger():
    if not session.get("username"):
        return redirect(url_for("login"))
    conn = get_db()
    
    vendors = conn.execute("SELECT DISTINCT supplier_name as name FROM purchases WHERE supplier_name != '' AND supplier_name IS NOT NULL UNION SELECT DISTINCT party_name as name FROM parties WHERE party_type = 'Creditor'").fetchall()
    
    selected_vendor = request.args.get("vendor", "")
    transactions = []
    opening_balance = 0
    
    if selected_vendor:
        party = conn.execute("SELECT opening_balance, address FROM parties WHERE party_name = ? AND party_type = 'Creditor'", (selected_vendor,)).fetchone()
        if party:
            opening_balance = party['opening_balance']
            
        purchases = conn.execute("SELECT invoice_date as date, 'Purchase material (Inv: ' || invoice_number || ')' as particulars, 0 as debit, total_amount as credit FROM purchases WHERE supplier_name = ? ORDER BY invoice_date", (selected_vendor,)).fetchall()
        payments = conn.execute("SELECT transaction_date as date, 'To ' || description as particulars, amount as debit, 0 as credit FROM accounts WHERE transaction_type = 'Expense' AND paid_name = ? ORDER BY transaction_date", (selected_vendor,)).fetchall()
        
        transactions = [dict(p) for p in purchases] + [dict(p) for p in payments]
        transactions.sort(key=lambda x: x['date'] if x['date'] else '9999-12-31')

    conn.close()
    return render_template("vendor_ledger.html", vendors=vendors, transactions=transactions, selected_vendor=selected_vendor, opening_balance=opening_balance)

# ----------------------------------
# BOQ (Previously POQ)
# ----------------------------------

@app.route("/poq", methods=["GET", "POST"])
def poq():
    if not session.get("username"):
        return redirect(url_for("login"))

    conn = get_db()
    selected_project = request.args.get("project", "")

    if request.method == "POST":
        try:
            cursor = conn.cursor()
            descriptions = request.form.getlist("item_description[]")
            units = request.form.getlist("unit[]")
            quantities = request.form.getlist("quantity[]")
            rates = request.form.getlist("rate[]")
            
            for i in range(len(descriptions)):
                if descriptions[i].strip():
                    qty = float(quantities[i]) if quantities[i] else 0
                    rt = float(rates[i]) if rates[i] else 0
                    amt = round(qty * rt, 2)
                    
                    cursor.execute("""
                        INSERT INTO poq (project_name, material_name, unit, quantity, rate, amount) 
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (selected_project, descriptions[i], units[i], qty, rt, amt))
            
            conn.commit()
            flash("BOQ / Estimate Items added successfully!", "success")
        except Exception as e:
            flash(f"Error: {str(e)}", "error")
            
        conn.close()
        return redirect(url_for("poq", project=selected_project))

    project_list = conn.execute("SELECT * FROM projects ORDER BY project_name").fetchall()
    boq_list = []
    total_boq_value = 0
    
    if selected_project:
        # இங்க material_name தான் item_description ஆ இருக்கு
        boq_list = conn.execute("SELECT * FROM poq WHERE project_name = ? ORDER BY id ASC", (selected_project,)).fetchall()
        total_boq_value = sum((item['amount'] or 0) for item in boq_list)

    conn.close()
    return render_template("poq.html", project_list=project_list, selected_project=selected_project, boq_list=boq_list, total_boq_value=total_boq_value)
# ----------------------------------
# WORK PROGRESS (Measurement Book)
# ----------------------------------

@app.route("/work_progress", methods=["GET", "POST"])
def work_progress():
    if not session.get("username"):
        return redirect(url_for("login"))

    conn = get_db()
    selected_project = request.args.get("project", "")

    if request.method == "POST":
        boq_item_id = request.form.get("boq_item_id")
        work_date = request.form.get("work_date")
        qty_done = float(request.form.get("qty_done") or 0)
        remarks = request.form.get("remarks", "")
        
        if boq_item_id and qty_done > 0:
            conn.execute("""
                INSERT INTO work_progress (project_name, boq_item_id, work_date, qty_done, remarks) 
                VALUES (?, ?, ?, ?, ?)
            """, (selected_project, boq_item_id, work_date, qty_done, remarks))
            conn.commit()
            flash("Work progress updated successfully!", "success")
        
        conn.close()
        return redirect(url_for("work_progress", project=selected_project))

    project_list = conn.execute("SELECT * FROM projects ORDER BY project_name").fetchall()
    
    # BOQ ஐட்டம்ஸ் மற்றும் ஒவ்வொரு ஐட்டம்க்கும் இதுவரை முடிந்த வேலையை கணக்கிடுறோம்
    boq_progress_list = []
    
    if selected_project:
        # BOQ லிஸ்ட் எடுக்கிறோம்
        boq_items = conn.execute("SELECT * FROM poq WHERE project_name = ? ORDER BY id ASC", (selected_project,)).fetchall()
        
        for item in boq_items:
            # அந்த குறிப்பிட்ட ஐட்டம்க்கு இதுவரை எவ்வளவு வேலை முடிஞ்சிருக்குன்னு கூட்டுறோம்
            done_qty = conn.execute("SELECT SUM(qty_done) FROM work_progress WHERE boq_item_id = ?", (item['id'],)).fetchone()[0] or 0
            
            total_qty = item['quantity'] or 0
            balance_qty = total_qty - done_qty
            progress_percent = (done_qty / total_qty * 100) if total_qty > 0 else 0
            
            boq_progress_list.append({
                "id": item['id'],
                "description": item['material_name'],
                "unit": item['unit'],
                "total_qty": total_qty,
                "done_qty": done_qty,
                "balance_qty": balance_qty,
                "progress": round(progress_percent, 1),
                "rate": item['rate'] or 0
            })

    conn.close()
    return render_template("work_progress.html", project_list=project_list, selected_project=selected_project, boq_progress_list=boq_progress_list)

@app.route("/generate_ra_bill/<project_name>")
def generate_ra_bill(project_name):
    if not session.get("username"):
        return redirect(url_for("login"))
    
    conn = get_db()
    
    # 1. பில் அடிக்காத வேலைகளை மட்டும் எடுக்கிறோம்
    unbilled_works = conn.execute("""
        SELECT wp.*, bq.material_name, bq.rate, bq.unit 
        FROM work_progress wp
        JOIN poq bq ON wp.boq_item_id = bq.id
        WHERE wp.project_name = ? AND wp.is_billed = 0
    """, (project_name,)).fetchall()
    
    if not unbilled_works:
        flash("No unbilled work progress found for this project.", "error")
        conn.close()
        return redirect(url_for("work_progress", project=project_name))
        
    try:
        cursor = conn.cursor()
        
        # 2. மொத்த அமவுண்ட் மற்றும் பில் நம்பர் ஜெனரேட் பண்றோம்
        import datetime
        today = datetime.date.today().strftime("%Y-%m-%d")
        bill_no = f"RA-{project_name[:3].upper()}-{datetime.datetime.now().strftime('%m%d%H%M')}"
        
        total_bill_value = 0
        items_to_insert = []
        
        for work in unbilled_works:
            rate = work['rate'] or 0
            qty = work['qty_done'] or 0
            amt = qty * rate
            total_bill_value += amt
            
            items_to_insert.append({
                "desc": work['material_name'],
                "hsn": "",
                "qty": qty,
                "rate": rate,
                "basic": amt,
                "gst_amt": 0, # வேணும்னா இங்க GST கணக்கிடலாம்
                "total": amt
            })
            
        # 3. bills டேபிள்ல ஹெட்டரை உருவாக்குறோம்
        cursor.execute("INSERT INTO bills (project_name, bill_no, bill_date, total_value) VALUES (?, ?, ?, ?)", (project_name, bill_no, today, total_bill_value))
        bill_id = cursor.lastrowid
        
        # 4. bill_items ல ஐட்டம்ஸை சேர்க்கிறோம்
        for item in items_to_insert:
            cursor.execute("""
                INSERT INTO bill_items (bill_id, description, hsn_sac, quantity, rate, gst_rate, basic_amount, gst_amount, total_amount)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (bill_id, item['desc'], item['hsn'], item['qty'], item['rate'], 0, item['basic'], item['gst_amt'], item['total']))
            
        # 5. அந்த வேலைகளை 'Billed' ஆ மார்க் பண்றோம் (திரும்ப வரக்கூடாது)
        for work in unbilled_works:
            cursor.execute("UPDATE work_progress SET is_billed = 1 WHERE id = ?", (work['id'],))
            
        conn.commit()
        flash(f"RA Bill ({bill_no}) generated successfully! Total: ₹{total_bill_value:.2f}", "success")
        
    except Exception as e:
        flash(f"Error: {str(e)}", "error")
        
    conn.close()
    return redirect(url_for("accounts_entry", project=project_name))
    
# ----------------------------------
# PO (PURCHASE ORDER) - ADD & EDIT
# ----------------------------------

@app.route("/po", methods=["GET", "POST"])
def po():
    if not session.get("username"):
        return redirect(url_for("login"))
    conn = get_db()

    if request.method == "POST":
        project_name = request.form.get("project_name")
        vendor_name = request.form.get("vendor_name")
        po_date = request.form.get("po_date")
        delivery_address = request.form.get("delivery_address")
        quotation_no = request.form.get("quotation_no")
        try:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO po (project_name, vendor_name, po_date, delivery_address, quotation_no) VALUES (?, ?, ?, ?, ?)", (project_name, vendor_name, po_date, delivery_address, quotation_no))
            po_id = cursor.lastrowid
            material_names = request.form.getlist("material_name[]")
            hsn_codes = request.form.getlist("hsn_code[]")
            quantities = request.form.getlist("quantity[]")
            units = request.form.getlist("unit[]") # NEW
            rates = request.form.getlist("rate[]")
            
            for i in range(len(material_names)):
                if material_names[i].strip():
                    qty = float(quantities[i]) if quantities[i] else 0
                    rt = float(rates[i]) if rates[i] else 0
                    cursor.execute("INSERT INTO po_items (po_id, material_name, hsn_code, quantity, unit, rate) VALUES (?, ?, ?, ?, ?, ?)", (po_id, material_names[i], hsn_codes[i], qty, units[i], rt))
            conn.commit()
            flash("Purchase Order created successfully!", "success")
        except Exception as e:
            flash(f"Error: {str(e)}", "error")
        conn.close()
        return redirect(url_for("po"))

    po_list = conn.execute("SELECT * FROM po ORDER BY id DESC").fetchall()
    po_with_total = []
    for p in po_list:
        items = conn.execute("SELECT quantity, rate FROM po_items WHERE po_id = ?", (p['id'],)).fetchall()
        total = sum((i['quantity'] or 0) * (i['rate'] or 0) for i in items)
        po_with_total.append({**dict(p), 'total': total})
        
    project_list = conn.execute("SELECT project_name FROM projects").fetchall()
    vendors = conn.execute("SELECT party_name FROM parties WHERE party_type = 'Creditor'").fetchall()
    # Material-ல யூனிட்டையும் சேர்த்து எடுக்கிறோம் (JS-ல ஆட்டோ ஃபில் ஆக)
    materials = conn.execute("SELECT material_name, unit FROM stock").fetchall()
    conn.close()
    return render_template("po.html", po_list=po_with_total, project_list=project_list, vendors=vendors, materials=materials)


@app.route("/po/edit/<int:id>", methods=["GET", "POST"])
def edit_po(id):
    if not session.get("username"):
        return redirect(url_for("login"))
    conn = get_db()

    if request.method == "POST":
        project_name = request.form.get("project_name")
        vendor_name = request.form.get("vendor_name")
        po_date = request.form.get("po_date")
        delivery_address = request.form.get("delivery_address")
        quotation_no = request.form.get("quotation_no")
        
        try:
            cursor = conn.cursor()
            # 1. PO ஹெட்டரை அப்டேட் பண்றோம்
            cursor.execute("""
                UPDATE po SET project_name=?, vendor_name=?, po_date=?, delivery_address=?, quotation_no=? WHERE id=?
            """, (project_name, vendor_name, po_date, delivery_address, quotation_no, id))
            
            # 2. பழைய ஐட்டம்ஸை டெலீட் பண்ணி புதுசா ஆட் பண்றோம்
            cursor.execute("DELETE FROM po_items WHERE po_id = ?", (id,))
            
            material_names = request.form.getlist("material_name[]")
            hsn_codes = request.form.getlist("hsn_code[]")
            quantities = request.form.getlist("quantity[]")
            units = request.form.getlist("unit[]")
            rates = request.form.getlist("rate[]")
            
            for i in range(len(material_names)):
                if material_names[i].strip():
                    qty = float(quantities[i]) if quantities[i] else 0
                    rt = float(rates[i]) if rates[i] else 0
                    cursor.execute("INSERT INTO po_items (po_id, material_name, hsn_code, quantity, unit, rate) VALUES (?, ?, ?, ?, ?, ?)", (id, material_names[i], hsn_codes[i], qty, units[i], rt))
            
            conn.commit()
            flash("Purchase Order updated successfully!", "success")
            conn.close()
            return redirect(url_for("po"))
        except Exception as e:
            flash(f"Error: {str(e)}", "error")

    # GET Request
    po_data = conn.execute("SELECT * FROM po WHERE id = ?", (id,)).fetchone()
    items = conn.execute("SELECT * FROM po_items WHERE po_id = ?", (id,)).fetchall()
    project_list = conn.execute("SELECT project_name FROM projects").fetchall()
    vendors = conn.execute("SELECT party_name FROM parties WHERE party_type = 'Creditor'").fetchall()
    materials = conn.execute("SELECT material_name, unit FROM stock").fetchall()
    conn.close()
    
    if not po_data:
        flash("PO not found!", "error")
        return redirect(url_for("po"))
        
    return render_template("edit_po.html", po=po_data, items=items, project_list=project_list, vendors=vendors, materials=materials)


@app.route("/po/print/<int:id>")
def print_po(id):
    if not session.get("username"):
        return redirect(url_for("login"))
    conn = get_db()
    po_data = conn.execute("SELECT * FROM po WHERE id = ?", (id,)).fetchone()
    items = conn.execute("SELECT * FROM po_items WHERE po_id = ?", (id,)).fetchall()
    vendor_data = conn.execute("SELECT * FROM parties WHERE party_name = ? AND party_type = 'Creditor'", (po_data['vendor_name'],)).fetchone()
    conn.close()
    if not po_data:
        flash("PO not found!", "error")
        return redirect(url_for("po"))
    return render_template("print_po.html", po=po_data, items=items, vendor=vendor_data)


# ----------------------------------
# REPORTS (Project-wise & Month-wise)
# ----------------------------------

@app.route("/reports", methods=["GET"])
def reports():
    if not session.get("username"):
        return redirect(url_for("login"))
    conn = get_db()
    selected_project = request.args.get("project", "")
    selected_month = request.args.get("month", "") 
    
    if selected_project:
        projects = conn.execute("SELECT * FROM projects WHERE project_name = ?", (selected_project,)).fetchall()
    else:
        projects = conn.execute("SELECT * FROM projects").fetchall()
        
    po_query = "SELECT * FROM po WHERE 1=1"
    po_params = []
    if selected_project:
        po_query += " AND project_name = ?"
        po_params.append(selected_project)
    if selected_month:
        po_query += " AND strftime('%Y-%m', po_date) = ?"
        po_params.append(selected_month)
    po_raw_list = conn.execute(po_query + " ORDER BY id DESC", po_params).fetchall()
    
    po_list = []
    for p in po_raw_list:
        items = conn.execute("SELECT quantity, rate FROM po_items WHERE po_id = ?", (p['id'],)).fetchall()
        total = sum(i['quantity'] * i['rate'] for i in items)
        po_list.append({**dict(p), 'total_amount': total})

    purchase_query = "SELECT * FROM purchases WHERE 1=1"
    purchase_params = []
    if selected_project:
        purchase_query += " AND project_name = ?"
        purchase_params.append(selected_project)
    if selected_month:
        purchase_query += " AND strftime('%Y-%m', invoice_date) = ?"
        purchase_params.append(selected_month)
    purchase_list = conn.execute(purchase_query + " ORDER BY id DESC", purchase_params).fetchall()

    bill_query = "SELECT * FROM bills WHERE 1=1"
    bill_params = []
    if selected_project:
        bill_query += " AND project_name = ?"
        bill_params.append(selected_project)
    if selected_month:
        bill_query += " AND strftime('%Y-%m', bill_date) = ?"
        bill_params.append(selected_month)
    bills_list = conn.execute(bill_query + " ORDER BY id DESC", bill_params).fetchall()

    project_list = conn.execute("SELECT project_name FROM projects").fetchall()
    conn.close()
    return render_template("reports.html", projects=projects, po_list=po_list, purchase_list=purchase_list, bills_list=bills_list, project_list=project_list, selected_project=selected_project, selected_month=selected_month)


# ----------------------------------
# DATA BACKUP & LOGOUT
# ----------------------------------

@app.route("/backup")
def backup():
    if not session.get("username"):
        return redirect(url_for("login"))
    if os.path.exists(DATABASE):
        date_str = datetime.now().strftime("%Y-%m-%d_%H-%M")
        backup_name = f"GOMS_ERP_Backup_{date_str}.db"
        return send_file(DATABASE, as_attachment=True, download_name=backup_name)
    else:
        flash("Database file not found!", "error")
        return redirect(url_for("dashboard"))

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ----------------------------------
# START APPLICATION
# ----------------------------------

if __name__ == "__main__":
    init_db()
    print("--------------------------------")
    print("GOMS POWER FAB PVT LTD ERP")
    print("--------------------------------")
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)