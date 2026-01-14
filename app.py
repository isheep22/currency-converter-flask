from flask import Flask, render_template, request, jsonify
import sqlite3
import requests
from datetime import datetime
import os

app = Flask(__name__)
API_URL = "https://api.exchangerate-api.com/v4/latest/USD"
DB_NAME = 'data.db'

_initialized = False

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS rates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            currency TEXT UNIQUE,
            rate REAL,
            updated_at TEXT
        )
    ''')
    conn.commit()
    conn.close()

def fetch_rates():
    try:
        response = requests.get(API_URL)
        response.raise_for_status()
        return response.json()['rates']
    except Exception as e:
        print(f"Ошибка получения курсов: {e}")
        return None

def save_rates_to_db(rates):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for currency, rate in rates.items():
        cursor.execute('''
            INSERT OR REPLACE INTO rates (currency, rate, updated_at)
            VALUES (?, ?, ?)
        ''', (currency, rate, now))
    conn.commit()
    conn.close()

@app.before_request
def initialize():
    global _initialized
    if not _initialized:
        if not os.path.exists(DB_NAME) or os.path.getsize(DB_NAME) == 0:
            init_db()
            rates = fetch_rates()
            if rates:
                save_rates_to_db(rates)
                print("✅ Курсы валют загружены.")
        else:
            conn = sqlite3.connect(DB_NAME)
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM rates")
            count = cursor.fetchone()[0]
            conn.close()
            if count == 0:
                init_db()
                rates = fetch_rates()
                if rates:
                    save_rates_to_db(rates)
                    print("✅ Курсы валют загружены.")
        _initialized = True

@app.route('/')
def index():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT MAX(updated_at) FROM rates")
    last_update = cursor.fetchone()[0] or "Нет данных"
    conn.close()
    return render_template('index.html', last_update=last_update)

@app.route('/convert', methods=['POST'])
def convert():
    data = request.get_json()
    from_curr = data.get('from_currency')
    to_curr = data.get('to_currency')
    amount = float(data.get('amount', 0))

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT rate FROM rates WHERE currency = ?", (from_curr,))
    from_rate = cursor.fetchone()
    cursor.execute("SELECT rate FROM rates WHERE currency = ?", (to_curr,))
    to_rate = cursor.fetchone()
    conn.close()

    if not from_rate or not to_rate or amount <= 0:
        return jsonify({"error": "Неверные данные"}), 400

    result = round(amount * (to_rate[0] / from_rate[0]), 2)
    return jsonify({"result": result})

if __name__ == '__main__':
    app.run(debug=True)