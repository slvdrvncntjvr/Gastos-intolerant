import sqlite3
from datetime import datetime

DB_PATH = "expenses.db"

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    
    # Enable foreign keys
    cursor.execute("PRAGMA foreign_keys = ON;")
    
    # Create tables
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE
    );
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS payment_methods (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE
    );
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        transaction_id TEXT UNIQUE,
        date TEXT NOT NULL,
        category_id INTEGER,
        amount_php REAL NOT NULL,
        payment_method_id INTEGER,
        description TEXT,
        status TEXT CHECK(status IN ('Paid', 'Pending', 'Cancelled', 'Unknown')),
        FOREIGN KEY (category_id) REFERENCES categories(id),
        FOREIGN KEY (payment_method_id) REFERENCES payment_methods(id)
    );
    """)
    
    conn.commit()
    
    # Pre-populate Categories
    default_categories = [
        'Transportation', 'Food & Dining', 'Rent', 'Utilities', 
        'Entertainment', 'Savings', 'Education', 'Healthcare', 
        'Subscriptions', 'Shopping', 'Others'
    ]
    for cat in default_categories:
        cursor.execute("INSERT OR IGNORE INTO categories (name) VALUES (?)", (cat,))
        
    # Pre-populate Payment Methods
    default_pms = [
        'Credit Card', 'Cash', 'GCash', 'Maya', 
        'BDO Online', 'Debit Card', 'Bank Transfer', 'Unknown'
    ]
    for pm in default_pms:
        cursor.execute("INSERT OR IGNORE INTO payment_methods (name) VALUES (?)", (pm,))
        
    conn.commit()
    conn.close()

def get_category_id(name):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM categories WHERE name = ?", (name,))
    row = cursor.fetchone()
    if row:
        cat_id = row['id']
    else:
        # Create category on the fly if it doesn't exist
        cursor.execute("INSERT INTO categories (name) VALUES (?)", (name,))
        conn.commit()
        cat_id = cursor.lastrowid
    conn.close()
    return cat_id

def get_payment_method_id(name):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM payment_methods WHERE name = ?", (name,))
    row = cursor.fetchone()
    if row:
        pm_id = row['id']
    else:
        # Create payment method on the fly if it doesn't exist
        cursor.execute("INSERT INTO payment_methods (name) VALUES (?)", (name,))
        conn.commit()
        pm_id = cursor.lastrowid
    conn.close()
    return pm_id

def add_expense(date, category_name, amount, payment_method_name, description, status, transaction_id=None):
    conn = get_connection()
    cursor = conn.cursor()
    
    cat_id = get_category_id(category_name)
    pm_id = get_payment_method_id(payment_method_name)
    
    # Generate transaction ID if not provided
    if not transaction_id:
        cursor.execute("SELECT COUNT(*) as count FROM expenses")
        count = cursor.fetchone()['count']
        transaction_id = f"TXN-{count + 1:04d}"
        # Make sure it's unique
        cursor.execute("SELECT id FROM expenses WHERE transaction_id = ?", (transaction_id,))
        while cursor.fetchone():
            count += 1
            transaction_id = f"TXN-{count + 1:04d}"

    try:
        cursor.execute("""
        INSERT INTO expenses (transaction_id, date, category_id, amount_php, payment_method_id, description, status)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (transaction_id, date, cat_id, float(amount), pm_id, description, status))
        conn.commit()
        expense_id = cursor.lastrowid
    except sqlite3.IntegrityError as e:
        conn.close()
        raise e
        
    conn.close()
    return expense_id

def update_expense(expense_id, date, category_name, amount, payment_method_name, description, status):
    conn = get_connection()
    cursor = conn.cursor()
    
    cat_id = get_category_id(category_name)
    pm_id = get_payment_method_id(payment_method_name)
    
    cursor.execute("""
    UPDATE expenses
    SET date = ?, category_id = ?, amount_php = ?, payment_method_id = ?, description = ?, status = ?
    WHERE id = ?
    """, (date, cat_id, float(amount), pm_id, description, status, expense_id))
    
    conn.commit()
    conn.close()

def update_expense_status(expense_id, status):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE expenses SET status = ? WHERE id = ?", (status, expense_id))
    conn.commit()
    conn.close()

def delete_expense(expense_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    conn.commit()
    conn.close()

def get_expense(expense_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT e.id, e.transaction_id, e.date, e.amount_php, e.description, e.status,
           c.name as category, pm.name as payment_method
    FROM expenses e
    LEFT JOIN categories c ON e.category_id = c.id
    LEFT JOIN payment_methods pm ON e.payment_method_id = pm.id
    WHERE e.id = ?
    """, (expense_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def get_all_categories():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM categories ORDER BY name")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_all_payment_methods():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM payment_methods ORDER BY name")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def list_expenses(search_query=None, category_name=None, payment_method_name=None, status=None, start_date=None, end_date=None, limit=None, offset=None):
    conn = get_connection()
    cursor = conn.cursor()
    
    query = """
    SELECT e.id, e.transaction_id, e.date, e.amount_php, e.description, e.status,
           c.name as category, pm.name as payment_method
    FROM expenses e
    LEFT JOIN categories c ON e.category_id = c.id
    LEFT JOIN payment_methods pm ON e.payment_method_id = pm.id
    WHERE 1=1
    """
    params = []
    
    if search_query:
        query += " AND (e.description LIKE ? OR e.transaction_id LIKE ?)"
        params.append(f"%{search_query}%")
        params.append(f"%{search_query}%")
        
    if category_name:
        query += " AND c.name = ?"
        params.append(category_name)
        
    if payment_method_name:
        query += " AND pm.name = ?"
        params.append(payment_method_name)
        
    if status:
        query += " AND e.status = ?"
        params.append(status)
        
    if start_date:
        query += " AND e.date >= ?"
        params.append(start_date)
        
    if end_date:
        query += " AND e.date <= ?"
        params.append(end_date)
        
    query += " ORDER BY e.date DESC, e.id DESC"
    
    if limit is not None:
        query += " LIMIT ?"
        params.append(limit)
    if offset is not None:
        query += " OFFSET ?"
        params.append(offset)
        
    cursor.execute(query, params)
    rows = cursor.fetchall()
    
    # Also get total count for pagination
    count_query = """
    SELECT COUNT(*) as total
    FROM expenses e
    LEFT JOIN categories c ON e.category_id = c.id
    LEFT JOIN payment_methods pm ON e.payment_method_id = pm.id
    WHERE 1=1
    """
    count_params = []
    if search_query:
        count_query += " AND (e.description LIKE ? OR e.transaction_id LIKE ?)"
        count_params.append(f"%{search_query}%")
        count_params.append(f"%{search_query}%")
    if category_name:
        count_query += " AND c.name = ?"
        count_params.append(category_name)
    if payment_method_name:
        count_query += " AND pm.name = ?"
        count_params.append(payment_method_name)
    if status:
        count_query += " AND e.status = ?"
        count_params.append(status)
    if start_date:
        count_query += " AND e.date >= ?"
        count_params.append(start_date)
    if end_date:
        count_query += " AND e.date <= ?"
        count_params.append(end_date)
        
    cursor.execute(count_query, count_params)
    total_count = cursor.fetchone()['total']
    
    conn.close()
    return [dict(r) for r in rows], total_count

def get_summary_stats():
    conn = get_connection()
    cursor = conn.cursor()
    
    # Total Spending (excluding Savings & Cancelled)
    cursor.execute("""
    SELECT SUM(e.amount_php) as total 
    FROM expenses e
    JOIN categories c ON e.category_id = c.id
    WHERE c.name != 'Savings' AND e.status != 'Cancelled'
    """)
    total_spend = cursor.fetchone()['total'] or 0.0
    
    # Total Savings (excluding Cancelled)
    cursor.execute("""
    SELECT SUM(e.amount_php) as total 
    FROM expenses e
    JOIN categories c ON e.category_id = c.id
    WHERE c.name = 'Savings' AND e.status != 'Cancelled'
    """)
    total_save = cursor.fetchone()['total'] or 0.0
    
    # Pending Transactions Count
    cursor.execute("SELECT COUNT(*) as count FROM expenses WHERE status = 'Pending'")
    pending_count = cursor.fetchone()['count']
    
    # Total Transaction Count
    cursor.execute("SELECT COUNT(*) as count FROM expenses")
    total_count = cursor.fetchone()['count']
    
    conn.close()
    return {
        'total_spending': total_spend,
        'total_savings': total_save,
        'pending_count': pending_count,
        'total_count': total_count
    }

def get_category_distribution():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT c.name, SUM(e.amount_php) as amount, COUNT(e.id) as count
    FROM expenses e
    JOIN categories c ON e.category_id = c.id
    WHERE e.status != 'Cancelled'
    GROUP BY c.name
    ORDER BY amount DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_payment_method_distribution():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT pm.name, SUM(e.amount_php) as amount, COUNT(e.id) as count
    FROM expenses e
    JOIN payment_methods pm ON e.payment_method_id = pm.id
    WHERE e.status != 'Cancelled'
    GROUP BY pm.name
    ORDER BY amount DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_monthly_trend():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
    SELECT strftime('%Y-%m', e.date) as month, 
           SUM(CASE WHEN c.name != 'Savings' THEN e.amount_php ELSE 0 END) as spend,
           SUM(CASE WHEN c.name = 'Savings' THEN e.amount_php ELSE 0 END) as save
    FROM expenses e
    JOIN categories c ON e.category_id = c.id
    WHERE e.status != 'Cancelled'
    GROUP BY month
    ORDER BY month ASC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]
