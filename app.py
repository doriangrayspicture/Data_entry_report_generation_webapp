from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_file
import pymysql
import pandas as pd
from io import BytesIO
from datetime import datetime
from fuzzywuzzy import process, fuzz

app = Flask(__name__)
app.secret_key = '9b1de23f79a04b2e81c6d71a2ceaf8b1'


def get_db_connection():
    return pymysql.connect(
        host="localhost",
        user="root",
        password="sunetra",
        database="webform",
        autocommit=True,
        cursorclass=pymysql.cursors.DictCursor
    )

# -------------------------------------------
#  Global Feeder Cache (Loaded Once)
# -------------------------------------------

feeder_cache = None

# app.py

def get_feeder_data():
    """Load feeder data from MySQL only once and cache it."""
    global feeder_cache
    if feeder_cache is None:
        conn = get_db_connection()
        cursor = conn.cursor()
        # CHANGE: Use the correct column names from your DDL
        cursor.execute("""
            SELECT 
                Feeder_11Kv_Name AS feeder_name,  
                Codes AS feeder_code
            FROM feeder_data
            WHERE Feeder_11Kv_Name IS NOT NULL AND Codes IS NOT NULL
        """)
        feeder_cache = cursor.fetchall()
        conn.close()
    return feeder_cache



@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM user WHERE username=%s AND password=%s", (username, password))
            user = cursor.fetchone()
        conn.close()

        if user:
            session['username'] = user['username']
            session['role'] = user['role']
            flash("Login successful!", "success")
            return redirect(url_for('report_page'))
        else:
            flash("Invalid username or password", "danger")
            return redirect(url_for('login'))
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out successfully!", "info")
    return redirect(url_for('login'))


@app.route('/')
def home():
    if 'username' not in session:
        return redirect(url_for('login'))
    return redirect(url_for('login'))

@app.route('/insert')
def insert_page():
    """Renders the data entry page, accessible after login."""
    if 'username' not in session:
        return redirect(url_for('login'))
    # insert.html contains the data entry forms (Feeder, Generation, etc.)
    return render_template('insert.html')


@app.route('/insert_feeder', methods=['POST'])
def insert_feeder():
    if 'username' not in session:
        return jsonify({"status": "error", "message": "Unauthorized"}), 403

    #  Get form data
    data = request.form
    circle_name = data.get('circle_name')
    intake_point = data.get('intake_point')
    feeder_name = data.get('feeder_name')
    start_time = data.get('start_time')
    end_time = data.get('end_time')
    outage_kw = data.get('outage_kw')
    outage_restoration = data.get('outage_restoration')
    affected_count = data.get('affected_count')
    total_count = data.get('total_count')
    category = data.get('category')
    reason = data.get('reason')          # already mapped in frontend
    subreason = data.get('subreason')
    remarks = data.get('remarks')

    #  Get cached feeder data
    feeder_rows = get_feeder_data()
    feeder_names = [row['feeder_name'] for row in feeder_rows]

    #  Fuzzy match to find best feeder code
    match = process.extractOne(feeder_name, feeder_names, scorer=fuzz.token_sort_ratio)
    if match and match[1] >= 70:
        matched_name = match[0]
        matched_row = next((r for r in feeder_rows if r['feeder_name'] == matched_name), None)
        feeder_code = matched_row['feeder_code'] if matched_row else "UNKNOWN"
    else:
        feeder_code = "UNKNOWN"
    from datetime import datetime

    start_time = datetime.strptime(start_time, "%Y-%m-%dT%H:%M")
    end_time = datetime.strptime(end_time, "%Y-%m-%dT%H:%M")


    #  Insert into feeder_interruption
    conn = get_db_connection()
    with conn.cursor() as cursor:
        insert_sql = """
            INSERT INTO feeder_interruption (
                circle_name, intake_point, interruption_reason_code, feeder_name,
                start_timestamp, end_timestamp, outage_kwh, outage_kwh_restoration,
                affected_consumer_count, total_consumer, sub_reasons, remarks,
                created, feeder_code, created_by, interruption_category
            )
            VALUES (
                %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s, %s,
                NOW(6), %s, %s, %s
            )
        """
        cursor.execute(insert_sql, (
            circle_name, intake_point, reason, feeder_name,
            start_time, end_time, outage_kw, outage_restoration,
            affected_count, total_count, subreason, remarks,
            feeder_code, session['username'], category
        ))
        conn.commit()
    conn.close()

    return jsonify({
        "status": "success",
        "message": f"Inserted successfully with feeder code: {feeder_code}"
    })


@app.route("/insert_generation", methods=["POST"])
def insert_generation():
    try:
        data = request.form
        generation_date_str= data.get("generation_date")
        generation_date = datetime.strptime(generation_date_str, "%Y-%m-%dT%H:%M")
        generation_kwh = data.get("generation_kwh")
        auxilary_kwh = data.get("auxilary_kwh")
        coal_consumption = data.get("coal_consumption")
        heat_rate = data.get("heat_rate")
        created_by = session.get('username', 'System')
        created = datetime.now()

        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
            INSERT INTO power_generation 
            (generation_date, generation_kwh, auxilary_kwh, coal_consumption, heat_rate, created, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(query, (generation_date, generation_kwh, auxilary_kwh,
                               coal_consumption, heat_rate, created, created_by))
        connection.commit()
        cursor.close()
        connection.close()

        return jsonify({"status": "success", "message": "✅ Power Generation record inserted successfully."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})



@app.route("/insert_outage", methods=["POST"])
def insert_outage():
    try:
        data = request.form
        circle_name = data.get("circle_name")
        utility_name = data.get("utility_name")
        intake_point = data.get("intake_point")
        failure_type = data.get("failure_type")
        start_timestamp_str= data.get("start_time")
        end_timestamp_str = data.get("end_time")
        remarks = data.get("remarks")
        source_bulk = data.get("source_bulk")
        created_by = session.get('username', 'System')
        created = datetime.now()

        start_timestamp = datetime.strptime(start_timestamp_str, "%Y-%m-%dT%H:%M") 
        end_timestamp = datetime.strptime(end_timestamp_str, "%Y-%m-%dT%H:%M")

        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
            INSERT INTO source_outage 
            (circle_name, utility_name, intake_point, failure_type, start_timestamp, end_timestamp, remarks, created, source_bulk, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(query, (circle_name, utility_name, intake_point, failure_type,
                               start_timestamp, end_timestamp, remarks, created, source_bulk, created_by))
        connection.commit()
        cursor.close()
        connection.close()

        return jsonify({"status": "success", "message": "✅ Source Outage record inserted successfully."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})



@app.route("/insert_billing", methods=["POST"])
def insert_billing():
    try:
        data = request.form
        year = data.get("year")
        month = data.get("month")
        billing_mu = data.get("billing_mu")
        amount = data.get("amount")
        created = datetime.now()

        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
            INSERT INTO prepaid_billing 
            (year, month, billing_mu, amount, created)
            VALUES (%s, %s, %s, %s, %s)
        """
        cursor.execute(query, (year, month, billing_mu, amount, created))
        connection.commit()
        cursor.close()
        connection.close()

        return jsonify({"status": "success", "message": "✅ Prepaid Billing record inserted successfully."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})






@app.route('/report')
def report_page():
    if 'username' not in session:
        return redirect(url_for('login'))
    return render_template('report.html')


@app.route('/get_regions', methods=['GET'])
def get_regions():
    report = request.args.get('report')
    conn = get_db_connection()
    regions = []
    with conn.cursor() as cursor:
        if report == "Feeder Interruption":
            cursor.execute("SELECT DISTINCT circle_name AS region FROM feeder_interruption")
        elif report == "Source Outage":
            cursor.execute("SELECT DISTINCT circle_name AS region FROM source_outage")
        else:
            conn.close()
            return jsonify([])
        result = cursor.fetchall()
        regions = [row['region'] for row in result]
    conn.close()
    return jsonify(regions)

@app.route('/generate_report', methods=['POST'])
def generate_report():
    report = request.form.get('report')
    region = request.form.get('region')
    from_date = request.form.get('from_date')
    to_date = request.form.get('to_date')

    conn = get_db_connection()
    query = ""
    params = []

    # Choose correct table
    if report == "Feeder Interruption":
        table = "feeder_interruption"
        query = "SELECT * FROM feeder_interruption WHERE 1=1"
        if region:
            query += " AND circle_name = %s"
            params.append(region)
        if from_date and to_date:
            query += " AND start_timestamp BETWEEN %s AND %s"
            params += [from_date, to_date]

    elif report == "Power Generation":
        table = "power_generation"
        query = "SELECT * FROM power_generation WHERE 1=1"
        if from_date and to_date:
            query += " AND generation_date BETWEEN %s AND %s"
            params += [from_date, to_date]

    elif report == "Source Outage":
        table = "source_outage"
        query = "SELECT * FROM source_outage WHERE 1=1"
        if region:
            query += " AND circle_name = %s"
            params.append(region)
        if from_date and to_date:
            query += " AND start_timestamp BETWEEN %s AND %s"
            params += [from_date, to_date]

    elif report == "Prepaid Billing":
        table = "prepaid_billing"
        query = "SELECT * FROM prepaid_billing"

    else:
        return jsonify({"columns": [], "rows": []})

    with conn.cursor() as cursor:
        cursor.execute(query, tuple(params))
        rows = cursor.fetchall()
        columns = [desc[0] for desc in cursor.description]
    conn.close()

    # Include role & table name for frontend logic
    return jsonify({
        "columns": columns,
        "rows": rows,
        "role": session.get("role", "u"),
        "table": table
    })

# -----------------------------
# 🔹 DELETE ROW (Admins only)
# -----------------------------
@app.route('/delete_row', methods=['POST'])
def delete_row():
    if session.get('role', '').lower() != 'a':
        return jsonify({"status": "error", "message": "Unauthorized"}), 403

    data = request.json
    table = data.get('table')
    row_id = data.get('row_id')

    conn = get_db_connection()
    with conn.cursor() as cursor:
        cursor.execute(f"DELETE FROM {table} WHERE row_id = %s", (row_id,))
        conn.commit()
    conn.close()

    return jsonify({"status": "success", "message": "Row deleted successfully"})


# -----------------------------
# 🔹 UPDATE ROW (Admins only)
# -----------------------------
from datetime import datetime

@app.route('/update_row', methods=['POST'])
def update_row():
    if session.get('role', '').lower() != 'a':
        return jsonify({"status": "error", "message": "Unauthorized"}), 403

    data = request.get_json(silent=True)
    if not data:
        return jsonify({"status": "error", "message": "Invalid JSON"}), 400

    table = data.get('table')
    row_id = data.get('row_id')
    updates = data.get('updates', {})

    if not table or not row_id or not updates:
        return jsonify({"status": "error", "message": "Missing fields"}), 400

    # Automatically ignore generated or computed columns
    generated_columns = ['outage_min', 'interruption_date', 'duration_interruption_min']
    for col in generated_columns:
        updates.pop(col, None)

    #  Normalize date/datetime values
    from datetime import datetime
    for key, value in updates.items():
        if isinstance(value, str) and "GMT" in value:
            try:
                parsed = datetime.strptime(value, "%a, %d %b %Y %H:%M:%S %Z")
                updates[key] = parsed.strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                pass

    if not updates:
        return jsonify({"status": "error", "message": "No valid fields to update"}), 400

    set_clause = ", ".join([f"{col}=%s" for col in updates.keys()])
    values = list(updates.values()) + [row_id]

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            sql = f"UPDATE {table} SET {set_clause} WHERE row_id = %s"
            cursor.execute(sql, values)
        conn.commit()
        return jsonify({"status": "success", "message": "Row updated successfully"})
    except Exception as e:
        conn.rollback()
        print("SQL Error:", str(e))
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        conn.close()

@app.route('/download_report', methods=['GET'])
def download_report():
    report = request.args.get('report')
    region = request.args.get('region')
    from_date = request.args.get('from_date')
    to_date = request.args.get('to_date')

    conn = get_db_connection()
    query = ""
    params = []

    if report == "Feeder Interruption":
        query = "SELECT * FROM feeder_interruption WHERE 1=1"
        if region:
            query += " AND circle_name = %s"
            params.append(region)
        if from_date and to_date:
            query += " AND start_timestamp BETWEEN %s AND %s"
            params += [from_date, to_date]

    elif report == "Power Generation":
        query = "SELECT * FROM power_generation WHERE 1=1"
        if from_date and to_date:
            query += " AND generation_date BETWEEN %s AND %s"
            params += [from_date, to_date]

    elif report == "Source Outage":
        query = "SELECT * FROM source_outage WHERE 1=1"
        if region:
            query += " AND circle_name = %s"
            params.append(region)
        if from_date and to_date:
            query += " AND start_timestamp BETWEEN %s AND %s"
            params += [from_date, to_date]

    elif report == "Prepaid Billing":
        query = "SELECT * FROM prepaid_billing"

    else:
        flash("Invalid report type", "danger")
        return redirect(url_for('report_page'))

    with conn.cursor() as cursor:
        cursor.execute(query, tuple(params))
        rows = cursor.fetchall()
        columns = [desc[0] for desc in cursor.description]
    conn.close()

    df = pd.DataFrame(rows, columns=columns)
    output = BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, index=False, sheet_name='Report')
    output.seek(0)

    filename = f"{report.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    return send_file(output, as_attachment=True, download_name=filename,
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


if __name__ == '__main__':
    app.run(debug=True)
