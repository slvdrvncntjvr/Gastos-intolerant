# Gastos Intolerant - Expense Management System

Quick steps to get this up and running:

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Clean & import raw CSV data (Run once to set up the DB):**
   ```bash
   python cleaner.py
   ```
   *(This parses the dirty CSV dataset and populates the SQLite `expenses.db` file)*

3. **Start the local server:**
   ```bash
   python app.py
   ```

Once started, open **http://127.0.0.1:5000** in your browser to view the interactive dashboard and manage transaction records.
