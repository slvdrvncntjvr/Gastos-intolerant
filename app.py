import os
from flask import Flask, jsonify, request, render_template
import database
import cleaner

app = Flask(__name__)

# Ensure database is initialized and populated with cleaned data on startup if empty
def setup_database():
    database.init_db()
    _, count = database.list_expenses(limit=1)
    if count == 0:
        print("Database is empty. Running CSV data import and cleaning...")
        cleaner.run_cleaning()
    else:
        print("Database already contains data. Skipping CSV import to preserve modifications.")

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/stats', methods=['GET'])
def get_stats():
    try:
        stats = database.get_summary_stats()
        return jsonify(stats)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/metadata', methods=['GET'])
def get_metadata():
    try:
        categories = database.get_all_categories()
        payment_methods = database.get_all_payment_methods()
        statuses = ['Paid', 'Pending', 'Cancelled', 'Unknown']
        return jsonify({
            'categories': categories,
            'payment_methods': payment_methods,
            'statuses': statuses
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/expenses', methods=['GET'])
def get_expenses():
    try:
        search = request.args.get('search', '')
        category = request.args.get('category', '')
        payment_method = request.args.get('payment_method', '')
        status = request.args.get('status', '')
        start_date = request.args.get('start_date', '')
        end_date = request.args.get('end_date', '')
        
        limit = request.args.get('limit', 15, type=int)
        page = request.args.get('page', 1, type=int)
        offset = (page - 1) * limit
        
        expenses, total = database.list_expenses(
            search_query=search if search else None,
            category_name=category if category else None,
            payment_method_name=payment_method if payment_method else None,
            status=status if status else None,
            start_date=start_date if start_date else None,
            end_date=end_date if end_date else None,
            limit=limit,
            offset=offset
        )
        
        return jsonify({
            'expenses': expenses,
            'total': total,
            'page': page,
            'limit': limit,
            'pages': (total + limit - 1) // limit
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/expenses', methods=['POST'])
def create_expense():
    try:
        data = request.json
        date = data.get('date')
        category = data.get('category')
        amount = data.get('amount_php')
        payment_method = data.get('payment_method')
        description = data.get('description', '')
        status = data.get('status', 'Pending')
        
        if not date or not category or amount is None:
            return jsonify({'error': 'Date, category, and amount are required.'}), 400
            
        expense_id = database.add_expense(
            date=date,
            category_name=category,
            amount=amount,
            payment_method_name=payment_method,
            description=description,
            status=status
        )
        
        return jsonify({'message': 'Expense created successfully.', 'id': expense_id}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/expenses/<int:expense_id>', methods=['PUT'])
def update_expense(expense_id):
    try:
        data = request.json
        date = data.get('date')
        category = data.get('category')
        amount = data.get('amount_php')
        payment_method = data.get('payment_method')
        description = data.get('description', '')
        status = data.get('status')
        
        if not date or not category or amount is None or not status:
            return jsonify({'error': 'Date, category, amount, and status are required.'}), 400
            
        database.update_expense(
            expense_id=expense_id,
            date=date,
            category_name=category,
            amount=amount,
            payment_method_name=payment_method,
            description=description,
            status=status
        )
        
        return jsonify({'message': 'Expense updated successfully.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/expenses/<int:expense_id>/status', methods=['PATCH'])
def update_status(expense_id):
    try:
        data = request.json
        status = data.get('status')
        if not status:
            return jsonify({'error': 'Status is required.'}), 400
            
        database.update_expense_status(expense_id, status)
        return jsonify({'message': 'Status updated successfully.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/expenses/<int:expense_id>', methods=['DELETE'])
def delete_expense(expense_id):
    try:
        database.delete_expense(expense_id)
        return jsonify({'message': 'Expense deleted successfully.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/charts', methods=['GET'])
def get_charts():
    try:
        categories = database.get_category_distribution()
        payments = database.get_payment_method_distribution()
        trends = database.get_monthly_trend()
        return jsonify({
            'categories': categories,
            'payments': payments,
            'trends': trends
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/reset', methods=['POST'])
def reset_database():
    try:
        print("Resetting database to default clean values...")
        cleaner.run_cleaning()
        return jsonify({'message': 'Database reset completed successfully.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    setup_database()
    # Run the server on port 5000 in debug mode
    app.run(host='127.0.0.1', port=5000, debug=True)
