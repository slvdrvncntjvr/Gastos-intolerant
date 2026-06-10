import csv
import re
import os
from datetime import datetime
import database

CSV_PATH = os.path.join("reference", "financial_expenses_dataset.csv")

# Normalization maps
CATEGORY_MAP = {
    'transport': 'Transportation',
    'transportation': 'Transportation',
    'food & dining': 'Food & Dining',
    'food and dining': 'Food & Dining',
    'rent': 'Rent',
    'rent': 'Rent',
    'utilities': 'Utilities',
    'utilities ': 'Utilities',
    'entertainment': 'Entertainment',
    ' entertainment': 'Entertainment',
    'savings': 'Savings',
    'education': 'Education',
    'healthcare': 'Healthcare',
    'subscriptions': 'Subscriptions',
    'shopping': 'Shopping',
    'others': 'Others'
}

PAYMENT_MAP = {
    'credit card': 'Credit Card',
    'cash': 'Cash',
    'gcash': 'GCash',
    'maya': 'Maya',
    'bdo online': 'BDO Online',
    'debit card': 'Debit Card',
    'bank transfer': 'Bank Transfer'
}

STATUS_MAP = {
    'paid': 'Paid',
    'pending': 'Pending',
    'cancelled': 'Cancelled',
    'unknown': 'Unknown'
}

# Description keywords for inference if category is missing
DESC_CAT_RULES = [
    (r'fare|ride|bus|jeepney|angkas|grab car|mrt/lrt|transport', 'Transportation'),
    (r'rent|monthly rent', 'Rent'),
    (r'game|netflix|spotify|cinema|videoke|entertainment', 'Entertainment'),
    (r'supermarket|uniqlo|shopee|lazada|7-eleven|department store|shopping', 'Shopping'),
    (r'checkup|dentist|vitamins|watsons|drug|healthcare', 'Healthcare'),
    (r'fiber|pldt|water|electricity|utilities|bill', 'Utilities'),
    (r'course|tuition|school|supplies|books|education', 'Education'),
    (r'jollibee|mcdonald|grab food|dining|food', 'Food & Dining'),
    (r'transfer to savings|savings|emergency fund', 'Savings')
]

def infer_category(description):
    if not description:
        return 'Others'
    desc_lower = description.lower()
    for pattern, cat in DESC_CAT_RULES:
        if re.search(pattern, desc_lower):
            return cat
    return 'Others'

def parse_date(date_str):
    date_str = date_str.strip()
    if not date_str:
        return None
    
    # Try Month DD, YYYY (e.g. August 27, 2024)
    try:
        return datetime.strptime(date_str, "%B %d, %Y").strftime("%Y-%m-%d")
    except ValueError:
        pass
    
    # Try YYYY-MM-DD
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        pass
    
    # Try DD-MM-YYYY
    try:
        return datetime.strptime(date_str, "%d-%m-%Y").strftime("%Y-%m-%d")
    except ValueError:
        pass
    
    # Try DD/MM/YYYY or MM/DD/YYYY (Mixed slash formats)
    if '/' in date_str:
        parts = date_str.split('/')
        if len(parts) == 3:
            try:
                a, b, c = int(parts[0]), int(parts[1]), int(parts[2])
                # If first value is > 12, it must be Day (DD/MM/YYYY)
                if a > 12:
                    return datetime.strptime(date_str, "%d/%m/%Y").strftime("%Y-%m-%d")
                # If second value is > 12, it must be Day (MM/DD/YYYY)
                elif b > 12:
                    return datetime.strptime(date_str, "%m/%d/%Y").strftime("%Y-%m-%d")
                else:
                    # Ambiguous, default to MM/DD/YYYY
                    return datetime.strptime(date_str, "%m/%d/%Y").strftime("%Y-%m-%d")
            except ValueError:
                pass
            
    # Fallbacks
    for fmt in ("%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d", "%d-%b-%Y"):
        try:
            return datetime.strptime(date_str, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
            
    return None

def run_cleaning():
    print("Initializing SQLite database structure...")
    database.init_db()
    
    # Clear existing expenses to prevent unique constraint failures on import
    conn = database.get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM expenses;")
    conn.commit()
    conn.close()
    
    if not os.path.exists(CSV_PATH):
        print(f"Error: Raw dataset not found at {CSV_PATH}")
        return
        
    print(f"Reading raw dataset from {CSV_PATH}...")
    seen_txids = set()
    cleaned_count = 0
    duplicate_count = 0
    
    with open(CSV_PATH, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        headers = next(reader)
        
        for row in reader:
            if not any(row):
                continue
                
            # Pad or truncate row to fit header length
            if len(row) < len(headers):
                row = row + [''] * (len(headers) - len(row))
            elif len(row) > len(headers):
                row = row[:len(headers)]
                
            tx_id, date_val, category_val, amount_val, pm_val, desc_val, status_val = [x.strip() for x in row]
            
            # Deduplicate transaction ID
            if tx_id in seen_txids:
                duplicate_count += 1
                continue
            seen_txids.add(tx_id)
            
            # 1. Parse Date
            cleaned_date = parse_date(date_val)
            if not cleaned_date:
                cleaned_date = datetime.today().strftime("%Y-%m-%d")
                
            # 2. Normalize Category
            cat_norm = CATEGORY_MAP.get(category_val.lower(), None)
            if not cat_norm:
                cat_norm = infer_category(desc_val)
                
            # 3. Normalize Payment Method
            pm_norm = PAYMENT_MAP.get(pm_val.lower(), 'Unknown')
            
            # 4. Normalize Status
            status_norm = STATUS_MAP.get(status_val.lower(), 'Unknown')
            if not status_val:
                status_norm = 'Unknown'
                
            # 5. Normalize Amount (Handle negative values as absolute expenses)
            if not amount_val:
                amount_cleaned = 0.0
            else:
                try:
                    amount_cleaned = abs(float(amount_val))
                except ValueError:
                    amount_cleaned = 0.0
                    
            # 6. Description
            description_cleaned = desc_val if desc_val else 'N/A'
            
            # Insert into database using database API
            database.add_expense(
                date=cleaned_date,
                category_name=cat_norm,
                amount=amount_cleaned,
                payment_method_name=pm_norm,
                description=description_cleaned,
                status=status_norm,
                transaction_id=tx_id
            )
            cleaned_count += 1
            
    print("Import and cleaning pipeline completed successfully.")
    print(f"  - Successfully imported transactions: {cleaned_count}")
    print(f"  - Skipped duplicates: {duplicate_count}")

if __name__ == "__main__":
    run_cleaning()
