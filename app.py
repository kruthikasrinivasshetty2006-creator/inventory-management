import os
import sys
from dotenv import load_dotenv

# Load environment variables FIRST
load_dotenv()

from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash, send_file, send_from_directory
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from api import api_bp
import sqlite3
import hashlib
import json
from datetime import datetime, timedelta
import csv
from io import StringIO, BytesIO
from functools import wraps
import logging
from config import Config
from email_notifier import email_notifier

app = Flask(__name__)
app.config.from_object(Config)

# Initialize JWT
jwt = JWTManager(app)

# Register Blueprint
app.register_blueprint(api_bp)

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Database connection helper
def get_db_connection():
    """Create and return a database connection"""
    try:
        conn = sqlite3.connect(Config.DATABASE)
        conn.row_factory = sqlite3.Row
        
        # Enable foreign key support
        conn.execute('PRAGMA foreign_keys = ON')
        
        # Set timeout for concurrent access
        conn.execute('PRAGMA busy_timeout = 5000')
        
        return conn
    except sqlite3.Error as e:
        logger.error(f"Database connection error: {e}")
        raise

# Authentication decorators
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if session.get('role') != 'admin':
            flash('Admin access required.', 'danger')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

# ============ CONTEXT PROCESSORS ============

@app.context_processor
def inject_now():
    """Inject current datetime into all templates"""
    return {'now': datetime.now}

@app.context_processor
def inject_user():
    """Inject user info into all templates"""
    if 'user_id' in session:
        return {
            'current_user': {
                'id': session.get('user_id'),
                'username': session.get('username'),
                'role': session.get('role'),
                'full_name': session.get('full_name')
            }
        }
    return {'current_user': None}

@app.context_processor
def inject_timedelta():
    """Inject timedelta for date calculations in templates"""
    return {'timedelta': timedelta}

@app.context_processor
def inject_jwt_token():
    """Inject JWT token into templates for frontend use"""
    if 'access_token' in session:
        return {'jwt_token': session.get('access_token')}
    return {'jwt_token': None}

# ============ ROUTES ============

@app.route('/employee/new-sale', methods=['GET', 'POST'])
@login_required
def employee_new_sale():
    """Simple sale form for employees"""
    if request.method == 'POST':
        # Handle sale form submission
        product_id = request.form.get('product_id')
        quantity = request.form.get('quantity')
        customer_name = request.form.get('customer_name', '')
        
        conn = get_db_connection()
        
        # Get product
        product = conn.execute('SELECT * FROM products WHERE id = ?', (product_id,)).fetchone()
        
        if not product:
            flash('Product not found!', 'danger')
            return redirect(url_for('employee_new_sale'))
        
        # Check stock
        if product['current_stock'] < int(quantity):
            flash(f'Insufficient stock! Available: {product["current_stock"]}', 'danger')
            return redirect(url_for('employee_new_sale'))
        
        # Calculate total
        total = float(product['unit_price']) * int(quantity)
        
        # Create transaction
        conn.execute('''
            INSERT INTO transactions 
            (product_id, transaction_type, quantity, unit_price, total_amount, user_id, notes, created_at)
            VALUES (?, 'sale', ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ''', (
            product_id, 
            quantity, 
            product['unit_price'],
            total,
            session['user_id'],
            f'Sale to: {customer_name}' if customer_name else 'Sale by employee'
        ))
        
        # Update product stock
        new_stock = product['current_stock'] - int(quantity)
        conn.execute('UPDATE products SET current_stock = ? WHERE id = ?', (new_stock, product_id))
        
        conn.commit()
        conn.close()
        
        flash(f'Sale completed! Total: ${total:.2f}', 'success')
        return redirect(url_for('employee_dashboard'))
    
    # GET request - show sale form
    conn = get_db_connection()
    products = conn.execute('''
        SELECT id, name, sku, current_stock, unit_price 
        FROM products 
        WHERE current_stock > 0 
        ORDER BY name
    ''').fetchall()
    conn.close()
    
    return render_template('employee_new_sale.html', products=products)

@app.route('/favicon.ico')
def favicon():
    """Serve favicon with proper caching"""
    try:
        response = send_from_directory('static', 'favicon.ico', 
                                     mimetype='image/vnd.microsoft.icon')
        # Add cache headers to prevent 302 redirect
        response.headers['Cache-Control'] = 'public, max-age=31536000'  # 1 year
        response.headers['Expires'] = (datetime.now() + timedelta(days=365)).strftime('%a, %d %b %Y %H:%M:%S GMT')
        return response
    except:
        # Fallback: 1x1 transparent PNG with cache headers
        png_data = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x00\r\x0c\xb4\xdc\x00\x00\x00\x00IEND\xaeB`\x82'
        response = send_file(BytesIO(png_data), mimetype='image/png')
        response.headers['Cache-Control'] = 'public, max-age=31536000'
        return response

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # Check if it's an API request (JSON)
        if request.is_json:
            data = request.get_json()
            username = data.get('username')
            password = data.get('password')
            api_login = True
        else:
            # Traditional form submission
            username = request.form.get('username')
            password = request.form.get('password')
            api_login = False
        
        role = request.form.get('role', 'employee') if not api_login else 'employee'
        
        # Hash password
        hashed_password = hashlib.sha256(password.encode()).hexdigest()
        
        conn = get_db_connection()
        user = conn.execute(
            'SELECT * FROM users WHERE username = ? AND password = ? AND role = ? AND is_active = 1',
            (username, hashed_password, role)
        ).fetchone()
        conn.close()
        
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            session['full_name'] = user['full_name']
            
            # Create JWT token
            access_token = create_access_token(
                identity=str(user['id']),
                additional_claims={'role': user['role']}
            )
            session['access_token'] = access_token
            
            logger.info(f"User {user['username']} logged in successfully")
            
            # For API login, return JSON
            if api_login:
                return jsonify({
                    'success': True,
                    'access_token': access_token,
                    'user': {
                        'id': user['id'],
                        'username': user['username'],
                        'role': user['role'],
                        'full_name': user['full_name']
                    }
                })
            
            # For traditional login, redirect
            flash(f'Welcome back, {user["full_name"]}!', 'success')
            
            # Redirect based on role
            if user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('employee_dashboard'))
        else:
            logger.warning(f"Failed login attempt for username: {username}")
            if api_login:
                return jsonify({'success': False, 'error': 'Invalid credentials'}), 401
            else:
                flash('Invalid credentials or user not found.', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    # Clear session
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

# ============ FIXED: CURRENT TOKEN ENDPOINT ============
@app.route('/api/current-token', methods=['GET'])
@login_required
def get_current_token():
    """Get current JWT token for authenticated user"""
    token = session.get('access_token')
    
    if not token:
        return jsonify({
            'success': False,
            'error': 'No token found in session',
            'session_keys': list(session.keys())
        }), 401
    
    return jsonify({
        'success': True,
        'access_token': token,
        'user_id': session.get('user_id')
    })

@app.route('/dashboard')
@login_required
def dashboard():
    if session.get('role') == 'admin':
        return redirect(url_for('admin_dashboard'))
    else:
        return redirect(url_for('employee_dashboard'))

@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    conn = get_db_connection()
    
    # Optimized single query for statistics
    stats = conn.execute('''
        SELECT 
            (SELECT COUNT(*) FROM products) as total_products,
            (SELECT COUNT(*) FROM products WHERE current_stock > 0 
             AND current_stock <= min_stock_threshold) as low_stock_items,
            (SELECT COALESCE(SUM(current_stock * unit_price), 0) FROM products) as total_stock_value,
            (SELECT COUNT(*) FROM users WHERE role = 'employee' AND is_active = 1) as total_employees,
            (SELECT COUNT(*) FROM transactions WHERE DATE(created_at) = DATE('now')) as today_transactions,
            (SELECT COALESCE(SUM(total_amount), 0) FROM transactions 
             WHERE transaction_type = 'sale' AND DATE(created_at) = DATE('now')) as today_sales,
            (SELECT COUNT(*) FROM products WHERE current_stock = 0) as out_of_stock_items
        FROM (SELECT 1)
    ''').fetchone()
    
    # Get recent alerts
    alerts = conn.execute('''
        SELECT a.*, p.name as product_name, p.sku
        FROM alerts a 
        JOIN products p ON a.product_id = p.id 
        WHERE a.is_read = 0 
        ORDER BY a.created_at DESC 
        LIMIT 10
    ''').fetchall()
    
    # Get recent transactions
    recent_transactions = conn.execute('''
        SELECT t.*, p.name as product_name, u.full_name as user_name
        FROM transactions t
        JOIN products p ON t.product_id = p.id
        JOIN users u ON t.user_id = u.id
        ORDER BY t.created_at DESC
        LIMIT 10
    ''').fetchall()
    
    # Get low stock items
    low_stock_items = conn.execute('''
        SELECT * FROM products 
        WHERE current_stock > 0 AND current_stock <= min_stock_threshold 
        ORDER BY current_stock ASC 
        LIMIT 5
    ''').fetchall()
    
    conn.close()
    
    return render_template('admin_dashboard.html', 
                         stats=stats, 
                         alerts=alerts, 
                         transactions=recent_transactions,
                         low_stock_items=low_stock_items)

@app.route('/employee/dashboard')
@login_required
def employee_dashboard():
    conn = get_db_connection()
    
    # Get products assigned to employee or all products
    products = conn.execute('''
        SELECT * FROM products 
        WHERE current_stock > 0 
        ORDER BY name 
        LIMIT 50
    ''').fetchall()
    
    # Get low stock items
    low_stock = conn.execute('''
        SELECT * FROM products 
        WHERE current_stock <= min_stock_threshold 
        ORDER BY current_stock ASC 
        LIMIT 10
    ''').fetchall()
    
    # Get recent transactions by this employee
    user_id = session.get('user_id')
    recent_transactions = conn.execute('''
        SELECT t.*, p.name as product_name
        FROM transactions t
        JOIN products p ON t.product_id = p.id
        WHERE t.user_id = ?
        ORDER BY t.created_at DESC
        LIMIT 10
    ''', (user_id,)).fetchall()
    
    conn.close()
    
    return render_template('employee_dashboard.html', 
                         products=products, 
                         low_stock=low_stock,
                         recent_transactions=recent_transactions)

# Product Management Routes
@app.route('/products')
@login_required
def products():
    search = request.args.get('search', '')
    category = request.args.get('category', '')
    stock_filter = request.args.get('stock', '')
    page = request.args.get('page', 1, type=int)
    
    conn = get_db_connection()
    
    query = 'SELECT * FROM products WHERE 1=1'
    params = []
    
    if search:
        query += ' AND (name LIKE ? OR sku LIKE ? OR description LIKE ?)'
        search_term = f'%{search}%'
        params.extend([search_term, search_term, search_term])
    
    if category:
        query += ' AND category = ?'
        params.append(category)
    
    if stock_filter == 'low':
        query += ' AND current_stock <= min_stock_threshold AND current_stock > 0'
    elif stock_filter == 'out':
        query += ' AND current_stock = 0'
    elif stock_filter == 'ok':
        query += ' AND current_stock > min_stock_threshold'
    
    # Get total count
    count_query = query.replace('SELECT *', 'SELECT COUNT(*)')
    total_count = conn.execute(count_query, params).fetchone()[0]
    
    # Add pagination
    query += ' ORDER BY name LIMIT ? OFFSET ?'
    limit = Config.ITEMS_PER_PAGE
    offset = (page - 1) * limit
    params.extend([limit, offset])
    
    products_result = conn.execute(query, params).fetchall()
    
    # Get unique categories
    categories = conn.execute('SELECT DISTINCT category FROM products ORDER BY category').fetchall()
    
    # Convert Row objects to dictionaries
    products_list = []
    for product in products_result:
        products_list.append(dict(product))
    
    # Calculate statistics
    stats = conn.execute('''
        SELECT 
            COUNT(*) as total_products,
            SUM(CASE WHEN current_stock > 0 AND current_stock <= min_stock_threshold THEN 1 ELSE 0 END) as low_stock_items,
            SUM(CASE WHEN current_stock = 0 THEN 1 ELSE 0 END) as out_of_stock,
            COALESCE(SUM(current_stock * unit_price), 0) as total_value
        FROM products
    ''').fetchone()
    
    conn.close()
    
    total_pages = (total_count + limit - 1) // limit
    
    return render_template('products.html', 
                         products=products_list,
                         categories=categories,
                         search=search,
                         selected_category=category,
                         selected_stock=stock_filter,
                         page=page,
                         total_pages=total_pages,
                         total_count=total_count,
                         stats=stats)

@app.route('/product/<int:id>')
@login_required
def product_detail(id):
    conn = get_db_connection()
    product = conn.execute('SELECT * FROM products WHERE id = ?', (id,)).fetchone()
    
    if not product:
        flash('Product not found.', 'danger')
        return redirect(url_for('products'))
    
    # Get transaction history
    transactions_result = conn.execute('''
        SELECT t.*, u.full_name as user_name
        FROM transactions t
        JOIN users u ON t.user_id = u.id
        WHERE t.product_id = ?
        ORDER BY t.created_at DESC
        LIMIT 100
    ''', (id,)).fetchall()
    
    conn.close()
    
    # Convert to dictionaries
    product_dict = dict(product)
    transactions = [dict(t) for t in transactions_result]
    
    return render_template('product_detail.html', 
                         product=product_dict, 
                         transactions=transactions)

@app.route('/products/add', methods=['GET', 'POST'])
@login_required
def add_product():
    """Add new product - handles modal form submission"""
    if request.method == 'POST':
        # Get form data
        sku = request.form.get('sku', '').strip()
        name = request.form.get('name', '').strip()
        category = request.form.get('category', '').strip()
        description = request.form.get('description', '').strip()
        supplier = request.form.get('supplier', '').strip()
        unit_price = request.form.get('unit_price', '0')
        current_stock = request.form.get('current_stock', '0')
        min_stock_threshold = request.form.get('min_stock_threshold', '10')
        max_stock_threshold = request.form.get('max_stock_threshold', '100')
        location = request.form.get('location', '').strip()
        
        # Validation
        if not sku or not name or not category or not unit_price:
            flash('Please fill all required fields (SKU, Name, Category, Unit Price)', 'danger')
            return redirect(url_for('products'))
        
        try:
            # Convert to proper types
            unit_price_float = float(unit_price)
            current_stock_int = int(current_stock)
            min_stock_int = int(min_stock_threshold)
            max_stock_int = int(max_stock_threshold)
            
            if unit_price_float <= 0:
                flash('Unit price must be greater than 0', 'danger')
                return redirect(url_for('products'))
            
            if min_stock_int <= 0:
                flash('Minimum stock threshold must be greater than 0', 'danger')
                return redirect(url_for('products'))
            
            if max_stock_int <= min_stock_int:
                flash('Maximum stock must be greater than minimum stock threshold', 'danger')
                return redirect(url_for('products'))
            
            conn = get_db_connection()
            
            # Check if SKU already exists
            existing = conn.execute('SELECT id FROM products WHERE sku = ?', (sku,)).fetchone()
            if existing:
                flash(f'Product with SKU "{sku}" already exists!', 'danger')
                conn.close()
                return redirect(url_for('products'))
            
            # Insert new product
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO products 
                (sku, name, category, description, supplier, unit_price, 
                 current_stock, min_stock_threshold, max_stock_threshold, location, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ''', (
                sku, name, category, description, supplier, 
                unit_price_float, current_stock_int, min_stock_int, 
                max_stock_int, location
            ))
            
            product_id = cursor.lastrowid
            
            # If initial stock > 0, create a purchase transaction
            if current_stock_int > 0:
                total_amount = current_stock_int * unit_price_float
                cursor.execute('''
                    INSERT INTO transactions 
                    (product_id, transaction_type, quantity, unit_price, total_amount, user_id, notes, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ''', (
                    product_id,
                    'purchase',
                    current_stock_int,
                    unit_price_float,
                    total_amount,
                    session['user_id'],
                    f'Initial stock for new product {name}'
                ))
            
            conn.commit()
            conn.close()
            
            flash(f'Product "{name}" added successfully!', 'success')
            return redirect(url_for('products'))
            
        except ValueError:
            flash('Invalid numeric values. Please check your inputs.', 'danger')
            return redirect(url_for('products'))
        except Exception as e:
            flash(f'Error adding product: {str(e)}', 'danger')
            return redirect(url_for('products'))
    
    # GET request - redirect to products page (modal will handle adding)
    return redirect(url_for('products'))

@app.route('/products/update/<int:id>', methods=['GET', 'POST'])
@login_required
def update_stock_page(id):
    conn = get_db_connection()
    
    if request.method == 'POST':
        # Handle stock update
        transaction_type = request.form.get('transaction_type')
        quantity_str = request.form.get('quantity', '0')
        unit_price_str = request.form.get('unit_price', '0')
        notes = request.form.get('notes', '')
        
        # Validate inputs
        if not transaction_type or not quantity_str:
            flash('Transaction type and quantity are required.', 'danger')
            return redirect(url_for('update_stock_page', id=id))
        
        try:
            quantity = int(quantity_str)
            unit_price = float(unit_price_str) if unit_price_str else 0
        except ValueError:
            flash('Invalid number format.', 'danger')
            return redirect(url_for('update_stock_page', id=id))
        
        if quantity <= 0:
            flash('Quantity must be greater than 0.', 'danger')
            return redirect(url_for('update_stock_page', id=id))
        
        # Get product
        product = conn.execute('SELECT * FROM products WHERE id = ?', (id,)).fetchone()
        if not product:
            flash('Product not found.', 'danger')
            return redirect(url_for('products'))
        
        # Use provided unit price or default to product's price
        if unit_price <= 0:
            unit_price = product['unit_price']
        
        # Update stock
        current_stock = product['current_stock']
        if transaction_type == 'purchase':
            new_stock = current_stock + quantity
        elif transaction_type == 'sale':
            if current_stock < quantity:
                flash('Insufficient stock.', 'danger')
                return redirect(url_for('update_stock_page', id=id))
            new_stock = current_stock - quantity
        elif transaction_type == 'adjustment':
            new_stock = quantity  # Set to exact quantity for adjustment
        else:
            flash('Invalid transaction type.', 'danger')
            return redirect(url_for('update_stock_page', id=id))
        
        # Update database
        conn.execute('UPDATE products SET current_stock = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?', 
                    (new_stock, id))
        
        # Log transaction
        total_amount = quantity * unit_price
        conn.execute('''
            INSERT INTO transactions (product_id, transaction_type, quantity, 
                                    unit_price, total_amount, user_id, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ''', (
            id,
            transaction_type,
            quantity,
            unit_price,
            total_amount,
            session['user_id'],
            notes
        ))
        
        # Check for low stock alert
        if new_stock <= product['min_stock_threshold']:
            conn.execute('''
                INSERT OR IGNORE INTO alerts (product_id, alert_type, message, severity, created_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ''', (
                id,
                'low_stock',
                f'Low stock alert: {product["name"]} has {new_stock} units left',
                'critical' if new_stock == 0 else 'warning'
            ))
        
        conn.commit()
        conn.close()
        
        flash(f'Stock updated successfully. New stock: {new_stock}', 'success')
        return redirect(url_for('product_detail', id=id))
    
    else:  # GET request - show update form
        product = conn.execute('SELECT * FROM products WHERE id = ?', (id,)).fetchone()
        
        if not product:
            flash('Product not found.', 'danger')
            conn.close()
            return redirect(url_for('products'))
        
        # Get recent transactions for this product
        transactions = conn.execute('''
            SELECT t.*, u.full_name as user_name
            FROM transactions t
            JOIN users u ON t.user_id = u.id
            WHERE t.product_id = ?
            ORDER BY t.created_at DESC
            LIMIT 5
        ''', (id,)).fetchall()
        
        conn.close()
        
        # Convert to dictionaries
        product_dict = dict(product)
        transactions_list = [dict(t) for t in transactions]
        
        # Get JWT token from session
        jwt_token = session.get('access_token')
        
        return render_template('update_stock.html', 
                             product=product_dict,
                             transactions=transactions_list,
                             jwt_token=jwt_token)

@app.route('/download/template/<filename>')
@login_required
def download_template(filename):
    """Serve template files for download"""
    if filename == 'products.csv':
        # Create CSV template
        output = StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['sku', 'name', 'category', 'description', 'supplier', 
                        'unit_price', 'current_stock', 'min_stock_threshold', 
                        'max_stock_threshold', 'location'])
        
        # Write sample data
        writer.writerow(['SKU001', 'Sample Product 1', 'Electronics', 'Product description', 
                        'Supplier Inc.', '99.99', '50', '10', '100', 'Warehouse A'])
        writer.writerow(['SKU002', 'Sample Product 2', 'Clothing', '', 
                        'Fashion Co.', '29.99', '100', '20', '200', 'Shelf B3'])
        
        output.seek(0)
        return output.getvalue(), 200, {
            'Content-Type': 'text/csv',
            'Content-Disposition': 'attachment; filename="products_template.csv"'
        }
    
    return 'File not found', 404

# ============ USER MANAGEMENT ROUTES ============

@app.route('/employees')
@admin_required
def manage_employees():
    """Employee management page for admin"""
    conn = get_db_connection()
    
    # Get all employees
    employees = conn.execute('''
        SELECT id, username, email, full_name, role, phone, 
               created_at, is_active 
        FROM users 
        WHERE role = 'employee' 
        ORDER BY created_at DESC
    ''').fetchall()
    
    # Calculate statistics
    stats = conn.execute('''
        SELECT 
            COUNT(*) as total_employees,
            SUM(CASE WHEN is_active = 1 THEN 1 ELSE 0 END) as active_employees,
            SUM(CASE WHEN is_active = 0 THEN 1 ELSE 0 END) as inactive_employees,
            SUM(CASE WHEN DATE(created_at) = DATE('now') THEN 1 ELSE 0 END) as recently_added
        FROM users 
        WHERE role = 'employee'
    ''').fetchone()
    
    # Convert to dictionaries
    employees_list = [dict(emp) for emp in employees]
    
    conn.close()
    return render_template('employees/manage_employees.html', 
                         employees=employees_list,
                         stats=stats)

@app.route('/employees/add', methods=['GET', 'POST'])
@admin_required
def add_employee():
    """Add new employee"""
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        full_name = request.form.get('full_name')
        phone = request.form.get('phone')
        role = 'employee'  # Default role for this page
        
        # Generate initial password (first 4 chars of username + '123')
        temp_password = username[:4].lower() + '123'
        hashed_password = hashlib.sha256(temp_password.encode()).hexdigest()
        
        conn = get_db_connection()
        try:
            conn.execute('''
                INSERT INTO users (username, password, email, full_name, phone, role, created_at)
                VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ''', (username, hashed_password, email, full_name, phone, role))
            conn.commit()
            flash(f'Employee {full_name} added successfully! Temporary password: {temp_password}', 'success')
            return redirect(url_for('manage_employees'))
        except sqlite3.IntegrityError:
            flash('Username or email already exists!', 'danger')
        finally:
            conn.close()
    
    return render_template('employees/add_employee.html')

@app.route('/employees/edit/<int:id>', methods=['GET', 'POST'])
@admin_required
def edit_employee(id):
    """Edit employee details"""
    conn = get_db_connection()
    
    if request.method == 'POST':
        full_name = request.form.get('full_name')
        email = request.form.get('email')
        phone = request.form.get('phone')
        is_active = request.form.get('is_active') == 'on'
        
        conn.execute('''
            UPDATE users 
            SET full_name = ?, email = ?, phone = ?, is_active = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (full_name, email, phone, is_active, id))
        conn.commit()
        conn.close()
        
        flash('Employee updated successfully!', 'success')
        return redirect(url_for('manage_employees'))
    
    # GET request - load employee data
    employee = conn.execute('''
        SELECT id, username, email, full_name, phone, role, is_active, created_at
        FROM users 
        WHERE id = ?
    ''', (id,)).fetchone()
    
    conn.close()
    
    if not employee:
        flash('Employee not found!', 'danger')
        return redirect(url_for('manage_employees'))
    
    return render_template('employees/edit_employee.html', employee=dict(employee))

@app.route('/employees/reset-password/<int:id>', methods=['POST'])
@admin_required
def reset_employee_password(id):
    """Reset employee password"""
    conn = get_db_connection()
    
    # Get employee username
    employee = conn.execute('SELECT username FROM users WHERE id = ?', (id,)).fetchone()
    
    if not employee:
        flash('Employee not found!', 'danger')
        return redirect(url_for('manage_employees'))
    
    # Generate new password (first 4 chars + '123')
    new_password = employee['username'][:4].lower() + '123'
    hashed_password = hashlib.sha256(new_password.encode()).hexdigest()
    
    conn.execute('UPDATE users SET password = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?', (hashed_password, id))
    conn.commit()
    conn.close()
    
    flash(f'Password reset successfully! New password: {new_password}', 'success')
    return redirect(url_for('manage_employees'))

@app.route('/employees/delete/<int:id>', methods=['POST'])
@admin_required
def delete_employee(id):
    """Soft delete employee (deactivate)"""
    conn = get_db_connection()
    
    # Don't allow deleting yourself
    if id == session.get('user_id'):
        flash('You cannot delete your own account!', 'danger')
        return redirect(url_for('manage_employees'))
    
    conn.execute('UPDATE users SET is_active = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    
    flash('Employee deactivated successfully!', 'success')
    return redirect(url_for('manage_employees'))

# ============ REPORTING ROUTES ============

@app.route('/reports')
@login_required
def reports_dashboard():
    """Reports dashboard"""
    return render_template('reports/reports_dashboard.html')

@app.route('/reports/sales')
@login_required
def sales_report():
    """Sales report page"""
    # Get filter parameters
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    selected_category = request.args.get('category', '')
    selected_product = request.args.get('product_id', '')
    export_format = request.args.get('format', 'html')
    
    conn = get_db_connection()
    
    # Build query
    query = '''
        SELECT t.*, p.name as product_name, p.sku, p.category, u.full_name as user_name
        FROM transactions t
        JOIN products p ON t.product_id = p.id
        JOIN users u ON t.user_id = u.id
        WHERE t.transaction_type = 'sale'
    '''
    params = []
    
    if start_date:
        query += ' AND DATE(t.created_at) >= ?'
        params.append(start_date)
    
    if end_date:
        query += ' AND DATE(t.created_at) <= ?'
        params.append(end_date)
    
    if selected_category:
        query += ' AND p.category = ?'
        params.append(selected_category)
    
    if selected_product:
        query += ' AND t.product_id = ?'
        params.append(selected_product)
    
    query += ' ORDER BY t.created_at DESC'
    
    sales = conn.execute(query, params).fetchall()
    
    # Get summary statistics
    summary_query = '''
        SELECT 
            COUNT(*) as total_sales,
            SUM(t.quantity) as total_quantity,
            SUM(t.total_amount) as total_revenue
        FROM transactions t
        JOIN products p ON t.product_id = p.id
        WHERE t.transaction_type = 'sale'
    '''
    
    summary_params = []
    
    if start_date:
        summary_query += ' AND DATE(t.created_at) >= ?'
        summary_params.append(start_date)
    
    if end_date:
        summary_query += ' AND DATE(t.created_at) <= ?'
        summary_params.append(end_date)
    
    if selected_category:
        summary_query += ' AND p.category = ?'
        summary_params.append(selected_category)
    
    if selected_product:
        summary_query += ' AND t.product_id = ?'
        summary_params.append(selected_product)
    
    summary = conn.execute(summary_query, summary_params).fetchone()
    
    # Get categories for filter dropdown
    categories = conn.execute('SELECT DISTINCT category FROM products ORDER BY category').fetchall()
    
    # Get products for filter dropdown
    products = conn.execute('SELECT id, name, sku FROM products ORDER BY name').fetchall()
    
    conn.close()
    
    # Convert summary to dict
    summary_dict = dict(summary) if summary else {
        'total_sales': 0,
        'total_quantity': 0,
        'total_revenue': 0
    }
    
    if export_format == 'csv':
        # Export as CSV
        output = StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['Date', 'Product', 'SKU', 'Category', 'Quantity', 'Unit Price', 'Total', 'Sold By'])
        
        # Write data
        for sale in sales:
            writer.writerow([
                sale['created_at'],
                sale['product_name'],
                sale['sku'],
                sale['category'],
                sale['quantity'],
                f"${sale['unit_price']:.2f}",
                f"${sale['total_amount']:.2f}",
                sale['user_name']
            ])
        
        output.seek(0)
        filename = f"sales_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        return output.getvalue(), 200, {
            'Content-Type': 'text/csv',
            'Content-Disposition': f'attachment; filename="{filename}"'
        }
    
    return render_template('reports/sales_report.html',
                         sales=sales,
                         summary=summary_dict,
                         categories=categories,
                         products=products,
                         start_date=start_date,
                         end_date=end_date,
                         selected_category=selected_category,
                         selected_product=selected_product)

@app.route('/reports/inventory')
@login_required
def inventory_report():
    """Inventory valuation report"""
    format = request.args.get('format', 'html')
    category = request.args.get('category', '')
    low_stock_only = request.args.get('low_stock', '') == 'on'
    
    conn = get_db_connection()
    
    query = '''
        SELECT p.*,
               (p.current_stock * p.unit_price) as total_value,
               (SELECT SUM(quantity) FROM transactions 
                WHERE product_id = p.id AND transaction_type = 'purchase') as total_purchased,
               (SELECT SUM(quantity) FROM transactions 
                WHERE product_id = p.id AND transaction_type = 'sale') as total_sold
        FROM products p
        WHERE 1=1
    '''
    
    params = []
    
    if category:
        query += ' AND p.category = ?'
        params.append(category)
    
    if low_stock_only:
        query += ' AND p.current_stock <= p.min_stock_threshold'
    
    query += ' ORDER BY p.category, p.name'
    
    inventory_data = conn.execute(query, params).fetchall()
    
    # Get summary statistics
    summary_query = '''
        SELECT 
            COUNT(*) as total_products,
            SUM(current_stock) as total_stock,
            SUM(current_stock * unit_price) as total_inventory_value,
            SUM(CASE WHEN current_stock <= min_stock_threshold THEN 1 ELSE 0 END) as low_stock_count
        FROM products
    '''
    summary_params = []
    
    if category:
        summary_query += ' WHERE category = ?'
        summary_params.append(category)
    
    summary = conn.execute(summary_query, summary_params).fetchone()
    
    # Get categories for filter
    categories = conn.execute('SELECT DISTINCT category FROM products ORDER BY category').fetchall()
    
    conn.close()
    
    # Convert to dictionaries
    inventory_list = [dict(item) for item in inventory_data]
    summary_dict = dict(summary) if summary else {
        'total_products': 0,
        'total_stock': 0,
        'total_inventory_value': 0,
        'low_stock_count': 0
    }
    
    # Handle export formats
    if format == 'csv':
        output = StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['SKU', 'Product Name', 'Category', 'Current Stock', 'Min Threshold', 'Unit Price', 'Total Value', 'Status', 'Location'])
        
        # Write data
        for item in inventory_list:
            status = 'LOW STOCK' if item['current_stock'] <= item['min_stock_threshold'] else 'OK'
            total_value = item['current_stock'] * item['unit_price']
            
            writer.writerow([
                item['sku'],
                item['name'],
                item['category'],
                item['current_stock'],
                item['min_stock_threshold'],
                f"${item['unit_price']:.2f}",
                f"${total_value:.2f}",
                status,
                item.get('location', '')
            ])
        
        output.seek(0)
        filename = f"inventory_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        return output.getvalue(), 200, {
            'Content-Type': 'text/csv',
            'Content-Disposition': f'attachment; filename="{filename}"'
        }
    
    # HTML format
    return render_template('reports/inventory_report.html',
                         inventory=inventory_list,
                         summary=summary_dict,
                         categories=categories,
                         selected_category=category,
                         low_stock_only=low_stock_only)

@app.route('/reports/stock-movement')
@login_required
def stock_movement_report():
    """Stock movement report page"""
    # Get filter parameters
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    selected_category = request.args.get('category', '')
    selected_product = request.args.get('product_id', '')
    selected_type = request.args.get('transaction_type', '')
    export_format = request.args.get('format', 'html')
    
    conn = get_db_connection()
    
    # Build query
    query = '''
        SELECT 
            t.*, 
            p.name as product_name, 
            p.sku, 
            p.category,
            p.current_stock,
            p.min_stock_threshold,
            u.full_name as user_name
        FROM transactions t
        JOIN products p ON t.product_id = p.id
        JOIN users u ON t.user_id = u.id
        WHERE 1=1
    '''
    params = []
    
    if start_date:
        query += ' AND DATE(t.created_at) >= ?'
        params.append(start_date)
    
    if end_date:
        query += ' AND DATE(t.created_at) <= ?'
        params.append(end_date)
    
    if selected_category:
        query += ' AND p.category = ?'
        params.append(selected_category)
    
    if selected_product:
        query += ' AND t.product_id = ?'
        params.append(selected_product)
    
    if selected_type:
        query += ' AND t.transaction_type = ?'
        params.append(selected_type)
    
    query += ' ORDER BY t.created_at DESC'
    
    movements = conn.execute(query, params).fetchall()
    
    # Get summary statistics
    summary_query = '''
        SELECT 
            COUNT(*) as total_transactions,
            COALESCE(SUM(CASE WHEN transaction_type = 'purchase' THEN quantity ELSE 0 END), 0) as total_stock_in,
            COALESCE(SUM(CASE WHEN transaction_type = 'sale' THEN ABS(quantity) ELSE 0 END), 0) as total_stock_out,
            COALESCE(SUM(CASE WHEN transaction_type = 'adjustment' AND quantity > 0 THEN quantity 
                             WHEN transaction_type = 'adjustment' AND quantity < 0 THEN ABS(quantity) 
                             ELSE 0 END), 0) as total_adjustments
        FROM transactions t
        JOIN products p ON t.product_id = p.id
        WHERE 1=1
    '''
    
    summary_params = []
    
    if start_date:
        summary_query += ' AND DATE(t.created_at) >= ?'
        summary_params.append(start_date)
    
    if end_date:
        summary_query += ' AND DATE(t.created_at) <= ?'
        summary_params.append(end_date)
    
    if selected_category:
        summary_query += ' AND p.category = ?'
        summary_params.append(selected_category)
    
    if selected_product:
        summary_query += ' AND t.product_id = ?'
        summary_params.append(selected_product)
    
    if selected_type:
        summary_query += ' AND t.transaction_type = ?'
        summary_params.append(selected_type)
    
    summary = conn.execute(summary_query, summary_params).fetchone()
    
    # Get categories for filter dropdown
    categories = conn.execute('SELECT DISTINCT category FROM products ORDER BY category').fetchall()
    
    # Get products for filter dropdown
    products = conn.execute('SELECT id, name, sku FROM products ORDER BY name').fetchall()
    
    conn.close()
    
    # Convert summary to dict
    if summary:
        summary_dict = {
            'total_transactions': int(summary['total_transactions'] or 0),
            'total_stock_in': int(summary['total_stock_in'] or 0),
            'total_stock_out': int(summary['total_stock_out'] or 0),
            'total_adjustments': int(summary['total_adjustments'] or 0)
        }
    else:
        summary_dict = {
            'total_transactions': 0,
            'total_stock_in': 0,
            'total_stock_out': 0,
            'total_adjustments': 0
        }
    
    if export_format == 'csv':
        # Export as CSV
        output = StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['Date', 'Product', 'SKU', 'Category', 'Type', 'Quantity', 'Unit Price', 
                        'Total Value', 'User', 'Notes'])
        
        # Write data
        for movement in movements:
            writer.writerow([
                movement['created_at'],
                movement['product_name'],
                movement['sku'],
                movement['category'],
                movement['transaction_type'].title(),
                movement['quantity'],
                f"${movement['unit_price']:.2f}",
                f"${movement['total_amount']:.2f}",
                movement['user_name'],
                movement['notes'] or '-'
            ])
        
        output.seek(0)
        filename = f"stock_movement_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        return output.getvalue(), 200, {
            'Content-Type': 'text/csv',
            'Content-Disposition': f'attachment; filename="{filename}"'
        }
    
    return render_template('reports/stock_movement_report.html',
                         movements=movements,
                         summary=summary_dict,
                         categories=categories,
                         products=products,
                         start_date=start_date,
                         end_date=end_date,
                         selected_category=selected_category,
                         selected_product=selected_product,
                         selected_type=selected_type)

# ============ TRANSACTIONS ROUTE ============

@app.route('/transactions')
@login_required
def transactions():
    """View all transactions"""
    # Get filter parameters
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    transaction_type = request.args.get('type', '')
    product_id = request.args.get('product_id', '')
    page = request.args.get('page', 1, type=int)
    
    conn = get_db_connection()
    
    # Build query
    query = '''
        SELECT t.*, p.name as product_name, p.sku, p.category,
               u.full_name as user_name
        FROM transactions t
        JOIN products p ON t.product_id = p.id
        JOIN users u ON t.user_id = u.id
        WHERE 1=1
    '''
    params = []
    
    if start_date:
        query += ' AND DATE(t.created_at) >= ?'
        params.append(start_date)
    
    if end_date:
        query += ' AND DATE(t.created_at) <= ?'
        params.append(end_date)
    
    if transaction_type:
        query += ' AND t.transaction_type = ?'
        params.append(transaction_type)
    
    if product_id:
        query += ' AND t.product_id = ?'
        params.append(product_id)
    
    # Get total count
    count_query = query.replace('SELECT t.*, p.name as product_name, p.sku, p.category, u.full_name as user_name', 'SELECT COUNT(*)')
    total_count = conn.execute(count_query, params).fetchone()[0]
    
    # Add pagination
    query += ' ORDER BY t.created_at DESC LIMIT ? OFFSET ?'
    limit = Config.ITEMS_PER_PAGE
    offset = (page - 1) * limit
    params.extend([limit, offset])
    
    transactions_result = conn.execute(query, params).fetchall()
    
    # Get filter options
    transaction_types = conn.execute('SELECT DISTINCT transaction_type FROM transactions ORDER BY transaction_type').fetchall()
    products = conn.execute('SELECT id, name, sku FROM products ORDER BY name').fetchall()
    
    conn.close()
    
    # Convert to dictionaries
    transactions_list = [dict(t) for t in transactions_result]
    
    total_pages = (total_count + limit - 1) // limit
    
    return render_template('transactions.html',
                         transactions=transactions_list,
                         transaction_types=transaction_types,
                         products=products,
                         start_date=start_date,
                         end_date=end_date,
                         selected_type=transaction_type,
                         selected_product=product_id,
                         page=page,
                         total_pages=total_pages,
                         total_count=total_count)

# ============ SETTINGS ============
@app.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    """Settings page"""
    user_id = session.get('user_id')
    
    if request.method == 'POST':
        # Get form data
        email = request.form.get('email', '').strip()
        low_stock_alerts = request.form.get('low_stock_alerts') == 'on'
        out_of_stock_alerts = request.form.get('out_of_stock_alerts') == 'on'
        daily_summary = request.form.get('daily_summary') == 'on'
        alert_frequency = request.form.get('alert_frequency', 'immediate')
        theme = request.form.get('theme', 'light')
        items_per_page = request.form.get('items_per_page', '50')
        
        conn = get_db_connection()
        
        try:
            # FIX 1: Check if updated_at column exists
            cursor = conn.cursor()
            
            # Get columns in users table
            cursor.execute("PRAGMA table_info(users)")
            columns = [col[1] for col in cursor.fetchall()]
            
            # Update user email (with or without updated_at)
            if 'updated_at' in columns:
                conn.execute('UPDATE users SET email = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?', 
                           (email, user_id))
            else:
                conn.execute('UPDATE users SET email = ? WHERE id = ?', 
                           (email, user_id))
            
            # FIX 2: Also check other tables for updated_at
            # Update or insert notification settings
            existing_settings = conn.execute(
                'SELECT id FROM notification_settings WHERE user_id = ?', 
                (user_id,)
            ).fetchone()
            
            if existing_settings:
                # Check if notification_settings has updated_at
                cursor.execute("PRAGMA table_info(notification_settings)")
                ns_columns = [col[1] for col in cursor.fetchall()]
                
                if 'updated_at' in ns_columns:
                    conn.execute('''
                        UPDATE notification_settings 
                        SET low_stock_alerts = ?, out_of_stock_alerts = ?, 
                            daily_summary = ?, alert_frequency = ?, updated_at = CURRENT_TIMESTAMP
                        WHERE user_id = ?
                    ''', (low_stock_alerts, out_of_stock_alerts, daily_summary, alert_frequency, user_id))
                else:
                    conn.execute('''
                        UPDATE notification_settings 
                        SET low_stock_alerts = ?, out_of_stock_alerts = ?, 
                            daily_summary = ?, alert_frequency = ?
                        WHERE user_id = ?
                    ''', (low_stock_alerts, out_of_stock_alerts, daily_summary, alert_frequency, user_id))
            else:
                conn.execute('''
                    INSERT INTO notification_settings 
                    (user_id, low_stock_alerts, out_of_stock_alerts, daily_summary, alert_frequency, created_at)
                    VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ''', (user_id, low_stock_alerts, out_of_stock_alerts, daily_summary, alert_frequency))
            
            # Update user preferences
            existing_prefs = conn.execute(
                'SELECT id FROM user_preferences WHERE user_id = ?', 
                (user_id,)
            ).fetchone()
            
            if existing_prefs:
                # Check if user_preferences has updated_at
                cursor.execute("PRAGMA table_info(user_preferences)")
                up_columns = [col[1] for col in cursor.fetchall()]
                
                if 'updated_at' in up_columns:
                    conn.execute('''
                        UPDATE user_preferences 
                        SET theme = ?, items_per_page = ?, updated_at = CURRENT_TIMESTAMP
                        WHERE user_id = ?
                    ''', (theme, items_per_page, user_id))
                else:
                    conn.execute('''
                        UPDATE user_preferences 
                        SET theme = ?, items_per_page = ?
                        WHERE user_id = ?
                    ''', (theme, items_per_page, user_id))
            else:
                conn.execute('''
                    INSERT INTO user_preferences (user_id, theme, items_per_page, created_at)
                    VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                ''', (user_id, theme, items_per_page))
            
            conn.commit()
            flash('Settings saved successfully!', 'success')
            
        except Exception as e:
            conn.rollback()
            flash(f'Error saving settings: {str(e)}', 'danger')
            print(f"DEBUG Error: {e}")  # Add this for debugging
        
        finally:
            conn.close()
        
        return redirect(url_for('settings'))
    
    # GET request - load current settings
    conn = get_db_connection()
    
    try:
        # Get user info
        user = conn.execute('''
            SELECT u.*, 
                   COALESCE(ns.low_stock_alerts, 1) as low_stock_alerts,
                   COALESCE(ns.out_of_stock_alerts, 1) as out_of_stock_alerts,
                   COALESCE(ns.daily_summary, 0) as daily_summary,
                   COALESCE(ns.alert_frequency, 'immediate') as alert_frequency,
                   COALESCE(up.theme, 'light') as theme,
                   COALESCE(up.items_per_page, '50') as items_per_page
            FROM users u
            LEFT JOIN notification_settings ns ON u.id = ns.user_id
            LEFT JOIN user_preferences up ON u.id = up.user_id
            WHERE u.id = ?
        ''', (user_id,)).fetchone()
    except sqlite3.OperationalError as e:
        # Tables might not exist - fallback to basic user query
        print(f"DEBUG Query Error: {e}")
        user = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
        if user:
            # Add default values
            user_dict = dict(user)
            user_dict.update({
                'low_stock_alerts': 1,
                'out_of_stock_alerts': 1,
                'daily_summary': 0,
                'alert_frequency': 'immediate',
                'theme': 'light',
                'items_per_page': '50'
            })
            # Convert back to Row-like object
            from types import SimpleNamespace
            user = SimpleNamespace(**user_dict)
    
    conn.close()
    
    if user:
        return render_template('settings.html', user=dict(user))
    else:
        flash('User not found!', 'danger')
        return redirect(url_for('dashboard'))

# ============ PROFILE ============

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def user_profile():
    """User profile page"""
    user_id = session.get('user_id')
    
    if request.method == 'POST':
        full_name = request.form.get('full_name')
        email = request.form.get('email')
        phone = request.form.get('phone')
        
        # Password change if provided
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        
        conn = get_db_connection()
        
        # Update basic info
        conn.execute('''
            UPDATE users 
            SET full_name = ?, email = ?, phone = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (full_name, email, phone, user_id))
        
        # Handle password change
        if current_password and new_password and confirm_password:
            if new_password != confirm_password:
                flash('New passwords do not match!', 'danger')
                return redirect(url_for('user_profile'))
            
            # Verify current password
            hashed_current = hashlib.sha256(current_password.encode()).hexdigest()
            user = conn.execute('SELECT password FROM users WHERE id = ?', (user_id,)).fetchone()
            
            if user['password'] == hashed_current:
                hashed_new = hashlib.sha256(new_password.encode()).hexdigest()
                conn.execute('UPDATE users SET password = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?', (hashed_new, user_id))
                flash('Password changed successfully!', 'success')
            else:
                flash('Current password is incorrect!', 'danger')
        
        conn.commit()
        conn.close()
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('user_profile'))
    
    # GET request - load user data
    conn = get_db_connection()
    user = conn.execute('''
        SELECT id, username, email, full_name, phone, role, created_at
        FROM users 
        WHERE id = ?
    ''', (user_id,)).fetchone()
    conn.close()
    
    return render_template('profile.html', user=dict(user))

# ============ ALERT MANAGEMENT ROUTES ============

try:
    from alerts import alert_system
except ImportError:
    # Create a dummy alert system if not available
    class DummyAlertSystem:
        def send_test_email(self, email):
            return True
        
        def run_daily_check(self):
            return True
    
    alert_system = DummyAlertSystem()

@app.route('/alerts')
@login_required
def view_alerts():
    """View all alerts"""
    show_resolved = request.args.get('resolved', 'false').lower() == 'true'
    severity_filter = request.args.get('severity', '')
    
    conn = get_db_connection()
    
    query = '''
        SELECT a.*, p.name as product_name, p.sku, p.category,
               u.full_name as resolved_by_name
        FROM alerts a
        LEFT JOIN products p ON a.product_id = p.id
        LEFT JOIN users u ON a.resolved_by = u.id
        WHERE 1=1
    '''
    
    params = []
    
    if not show_resolved:
        query += ' AND a.is_read = 0'
    
    if severity_filter:
        query += ' AND a.severity = ?'
        params.append(severity_filter)
    
    query += ' ORDER BY a.created_at DESC'
    
    alerts = conn.execute(query, params).fetchall()
    
    # Get alert statistics
    stats = conn.execute('''
        SELECT 
            COUNT(*) as total_alerts,
            SUM(CASE WHEN is_read = 0 THEN 1 ELSE 0 END) as unread_alerts,
            SUM(CASE WHEN severity = 'critical' AND is_read = 0 THEN 1 ELSE 0 END) as critical_alerts,
            SUM(CASE WHEN severity = 'warning' AND is_read = 0 THEN 1 ELSE 0 END) as warning_alerts
        FROM alerts
    ''').fetchone()
    
    conn.close()
    
    alerts_list = [dict(alert) for alert in alerts]
    
    return render_template('alerts/view_alerts.html',
                         alerts=alerts_list,
                         stats=dict(stats),
                         show_resolved=show_resolved,
                         severity_filter=severity_filter)

@app.route('/alerts/<int:alert_id>/read', methods=['POST'])
@login_required
def mark_alert_read(alert_id):
    """Mark an alert as read"""
    resolution_notes = request.form.get('resolution_notes', '')
    
    conn = get_db_connection()
    
    conn.execute('''
        UPDATE alerts 
        SET is_read = 1, 
            resolved_at = CURRENT_TIMESTAMP,
            resolved_by = ?,
            resolution_notes = ?
        WHERE id = ?
    ''', (session['user_id'], resolution_notes, alert_id))
    
    conn.commit()
    conn.close()
    
    flash('Alert marked as resolved!', 'success')
    return redirect(url_for('view_alerts'))

@app.route('/alerts/mark-all-read', methods=['POST'])
@login_required
def mark_all_alerts_read():
    """Mark all alerts as read"""
    conn = get_db_connection()
    
    conn.execute('''
        UPDATE alerts 
        SET is_read = 1, 
            resolved_at = CURRENT_TIMESTAMP,
            resolved_by = ?
        WHERE is_read = 0
    ''', (session['user_id'],))
    
    conn.commit()
    conn.close()
    
    flash('All alerts marked as resolved!', 'success')
    return redirect(url_for('view_alerts'))

@app.route('/alerts/test-email', methods=['POST'])
@admin_required
def test_email_alert():
    """Send a test email alert"""
    email = request.form.get('email', '')
    
    if not email:
        flash('Please enter an email address', 'danger')
        return redirect(url_for('notification_settings_page'))
    
    try:
        success = alert_system.send_test_email(email)
        if success:
            flash('Test email sent successfully!', 'success')
        else:
            flash('Failed to send test email. Check email configuration.', 'danger')
    except Exception as e:
        flash(f'Error sending test email: {str(e)}', 'danger')
    
    return redirect(url_for('notification_settings_page'))

@app.route('/alerts/run-check', methods=['POST'])
@admin_required
def run_alert_check():
    """Run immediate alert check"""
    try:
        alert_system.run_daily_check()
        flash('Alert check completed successfully!', 'success')
    except Exception as e:
        flash(f'Error running alert check: {str(e)}', 'danger')
    
    return redirect(url_for('view_alerts'))

# ============ NEW FIXED ROUTES ============

@app.route('/test-login/<username>/<password>')
def test_login_credentials(username, password):
    """Test login credentials directly"""
    import hashlib
    
    conn = get_db_connection()
    
    # Hash the provided password
    hashed_password = hashlib.sha256(password.encode()).hexdigest()
    
    # Try to find user
    user = conn.execute('''
        SELECT id, username, role, is_active, password, full_name, email
        FROM users 
        WHERE username = ? 
    ''', (username,)).fetchone()
    
    conn.close()
    
    if not user:
        return f"""
        <html>
        <head><title>Login Test Failed</title></head>
        <body style="padding: 20px; font-family: Arial;">
            <h1>❌ User '{username}' not found</h1>
            <p>User does not exist in the database.</p>
            <a href="/">Go Home</a>
        </body>
        </html>
        """
    
    # Convert to dict
    user_dict = dict(user)
    stored_hash = user_dict['password']
    
    # Create HTML response
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Login Test for {username}</title>
        <style>
            body {{ padding: 20px; font-family: Arial; }}
            .card {{ border: 1px solid #ddd; padding: 20px; margin: 20px 0; border-radius: 5px; }}
            .success {{ color: green; font-weight: bold; }}
            .error {{ color: red; font-weight: bold; }}
            .test-result {{ padding: 10px; margin: 5px 0; background: #f5f5f5; }}
        </style>
    </head>
    <body>
        <h1>🔐 Login Test for <code>{username}</code></h1>
        
        <div class="card">
            <h3>📋 User Information:</h3>
            <p><strong>ID:</strong> {user_dict['id']}</p>
            <p><strong>Username:</strong> {user_dict['username']}</p>
            <p><strong>Full Name:</strong> {user_dict.get('full_name', 'Not set')}</p>
            <p><strong>Email:</strong> {user_dict.get('email', 'Not set')}</p>
            <p><strong>Role:</strong> {user_dict['role']}</p>
            <p><strong>Active:</strong> {'✅ Yes' if user_dict.get('is_active', 1) == 1 else '❌ No'}</p>
            <p><strong>Stored Password Hash:</strong> <code>{stored_hash[:30]}...</code></p>
            <p><strong>Test Password Hash:</strong> <code>{hashed_password[:30]}...</code></p>
            <p><strong>Password Match:</strong> 
                <span class="{'success' if stored_hash == hashed_password else 'error'}">
                    {'✅ YES' if stored_hash == hashed_password else '❌ NO'}
                </span>
            </p>
        </div>
        
        <div class="card">
            <h3>🔑 Try These Password Patterns:</h3>
    """
    
    # Test common patterns
    test_patterns = [
        username[:4].lower() + "123",
        username[:4] + "123",
        username + "123",
        "password123",
        username,
        username.lower(),
        username[:3].lower() + "123",
        username[:5].lower() + "123"
    ]
    
    # Remove duplicates
    test_patterns = list(dict.fromkeys(test_patterns))
    
    for pattern in test_patterns:
        test_hash = hashlib.sha256(pattern.encode()).hexdigest()
        matches = test_hash == stored_hash
        status = "✅ MATCH" if matches else "❌"
        html += f'<div class="test-result"><code>{pattern}</code>: {status}</div>'
    
    html += f"""
        </div>
        
        <div class="card">
            <h3>🚀 Quick Actions:</h3>
            <p>
                <a href="/reset-password/{username}">Reset Password for {username}</a><br>
                <a href="/reset-all-passwords">Reset All Passwords</a><br>
                <a href="/login">Go to Login Page</a>
            </p>
        </div>
        
        <h3>📝 Login Instructions:</h3>
        <p>If you found a matching password above, use:</p>
        <ul>
            <li><strong>Username:</strong> {username}</li>
            <li><strong>Password:</strong> (the one that showed ✅ MATCH)</li>
            <li><strong>Role:</strong> {user_dict['role']}</li>
        </ul>
    </body>
    </html>
    """
    
    return html

@app.route('/reset-password/<username>')
def reset_password(username):
    """Reset password for a specific user"""
    import hashlib
    from datetime import datetime
    
    conn = get_db_connection()
    
    # Check if user exists
    user = conn.execute('SELECT id, username FROM users WHERE username = ?', (username,)).fetchone()
    
    if not user:
        conn.close()
        return f"""
        <html>
        <body style="padding: 20px;">
            <h1>❌ User not found</h1>
            <p>User '{username}' does not exist.</p>
            <a href="/">Go Home</a>
        </body>
        </html>
        """
    
    # Generate new password: first 4 letters + "123"
    clean_username = username.lower().replace(' ', '_').replace('.', '_')
    if len(clean_username) >= 4:
        new_password = clean_username[:4] + "123"
    else:
        new_password = clean_username + "123"
    
    hashed_password = hashlib.sha256(new_password.encode()).hexdigest()
    
    # Update password and ensure user is active
    conn.execute('''
        UPDATE users 
        SET password = ?, is_active = 1, updated_at = ?
        WHERE username = ?
    ''', (hashed_password, datetime.now(), username))
    
    conn.commit()
    conn.close()
    
    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Password Reset - {username}</title>
        <style>
            body {{ padding: 20px; font-family: Arial; }}
            .success {{ color: green; font-size: 24px; }}
            .credentials {{ background: #f0f8ff; padding: 15px; border-radius: 5px; }}
        </style>
    </head>
    <body>
        <h1>✅ Password Reset Successful</h1>
        
        <div class="credentials">
            <h3>New Login Credentials:</h3>
            <p><strong>Username:</strong> <code>{username}</code></p>
            <p><strong>Password:</strong> <code>{new_password}</code></p>
            <p><strong>Role:</strong> Check user's role in database (usually 'employee')</p>
        </div>
        
        <div style="margin-top: 20px;">
            <a href="/test-login/{username}/{new_password}" class="button">
                Test These Credentials
            </a> |
            <a href="/login">Go to Login Page</a> |
            <a href="/">Go Home</a>
        </div>
        
        <div style="margin-top: 30px; font-size: 14px; color: #666;">
            <p><strong>Note:</strong> Password is first 4 letters of username + "123"</p>
            <p>Example: Username "john.doe" → Password "john123"</p>
        </div>
    </body>
    </html>
    """

@app.route('/reset-all-passwords')
def reset_all_passwords():
    """Reset all employee passwords"""
    import hashlib
    from datetime import datetime
    
    conn = get_db_connection()
    
    # Get all employees
    cursor = conn.cursor()
    cursor.execute("SELECT username FROM users WHERE role = 'employee'")
    employees = cursor.fetchall()
    
    results = []
    for (username,) in employees:
        # Clean username
        clean_username = username.lower().replace(' ', '_').replace('.', '_')
        
        # Generate password: first 4 letters + "123"
        if len(clean_username) >= 4:
            password = clean_username[:4] + "123"
        else:
            password = clean_username + "123"
        
        hashed = hashlib.sha256(password.encode()).hexdigest()
        
        # Update password
        cursor.execute('''
            UPDATE users 
            SET password = ?, is_active = 1, updated_at = ?
            WHERE username = ?
        ''', (hashed, datetime.now(), username))
        
        results.append(f"{username}: {password}")
    
    conn.commit()
    conn.close()
    
    html = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>All Passwords Reset</title>
        <style>
            body { padding: 20px; font-family: Arial; }
            .user { padding: 5px; border-bottom: 1px solid #eee; }
            .password { font-family: monospace; color: green; }
        </style>
    </head>
    <body>
        <h1>✅ All Employee Passwords Reset</h1>
        <p>Passwords have been reset to: <strong>first 4 letters of username + "123"</strong></p>
        
        <div style="margin: 20px 0;">
    """
    
    for i, result in enumerate(results, 1):
        username, password = result.split(": ")
        html += f"""
        <div class="user">
            {i}. <strong>{username}</strong> → 
            <span class="password">{password}</span> |
            <a href="/test-login/{username}/{password}">Test</a>
        </div>
        """
    
    html += """
        </div>
        
        <div>
            <a href="/login">Go to Login Page</a> |
            <a href="/">Go Home</a>
        </div>
    </body>
    </html>
    """
    
    return html

@app.route('/test-login-page')
def test_login_page():
    return render_template('test_login.html')

@app.route('/debug/db-structure')
@login_required
def debug_db_structure():
    """Debug database structure"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    html = "<h1>Database Structure</h1>"
    
    # Get all tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    
    for (table_name,) in tables:
        html += f"<h2>Table: {table_name}</h2>"
        cursor.execute(f"PRAGMA table_info({table_name})")
        columns = cursor.fetchall()
        
        html += "<table border='1'><tr><th>ID</th><th>Name</th><th>Type</th><th>Not Null</th><th>Default</th><th>PK</th></tr>"
        for col in columns:
            html += f"<tr><td>{col[0]}</td><td><strong>{col[1]}</strong></td><td>{col[2]}</td><td>{col[3]}</td><td>{col[4]}</td><td>{col[5]}</td></tr>"
        html += "</table>"
    
    conn.close()
    return html

# ============ UTILITY ROUTES ============

@app.route('/check-products')
def check_products():
    """Debug route to check product data"""
    conn = get_db_connection()
    
    # Check all columns in products table
    cursor = conn.cursor()
    cursor.execute("PRAGMA table_info(products)")
    columns = cursor.fetchall()
    
    # Get product data
    cursor.execute('''
        SELECT name, current_stock, min_stock_threshold, unit_price, 
               (current_stock * COALESCE(unit_price, 0)) as value,
               CASE 
                   WHEN current_stock = 0 THEN '❌ OUT OF STOCK'
                   WHEN current_stock <= min_stock_threshold THEN '⚠️ LOW STOCK'
                   ELSE '✅ OK'
               END as status
        FROM products
    ''')
    products = cursor.fetchall()
    
    conn.close()
    
    # Generate HTML response
    html = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Product Data Check</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 20px; }
            table { border-collapse: collapse; width: 100%; margin: 20px 0; }
            th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
            th { background-color: #f2f2f2; }
            .ok { color: green; }
            .low { color: orange; font-weight: bold; }
            .out { color: red; font-weight: bold; }
        </style>
    </head>
    <body>
        <h1>📊 Products Database Check</h1>
    """
    
    # Show columns
    html += "<h2>📋 Table Columns:</h2>"
    html += "<table><tr><th>ID</th><th>Name</th><th>Type</th><th>Not Null</th><th>Default Value</th><th>Primary Key</th></tr>"
    for col in columns:
        html += f"<tr><td>{col[0]}</td><td><strong>{col[1]}</strong></td><td>{col[2]}</td><td>{col[3]}</td><td>{col[4]}</td><td>{col[5]}</td></tr>"
    html += "</table>"
    
    # Show products
    html += "<h2>📦 Products Data:</h2>"
    html += "<table><tr><th>Product Name</th><th>Stock</th><th>Min Threshold</th><th>Unit Price</th><th>Value</th><th>Status</th></tr>"
    
    total_value = 0
    low_stock_count = 0
    out_of_stock_count = 0
    
    for prod in products:
        name, stock, min_threshold, unit_price, value, status = prod
        total_value += value if value else 0
        
        if 'OUT OF STOCK' in status:
            out_of_stock_count += 1
            status_class = "out"
        elif 'LOW STOCK' in status:
            low_stock_count += 1
            status_class = "low"
        else:
            status_class = "ok"
        
        html += f"""
        <tr>
            <td>{name}</td>
            <td>{stock}</td>
            <td>{min_threshold}</td>
            <td>${unit_price if unit_price else '0.00'}</td>
            <td>${value if value else '0.00'}</td>
            <td class="{status_class}">{status}</td>
        </tr>
        """
    
    html += "</table>"
    
    # Summary
    html += f"""
    <h2>📈 Summary:</h2>
    <ul>
        <li>Total Products: {len(products)}</li>
        <li>Low Stock Items: {low_stock_count}</li>
        <li>Out of Stock Items: {out_of_stock_count}</li>
        <li>Total Stock Value: ${total_value:.2f}</li>
    </ul>
    """
    
    html += "</body></html>"
    return html

@app.route('/test-columns')
def test_columns():
    """Debug route to test database columns"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check what columns exist
    cursor.execute("PRAGMA table_info(products)")
    columns = cursor.fetchall()
    
    html = "<h1>Products Table Columns</h1><ul>"
    for col in columns:
        html += f"<li><strong>{col[1]}</strong> ({col[2]})</li>"
    html += "</ul>"
    
    # Check a sample product
    cursor.execute("SELECT * FROM products LIMIT 1")
    sample = cursor.fetchone()
    
    if sample:
        html += f"<h2>Sample Product (all columns):</h2>"
        cursor.execute("SELECT * FROM products LIMIT 1")
        col_names = [description[0] for description in cursor.description]
        html += "<table border='1'><tr>"
        for name in col_names:
            html += f"<th>{name}</th>"
        html += "</tr><tr>"
        for value in sample:
            html += f"<td>{value}</td>"
        html += "</tr></table>"
    
    conn.close()
    return html

# ============ EMAIL NOTIFICATION ROUTES (CORRECTED) ============

@app.route('/notifications/send-test-email', methods=['POST'])
@admin_required
def send_test_email_from_web():
    """Send a test email from web interface"""
    email = request.form.get('email', '')
    
    if not email:
        flash('Please enter an email address', 'danger')
        return redirect(url_for('notification_settings_page'))
    
    try:
        success = email_notifier.send_test_email(email)
        if success:
            flash('✅ Test email sent successfully!', 'success')
        else:
            flash('❌ Failed to send test email', 'danger')
    except Exception as e:
        flash(f'❌ Error: {str(e)}', 'danger')
    
    return redirect(url_for('notification_settings_page'))

@app.route('/notifications/check-low-stock', methods=['POST'])
@admin_required
def check_low_stock_from_web():
    """Manually trigger low stock check from web"""
    try:
        from alerts import alert_system
        alert_count = alert_system.check_low_stock()
        flash(f'✅ Low stock check completed. Found {alert_count} items.', 'success')
    except Exception as e:
        flash(f'❌ Error: {str(e)}', 'danger')
    
    return redirect(url_for('notification_settings_page'))

@app.route('/notifications/send-daily-summary', methods=['POST'])
@admin_required
def send_daily_summary_from_web():
    """Manually send daily summary from web"""
    try:
        from alerts import alert_system
        alert_system.send_daily_summary()
        flash('✅ Daily summary sent!', 'success')
    except Exception as e:
        flash(f'❌ Error: {str(e)}', 'danger')
    
    return redirect(url_for('notification_settings_page'))

@app.route('/settings/notifications', methods=['GET', 'POST'])
@login_required
def notification_settings_page():
    """Notification settings page - RENAMED to avoid conflict"""
    test_success = session.pop('test_success', None)
    
    if request.method == 'POST':
        # Save notification settings
        low_stock_alerts = request.form.get('low_stock_alerts') == 'on'
        out_of_stock_alerts = request.form.get('out_of_stock_alerts') == 'on'
        daily_summary = request.form.get('daily_summary') == 'on'
        alert_frequency = request.form.get('alert_frequency', 'immediate')
        
        conn = get_db_connection()
        
        try:
            # Check if notification_settings table exists
            conn.execute('''
                CREATE TABLE IF NOT EXISTS notification_settings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    low_stock_alerts BOOLEAN DEFAULT 1,
                    out_of_stock_alerts BOOLEAN DEFAULT 1,
                    daily_summary BOOLEAN DEFAULT 0,
                    alert_frequency TEXT DEFAULT 'immediate',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            ''')
            
            # Update or insert settings
            existing = conn.execute('SELECT id FROM notification_settings WHERE user_id = ?', 
                                  (session['user_id'],)).fetchone()
            
            if existing:
                conn.execute('''
                    UPDATE notification_settings 
                    SET low_stock_alerts = ?, out_of_stock_alerts = ?, 
                        daily_summary = ?, alert_frequency = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE user_id = ?
                ''', (low_stock_alerts, out_of_stock_alerts, daily_summary, alert_frequency, session['user_id']))
            else:
                conn.execute('''
                    INSERT INTO notification_settings 
                    (user_id, low_stock_alerts, out_of_stock_alerts, daily_summary, alert_frequency)
                    VALUES (?, ?, ?, ?, ?)
                ''', (session['user_id'], low_stock_alerts, out_of_stock_alerts, daily_summary, alert_frequency))
            
            conn.commit()
            flash('Notification settings saved successfully!', 'success')
            
        except Exception as e:
            conn.rollback()
            flash(f'Error saving settings: {str(e)}', 'danger')
        
        finally:
            conn.close()
        
        return redirect(url_for('notification_settings_page'))
    
    # GET request - load settings
    conn = get_db_connection()
    
    # Check if table exists
    try:
        settings = conn.execute('''
            SELECT * FROM notification_settings WHERE user_id = ?
        ''', (session['user_id'],)).fetchone()
    except:
        # Table doesn't exist or error
        settings = None
    
    # Get user email
    user = conn.execute('SELECT email FROM users WHERE id = ?', (session['user_id'],)).fetchone()
    user_email = user['email'] if user else ''
    
    conn.close()
    
    # Default settings if none exist
    if not settings:
        settings = {
            'low_stock_alerts': True,
            'out_of_stock_alerts': True,
            'daily_summary': False,
            'alert_frequency': 'immediate'
        }
    else:
        settings = dict(settings)
    
    return render_template('settings/notification_settings_fixed.html', 
                     settings=settings,
                     user_email=user_email,
                     config=app.config,
                     test_success=test_success)

# ============ FIXED: REMOVED DUPLICATE ROUTES ============

# REMOVED: Duplicate route for /notifications/send-daily-summary
# REMOVED: Duplicate route for /settings/notifications (redirect)

# ============ ERROR HANDLERS ============

@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_server_error(e):
    return render_template('500.html'), 500

# ============ STATIC FILE CACHING ============

@app.route('/static/<path:filename>')
def static_files(filename):
    """Serve static files with caching"""
    response = send_from_directory('static', filename)
    
    # Add cache headers for static files
    if filename.endswith(('.css', '.js', '.png', '.jpg', '.jpeg', '.gif', '.ico', '.svg', '.woff', '.woff2')):
        response.headers['Cache-Control'] = 'public, max-age=31536000'  # 1 year
        response.headers['Expires'] = (datetime.now() + timedelta(days=365)).strftime('%a, %d %b %Y %H:%M:%S GMT')
    
    return response

# ============ MAIN ENTRY POINT ============

if __name__ == '__main__':
    # Ensure upload folder exists
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    
    # Create database if it doesn't exist
    try:
        from init_db import init_database
        init_database()
    except ImportError as e:
        logger.warning(f"Could not import init_db: {e}")
        logger.info("Please run init_db.py separately to initialize the database")
    
    # Check if running in production
    is_production = os.environ.get('FLASK_ENV') == 'production'
    
    # Run the app
    app.run(
        debug=not is_production,  # Auto-disable debug in production
        host=os.environ.get('FLASK_HOST', '0.0.0.0'),
        port=int(os.environ.get('FLASK_PORT', 5000)),
        threaded=True  # Better performance for multiple requests
    )