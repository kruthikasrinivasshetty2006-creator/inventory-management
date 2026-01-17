from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
import sqlite3
import logging
from datetime import datetime
import hashlib

# Create Blueprint for API
api_bp = Blueprint('api', __name__)

# Setup logging
logger = logging.getLogger(__name__)

def get_db_connection():
    """Database connection helper"""
    conn = sqlite3.connect('inventory.db')  # Make sure this matches your app.py database
    conn.row_factory = sqlite3.Row
    return conn

# ============ PRODUCT API ENDPOINTS ============

@api_bp.route('/api/products', methods=['GET'])
@jwt_required()
def get_products():
    """Get all products with pagination and filtering"""
    try:
        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 20, type=int)
        search = request.args.get('search', '')
        category = request.args.get('category', '')
        stock_filter = request.args.get('stock', '')
        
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
        total = conn.execute(count_query, params).fetchone()[0]
        
        # Add pagination
        query += ' ORDER BY name LIMIT ? OFFSET ?'
        offset = (page - 1) * limit
        params.extend([limit, offset])
        
        products = conn.execute(query, params).fetchall()
        conn.close()
        
        return jsonify({
            'success': True,
            'products': [dict(product) for product in products],
            'total': total,
            'page': page,
            'total_pages': (total + limit - 1) // limit
        })
        
    except Exception as e:
        logger.error(f"Error fetching products: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to fetch products'}), 500

@api_bp.route('/api/products/<int:product_id>', methods=['GET'])
@jwt_required()
def get_product(product_id):
    """Get single product by ID"""
    try:
        conn = get_db_connection()
        product = conn.execute('SELECT * FROM products WHERE id = ?', (product_id,)).fetchone()
        conn.close()
        
        if product:
            return jsonify({'success': True, 'product': dict(product)})
        else:
            return jsonify({'success': False, 'error': 'Product not found'}), 404
            
    except Exception as e:
        logger.error(f"Error fetching product {product_id}: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to fetch product'}), 500

@api_bp.route('/api/products', methods=['POST'])
@jwt_required()
def create_product():
    """Create new product"""
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['sku', 'name', 'category', 'unit_price']
        for field in required_fields:
            if field not in data or not data[field]:
                return jsonify({'success': False, 'error': f'Missing required field: {field}'}), 400
        
        # Parse numeric fields
        try:
            unit_price = float(data['unit_price'])
            current_stock = int(data.get('current_stock', 0))
            min_stock_threshold = int(data.get('min_stock_threshold', 10))
            max_stock_threshold = int(data.get('max_stock_threshold', 100))
        except ValueError:
            return jsonify({'success': False, 'error': 'Invalid numeric values'}), 400
        
        # Validate values
        if unit_price <= 0:
            return jsonify({'success': False, 'error': 'Unit price must be greater than 0'}), 400
        
        if min_stock_threshold <= 0:
            return jsonify({'success': False, 'error': 'Minimum stock threshold must be greater than 0'}), 400
        
        if max_stock_threshold <= min_stock_threshold:
            return jsonify({'success': False, 'error': 'Maximum stock must be greater than minimum stock threshold'}), 400
        
        conn = get_db_connection()
        
        # Check if SKU already exists
        existing = conn.execute('SELECT id FROM products WHERE sku = ?', (data['sku'],)).fetchone()
        if existing:
            conn.close()
            return jsonify({'success': False, 'error': f'Product with SKU "{data["sku"]}" already exists'}), 400
        
        # Insert new product
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO products 
            (sku, name, category, description, supplier, unit_price, 
             current_stock, min_stock_threshold, max_stock_threshold, location)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            data['sku'],
            data['name'],
            data['category'],
            data.get('description', ''),
            data.get('supplier', ''),
            unit_price,
            current_stock,
            min_stock_threshold,
            max_stock_threshold,
            data.get('location', '')
        ))
        
        product_id = cursor.lastrowid
        
        # If initial stock > 0, create a purchase transaction
        if current_stock > 0:
            total_amount = current_stock * unit_price
            current_user = get_jwt_identity()
            cursor.execute('''
                INSERT INTO transactions 
                (product_id, transaction_type, quantity, unit_price, total_amount, user_id, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                product_id,
                'purchase',
                current_stock,
                unit_price,
                total_amount,
                current_user,
                f'Initial stock for new product {data["name"]}'
            ))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True, 
            'message': 'Product created successfully',
            'product_id': product_id
        }), 201
        
    except Exception as e:
        logger.error(f"Error creating product: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to create product'}), 500

@api_bp.route('/api/products/<int:product_id>', methods=['PUT'])
@jwt_required()
def update_product(product_id):
    """Update existing product"""
    try:
        data = request.get_json()
        
        conn = get_db_connection()
        
        # Check if product exists
        product = conn.execute('SELECT * FROM products WHERE id = ?', (product_id,)).fetchone()
        if not product:
            conn.close()
            return jsonify({'success': False, 'error': 'Product not found'}), 404
        
        # Check if SKU is being changed and if new SKU already exists
        if 'sku' in data and data['sku'] != product['sku']:
            existing = conn.execute('SELECT id FROM products WHERE sku = ? AND id != ?', 
                                  (data['sku'], product_id)).fetchone()
            if existing:
                conn.close()
                return jsonify({'success': False, 'error': f'Product with SKU "{data["sku"]}" already exists'}), 400
        
        # Build update query
        update_fields = []
        params = []
        
        field_mapping = {
            'sku': 'sku',
            'name': 'name',
            'category': 'category',
            'description': 'description',
            'supplier': 'supplier',
            'unit_price': 'unit_price',
            'current_stock': 'current_stock',
            'min_stock_threshold': 'min_stock_threshold',
            'max_stock_threshold': 'max_stock_threshold',
            'location': 'location'
        }
        
        for json_field, db_field in field_mapping.items():
            if json_field in data:
                update_fields.append(f'{db_field} = ?')
                params.append(data[json_field])
        
        if not update_fields:
            conn.close()
            return jsonify({'success': False, 'error': 'No fields to update'}), 400
        
        # Add updated_at timestamp
        update_fields.append('updated_at = CURRENT_TIMESTAMP')
        
        # Add product_id to params
        params.append(product_id)
        
        # Execute update
        query = f'UPDATE products SET {", ".join(update_fields)} WHERE id = ?'
        conn.execute(query, params)
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Product updated successfully'})
        
    except Exception as e:
        logger.error(f"Error updating product {product_id}: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to update product'}), 500

@api_bp.route('/api/products/<int:product_id>', methods=['DELETE'])
@jwt_required()
def delete_product(product_id):
    """Delete product"""
    try:
        conn = get_db_connection()
        
        # Check if product exists
        product = conn.execute('SELECT * FROM products WHERE id = ?', (product_id,)).fetchone()
        if not product:
            conn.close()
            return jsonify({'success': False, 'error': 'Product not found'}), 404
        
        # Check if product has transactions
        transactions = conn.execute('SELECT COUNT(*) FROM transactions WHERE product_id = ?', 
                                  (product_id,)).fetchone()[0]
        
        if transactions > 0:
            # Soft delete (set inactive flag if you have one, or just don't delete)
            # For now, we'll just return error
            conn.close()
            return jsonify({
                'success': False, 
                'error': 'Cannot delete product with transaction history'
            }), 400
        
        # Delete product
        conn.execute('DELETE FROM products WHERE id = ?', (product_id,))
        
        # Delete associated alerts
        conn.execute('DELETE FROM alerts WHERE product_id = ?', (product_id,))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Product deleted successfully'})
        
    except Exception as e:
        logger.error(f"Error deleting product {product_id}: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to delete product'}), 500
@api_bp.route('/api/products/<int:product_id>/stock', methods=['POST'])
@jwt_required()
def update_stock(product_id):

    """Update product stock (purchase/sale/adjustment)"""
    try:
        data = request.get_json()
        
        # Validate required fields
        if 'transaction_type' not in data or data['transaction_type'] not in ['purchase', 'sale', 'adjustment']:
            return jsonify({'success': False, 'error': 'Invalid transaction type'}), 400
        
        if 'quantity' not in data or int(data['quantity']) <= 0:
            return jsonify({'success': False, 'error': 'Quantity must be greater than 0'}), 400
        
        transaction_type = data['transaction_type']
        quantity = int(data['quantity'])
        unit_price = float(data.get('unit_price', 0))
        notes = data.get('notes', '')
        
        conn = get_db_connection()
        
        # Get product
        product = conn.execute('SELECT * FROM products WHERE id = ?', (product_id,)).fetchone()
        if not product:
            conn.close()
            return jsonify({'success': False, 'error': 'Product not found'}), 404
        
        # Use provided unit price or product's current price
        if unit_price <= 0:
            unit_price = product['unit_price']
        
        # Calculate new stock
        current_stock = product['current_stock']
        if transaction_type == 'purchase':
            new_stock = current_stock + quantity
        elif transaction_type == 'sale':
            if current_stock < quantity:
                conn.close()
                return jsonify({'success': False, 'error': 'Insufficient stock'}), 400
            new_stock = current_stock - quantity
        else:  # adjustment
            new_stock = quantity  # Set to exact quantity for adjustment
        
        # Update product stock
        conn.execute('UPDATE products SET current_stock = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?', 
                    (new_stock, product_id))
        
        # Log transaction
        total_amount = quantity * unit_price
        current_user = get_jwt_identity()
        conn.execute('''
            INSERT INTO transactions 
            (product_id, transaction_type, quantity, unit_price, total_amount, user_id, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (product_id, transaction_type, quantity, unit_price, total_amount, current_user, notes))
        
        # Check for low stock alert
        if new_stock <= product['min_stock_threshold']:
            alert_type = 'low_stock'
            severity = 'critical' if new_stock == 0 else 'warning'
            message = f'Low stock alert: {product["name"]} has {new_stock} units left'
            
            # Check if alert already exists
            existing = conn.execute('''
                SELECT id FROM alerts 
                WHERE product_id = ? AND alert_type = ? AND is_read = 0
            ''', (product_id, alert_type)).fetchone()
            
            if not existing:
                conn.execute('''
                    INSERT INTO alerts (product_id, alert_type, message, severity)
                    VALUES (?, ?, ?, ?)
                ''', (product_id, alert_type, message, severity))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'message': f'Stock updated successfully. New stock: {new_stock}',
            'new_stock': new_stock
        })
        
    except Exception as e:
        logger.error(f"Error updating stock for product {product_id}: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to update stock'}), 500

# ============ CATEGORY API ENDPOINTS ============

@api_bp.route('/api/categories', methods=['GET'])
@jwt_required()
def get_categories():
    """Get all product categories"""
    try:
        conn = get_db_connection()
        categories = conn.execute('SELECT DISTINCT category FROM products ORDER BY category').fetchall()
        conn.close()
        
        category_list = [cat['category'] for cat in categories if cat['category']]
        return jsonify({'success': True, 'categories': category_list})
        
    except Exception as e:
        logger.error(f"Error fetching categories: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to fetch categories'}), 500

# ============ TRANSACTION API ENDPOINTS ============

@api_bp.route('/api/transactions', methods=['GET'])
@jwt_required()
def get_transactions():
    """Get all transactions with filtering"""
    try:
        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 50, type=int)
        start_date = request.args.get('start_date', '')
        end_date = request.args.get('end_date', '')
        transaction_type = request.args.get('type', '')
        product_id = request.args.get('product_id', '')
        
        conn = get_db_connection()
        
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
        count_query = query.replace('SELECT t.*, p.name as product_name, p.sku, p.category, u.full_name as user_name', 
                                   'SELECT COUNT(*)')
        total = conn.execute(count_query, params).fetchone()[0]
        
        # Add pagination
        query += ' ORDER BY t.created_at DESC LIMIT ? OFFSET ?'
        offset = (page - 1) * limit
        params.extend([limit, offset])
        
        transactions = conn.execute(query, params).fetchall()
        conn.close()
        
        return jsonify({
            'success': True,
            'transactions': [dict(t) for t in transactions],
            'total': total,
            'page': page,
            'total_pages': (total + limit - 1) // limit
        })
        
    except Exception as e:
        logger.error(f"Error fetching transactions: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to fetch transactions'}), 500

# ============ ALERT API ENDPOINTS ============

@api_bp.route('/api/alerts', methods=['GET'])
@jwt_required()
def get_alerts():
    """Get all alerts with filtering"""
    try:
        show_resolved = request.args.get('resolved', 'false').lower() == 'true'
        severity = request.args.get('severity', '')
        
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
        
        if severity:
            query += ' AND a.severity = ?'
            params.append(severity)
        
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
        
        return jsonify({
            'success': True,
            'alerts': [dict(alert) for alert in alerts],
            'stats': dict(stats)
        })
        
    except Exception as e:
        logger.error(f"Error fetching alerts: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to fetch alerts'}), 500

@api_bp.route('/api/alerts/<int:alert_id>/read', methods=['POST'])
@jwt_required()
def mark_alert_read(alert_id):
    """Mark alert as read"""
    try:
        data = request.get_json()
        resolution_notes = data.get('resolution_notes', '')
        current_user = get_jwt_identity()
        
        conn = get_db_connection()
        
        conn.execute('''
            UPDATE alerts 
            SET is_read = 1, 
                resolved_at = CURRENT_TIMESTAMP,
                resolved_by = ?,
                resolution_notes = ?
            WHERE id = ?
        ''', (current_user, resolution_notes, alert_id))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Alert marked as read'})
        
    except Exception as e:
        logger.error(f"Error marking alert {alert_id} as read: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to mark alert as read'}), 500

# ============ DASHBOARD STATS API ============

@api_bp.route('/api/dashboard/stats', methods=['GET'])
@jwt_required()
def get_dashboard_stats():
    """Get dashboard statistics"""
    try:
        conn = get_db_connection()
        
        # Get dashboard statistics
        stats = conn.execute('''
            SELECT 
                COUNT(*) as total_products,
                SUM(CASE WHEN current_stock <= min_stock_threshold THEN 1 ELSE 0 END) as low_stock_items,
                SUM(current_stock * unit_price) as total_stock_value,
                (SELECT COUNT(*) FROM users WHERE role = 'employee' AND is_active = 1) as total_employees,
                (SELECT COUNT(*) FROM transactions WHERE DATE(created_at) = DATE('now')) as today_transactions,
                (SELECT SUM(total_amount) FROM transactions WHERE transaction_type = 'sale' AND DATE(created_at) = DATE('now')) as today_sales
            FROM products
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
            WHERE current_stock <= min_stock_threshold 
            ORDER BY current_stock ASC 
            LIMIT 5
        ''').fetchall()
        
        conn.close()
        
        return jsonify({
            'success': True,
            'stats': dict(stats) if stats else {},
            'alerts': [dict(alert) for alert in alerts],
            'recent_transactions': [dict(t) for t in recent_transactions],
            'low_stock_items': [dict(item) for item in low_stock_items]
        })
        
    except Exception as e:
        logger.error(f"Error fetching dashboard stats: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to fetch dashboard statistics'}), 500

# ============ AUTH API ENDPOINTS ============

@api_bp.route('/api/auth/login', methods=['POST'])
def api_login():
    """API login endpoint"""
    try:
        data = request.get_json()
        
        if not data or 'username' not in data or 'password' not in data:
            return jsonify({'success': False, 'error': 'Username and password required'}), 400
        
        conn = get_db_connection()
        user = conn.execute(
            'SELECT * FROM users WHERE username = ? AND is_active = 1',
            (data['username'],)
        ).fetchone()
        
        if user:
            # Check password (assuming you're using hashed passwords)
            hashed_password = hashlib.sha256(data['password'].encode()).hexdigest()
            if user['password'] == hashed_password:
                from flask_jwt_extended import create_access_token
                access_token = create_access_token(
                    identity=str(user['id']),
                    additional_claims={'role': user['role']}
                )
                
                conn.close()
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
        
        conn.close()
        return jsonify({'success': False, 'error': 'Invalid credentials'}), 401
        
    except Exception as e:
        logger.error(f"Error in API login: {str(e)}")
        return jsonify({'success': False, 'error': 'Login failed'}), 500

@api_bp.route('/api/auth/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh_token():
    """Refresh JWT token"""
    try:
        current_user = get_jwt_identity()
        from flask_jwt_extended import create_access_token
        
        # Get user role from database
        conn = get_db_connection()
        user = conn.execute('SELECT role FROM users WHERE id = ?', (current_user,)).fetchone()
        conn.close()
        
        if user:
            access_token = create_access_token(
                identity=current_user,
                additional_claims={'role': user['role']}
            )
            return jsonify({'success': True, 'access_token': access_token})
        else:
            return jsonify({'success': False, 'error': 'User not found'}), 404
            
    except Exception as e:
        logger.error(f"Error refreshing token: {str(e)}")
        return jsonify({'success': False, 'error': 'Failed to refresh token'}), 500