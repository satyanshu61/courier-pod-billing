from flask import Flask, render_template, request, jsonify, send_file
from pathlib import Path
from datetime import date, datetime
import sqlite3
import io
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "courier_billing.db"
app = Flask(__name__)


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_code TEXT NOT NULL UNIQUE,
            client_name TEXT NOT NULL,
            aliases TEXT DEFAULT ''
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS shipments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            docket_no TEXT NOT NULL UNIQUE,
            client_id INTEGER NOT NULL,
            booking_date TEXT,
            weight REAL,
            destination TEXT,
            amount REAL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(client_id) REFERENCES clients(id)
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS scan_inbox (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            docket_no TEXT NOT NULL,
            scanned_at TEXT NOT NULL,
            source TEXT DEFAULT 'mobile',
            processed INTEGER NOT NULL DEFAULT 0
        )""")
        count = conn.execute("SELECT COUNT(*) FROM clients").fetchone()[0]
        if count == 0:
            conn.executemany(
                "INSERT INTO clients (client_code, client_name, aliases) VALUES (?, ?, ?)",
                [
                    ("DEMO01", "Sharma Electronics", "Sharma;Sharma Electronic"),
                    ("DEMO02", "ABC Traders", "ABC;ABC Trader"),
                ],
            )


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/scan")
def mobile_scan():
    return render_template("mobile_scan.html")


@app.get("/api/clients")
def clients():
    with db() as conn:
        rows = conn.execute("SELECT * FROM clients ORDER BY client_name").fetchall()
        return jsonify([dict(r) for r in rows])


@app.post("/api/clients")
def add_client():
    data = request.get_json(force=True)
    code = (data.get("client_code") or "").strip().upper()
    name = (data.get("client_name") or "").strip()
    aliases = (data.get("aliases") or "").strip()
    if not code or not name:
        return jsonify(error="Client code and client name are required."), 400
    try:
        with db() as conn:
            conn.execute("INSERT INTO clients (client_code, client_name, aliases) VALUES (?, ?, ?)",
                         (code, name, aliases))
        return jsonify(message="Client added.")
    except sqlite3.IntegrityError:
        return jsonify(error="That client code already exists."), 409


@app.post("/api/scans")
def receive_mobile_scan():
    data = request.get_json(force=True)
    docket = (data.get("docket_no") or "").strip()
    if not docket:
        return jsonify(error="No barcode value received."), 400
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO scan_inbox (docket_no, scanned_at, source) VALUES (?, ?, ?)",
            (docket, datetime.now().isoformat(timespec="seconds"), "mobile")
        )
        scan_id = cur.lastrowid
    return jsonify(message="Scan sent to laptop dashboard.", scan_id=scan_id, docket_no=docket)


@app.get("/api/scans/pending")
def pending_scans():
    with db() as conn:
        rows = conn.execute("""SELECT id, docket_no, scanned_at, source
            FROM scan_inbox WHERE processed=0 ORDER BY id DESC LIMIT 30""").fetchall()
        return jsonify([dict(r) for r in rows])


@app.get("/api/shipments")
def shipments():
    month = request.args.get("month", date.today().strftime("%Y-%m"))
    with db() as conn:
        rows = conn.execute("""SELECT s.*, c.client_code, c.client_name
            FROM shipments s JOIN clients c ON c.id=s.client_id
            WHERE substr(COALESCE(s.booking_date, s.created_at), 1, 7)=?
            ORDER BY s.id DESC""", (month,)).fetchall()
        return jsonify([dict(r) for r in rows])


@app.post("/api/shipments")
def add_shipment():
    data = request.get_json(force=True)
    docket = (data.get("docket_no") or "").strip()
    booking_date = (data.get("booking_date") or "").strip() or None
    destination = (data.get("destination") or "").strip() or None
    try:
        client_id = int(data.get("client_id"))
        weight_text = str(data.get("weight") or "").strip()
        amount_text = str(data.get("amount") or "").strip()
        weight = float(weight_text) if weight_text else None
        amount = float(amount_text) if amount_text else None
        scan_id = int(data.get("scan_id")) if data.get("scan_id") else None
    except (TypeError, ValueError):
        return jsonify(error="Select a client and enter valid numbers."), 400

    if not docket:
        return jsonify(error="Docket number is required."), 400
    if (weight is not None and weight < 0) or (amount is not None and amount < 0):
        return jsonify(error="Weight and amount cannot be negative."), 400

    try:
        with db() as conn:
            if not conn.execute("SELECT id FROM clients WHERE id=?", (client_id,)).fetchone():
                return jsonify(error="Selected client does not exist."), 400
            conn.execute("""INSERT INTO shipments
                (docket_no, client_id, booking_date, weight, destination, amount, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (docket, client_id, booking_date, weight, destination, amount,
                 datetime.now().isoformat(timespec="seconds")))
            if scan_id:
                conn.execute("UPDATE scan_inbox SET processed=1 WHERE id=?", (scan_id,))
        return jsonify(message="Shipment saved.")
    except sqlite3.IntegrityError:
        return jsonify(error="DUPLICATE: This docket number is already saved."), 409


@app.get("/api/export")
def export_excel():
    month = request.args.get("month", date.today().strftime("%Y-%m"))
    client_id = request.args.get("client_id", type=int)
    if not client_id:
        return jsonify(error="Select a client before exporting."), 400
    with db() as conn:
        client = conn.execute("SELECT * FROM clients WHERE id=?", (client_id,)).fetchone()
        if not client:
            return jsonify(error="Client not found."), 404
        rows = conn.execute("""SELECT docket_no, booking_date, weight, destination, amount
            FROM shipments WHERE client_id=?
            AND substr(COALESCE(booking_date, created_at), 1, 7)=?
            ORDER BY COALESCE(booking_date, created_at), id""", (client_id, month)).fetchall()

    wb = Workbook()
    ws = wb.active
    ws.title = "Courier Bill"
    ws.merge_cells("A1:F1")
    ws["A1"] = f"{client['client_name']} - Courier Bill - {month}"
    ws["A1"].font = Font(bold=True, size=14, color="FFFFFF")
    ws["A1"].fill = PatternFill("solid", fgColor="17365D")
    ws["A1"].alignment = Alignment(horizontal="center")
    ws.append(["Sl. No.", "Docket No.", "Booking Date", "Weight (KG)", "Destination", "Amount"])
    for cell in ws[2]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="4472C4")
    total = 0.0
    for i, row in enumerate(rows, start=1):
        amount = row["amount"]
        total += amount or 0
        ws.append([i, row["docket_no"], row["booking_date"] or "", row["weight"],
                   row["destination"] or "", amount])
    ws.append(["", "", "", "", "TOTAL", total])
    for cell in ws[ws.max_row]:
        cell.font = Font(bold=True)
    for idx, width in enumerate([10, 22, 18, 16, 25, 16], start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width
    ws.freeze_panes = "A3"
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    safe_name = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in client["client_name"])
    return send_file(output, as_attachment=True,
                     download_name=f"{safe_name}_{month}_Bill.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.get("/api/summary")
def summary():
    month = request.args.get("month", date.today().strftime("%Y-%m"))
    with db() as conn:
        total = conn.execute("""SELECT COUNT(*) FROM shipments
            WHERE substr(COALESCE(booking_date, created_at), 1, 7)=?""", (month,)).fetchone()[0]
        client_count = conn.execute("SELECT COUNT(*) FROM clients").fetchone()[0]
    return jsonify(total_shipments=total, clients=client_count)


if __name__ == "__main__":
    init_db()
    print("Courier POD Billing is running. Open http://127.0.0.1:5000 on this laptop.")
    print("For mobile scanning, connect phone and laptop to the same Wi-Fi and open http://LAPTOP-IP:5000/scan on the phone.")
    app.run(host="0.0.0.0", port=5000, debug=False)
