import sqlite3
import datetime

DB_FILE = "canteen_management.db"

def get_conn():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    cur = conn.cursor()

    # Customer table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS Customer (
        customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
        login_id TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        address TEXT NOT NULL,
        phone TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    """)

    # Menu table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS Menu (
        food_id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        price REAL NOT NULL,
        availability INTEGER NOT NULL DEFAULT 1
    );
    """)

    # Orders table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS Orders (
        order_id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_login TEXT NOT NULL,
        total REAL NOT NULL,
        order_date TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Pending'
    );
    """)

    # OrderItems table (one row per item in an order)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS OrderItems (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        food_id INTEGER NOT NULL,
        food_name TEXT NOT NULL,
        category TEXT NOT NULL,
        quantity INTEGER NOT NULL,
        price REAL NOT NULL,
        FOREIGN KEY(order_id) REFERENCES Orders(order_id),
        FOREIGN KEY(food_id) REFERENCES Menu(food_id)
    );
    """)

    conn.commit()

    # Ensure a default admin account exists (login_id: admin)
    cur.execute("SELECT * FROM Customer WHERE login_id = ?", ("admin",))
    if not cur.fetchone():
        import hashlib
        pwd = "admin123"  # default admin password (encourage change)
        pwd_hash = hashlib.sha256(pwd.encode('utf-8')).hexdigest()
        cur.execute("""
            INSERT INTO Customer (login_id, name, email, address, phone, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, ("admin", "Administrator", "admin@canteen.com", "Campus", "0000000000", pwd_hash, datetime.datetime.now().isoformat()))
    conn.commit()

    conn.close()


# ---------- Customer helpers ----------
def add_customer(login_id, name, email, address, phone, password_hash):
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO Customer (login_id, name, email, address, phone, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (login_id, name, email, address, phone, password_hash, datetime.datetime.now().isoformat()))
        conn.commit()
        return True, None
    except sqlite3.IntegrityError as e:
        return False, str(e)
    finally:
        conn.close()

def get_customer_by_login(login_id):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM Customer WHERE login_id = ?", (login_id,))
    row = cur.fetchone()
    conn.close()
    return row

def get_customer_by_email_or_phone(value):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM Customer WHERE email = ? OR phone = ?", (value, value))
    row = cur.fetchone()
    conn.close()
    return row

# ---------- Menu helpers ----------
def add_menu_item(name, category, price):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("INSERT INTO Menu (name, category, price, availability) VALUES (?, ?, ?, 1)", (name, category, price))
    conn.commit()
    conn.close()

def update_menu_item(food_id, name=None, category=None, price=None, availability=None):
    conn = get_conn()
    cur = conn.cursor()
    # Build dynamic update
    fields = []
    params = []
    if name is not None:
        fields.append("name = ?"); params.append(name)
    if category is not None:
        fields.append("category = ?"); params.append(category)
    if price is not None:
        fields.append("price = ?"); params.append(price)
    if availability is not None:
        fields.append("availability = ?"); params.append(1 if availability else 0)
    if not fields:
        conn.close(); return
    params.append(food_id)
    cur.execute(f"UPDATE Menu SET {', '.join(fields)} WHERE food_id = ?", params)
    conn.commit()
    conn.close()

def delete_menu_item(food_id):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM Menu WHERE food_id = ?", (food_id,))
    conn.commit()
    conn.close()

def get_all_menu(only_available=False):
    conn = get_conn()
    cur = conn.cursor()
    if only_available:
        cur.execute("SELECT * FROM Menu WHERE availability = 1 ORDER BY food_id")
    else:
        cur.execute("SELECT * FROM Menu ORDER BY food_id")
    rows = cur.fetchall()
    conn.close()
    return rows

def search_menu_by_name(name):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM Menu WHERE name LIKE ? AND availability = 1 ORDER BY food_id", (f"%{name}%",))
    rows = cur.fetchall()
    conn.close()
    return rows

def search_menu_by_category(category):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM Menu WHERE category LIKE ? AND availability = 1 ORDER BY food_id", (f"%{category}%",))
    rows = cur.fetchall()
    conn.close()
    return rows

def get_menu_item(food_id):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM Menu WHERE food_id = ? AND availability = 1", (food_id,))
    row = cur.fetchone()
    conn.close()
    return row

# ---------- Order helpers ----------
def create_order(user_login, items):  # items = list of dicts {food_id, food_name, category, quantity, price}
    """
    Creates an Orders row and OrderItems rows.
    Returns (True, order_id) or (False, error)
    """
    conn = get_conn()
    cur = conn.cursor()
    try:
        total = sum(i['price'] * i['quantity'] for i in items)
        order_date = datetime.datetime.now().isoformat()
        cur.execute("INSERT INTO Orders (user_login, total, order_date, status) VALUES (?, ?, ?, 'Pending')",
                    (user_login, total, order_date))
        order_id = cur.lastrowid
        for it in items:
            cur.execute("""
                INSERT INTO OrderItems (order_id, food_id, food_name, category, quantity, price)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (order_id, it['food_id'], it['food_name'], it['category'], it['quantity'], it['price']))
        conn.commit()
        return True, order_id
    except Exception as e:
        conn.rollback()
        return False, str(e)
    finally:
        conn.close()

def get_orders_by_user(user_login):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM Orders WHERE user_login = ? ORDER BY order_date DESC", (user_login,))
    orders = cur.fetchall()
    results = []
    for o in orders:
        cur.execute("SELECT * FROM OrderItems WHERE order_id = ?", (o['order_id'],))
        items = cur.fetchall()
        results.append((o, items))
    conn.close()
    return results

def get_all_orders():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM Orders ORDER BY order_date DESC")
    orders = cur.fetchall()
    results = []
    for o in orders:
        cur.execute("SELECT * FROM OrderItems WHERE order_id = ?", (o['order_id'],))
        items = cur.fetchall()
        results.append((o, items))
    conn.close()
    return results

def update_order_status(order_id, new_status):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE Orders SET status = ? WHERE order_id = ?", (new_status, order_id))
    conn.commit()
    conn.close()

# Utility for admin to seed sample menu (optional)
def seed_sample_menu():
    conn = get_conn()
    cur = conn.cursor()
    sample = [
        ("Chicken Biriyani", "Main Course", 120.0),
        ("Veg Fried Rice", "Main Course", 80.0),
        ("Masala Dosa", "South Indian", 60.0),
        ("Samosa", "Snacks", 20.0),
        ("Tea", "Beverages", 10.0),
        ("Coffee", "Beverages", 15.0),
        ("Sandwich", "Fast Food", 40.0),
        ("Pizza", "Fast Food", 150.0)
    ]
    cur.executemany("INSERT INTO Menu (name, category, price, availability) VALUES (?, ?, ?, 1)", sample)
    conn.commit()
    conn.close()
