import os
import sqlite3
from functools import wraps

from flask import (
    Flask, render_template, request, session,
    redirect, url_for, flash
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get(
    'SECRET_KEY', 'shopsphere-development-key-change-later'
)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATABASE = os.path.join(BASE_DIR, 'database', 'shopsphere.db')

products = [
    {"id": 1, "name": "Laptop", "price": 55000, "category": "Computers", "image": "laptop.jpg", "description": "Powerful laptop for work, study, programming and entertainment."},
    {"id": 2, "name": "Smartphone", "price": 25000, "category": "Mobiles", "image": "smartphone.jpg", "description": "Modern smartphone with excellent performance and camera features."},
    {"id": 3, "name": "Headphones", "price": 2000, "category": "Accessories", "image": "headphones.jpg", "description": "Comfortable headphones with clear sound for music and calls."},
    {"id": 4, "name": "Keyboard", "price": 1500, "category": "Accessories", "image": "keyboard.jpg", "description": "Reliable keyboard for everyday typing and productivity."},
    {"id": 5, "name": "Monitor", "price": 12000, "category": "Computers", "image": "monitor.jpg", "description": "High-quality monitor for work, study and entertainment."},
    {"id": 6, "name": "Tablet", "price": 18000, "category": "Mobiles", "image": "tablet.jpg", "description": "Lightweight tablet for reading, browsing and entertainment."}
]

ORDER_STEPS = ["Placed", "Processing", "Shipped", "Delivered"]


def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    connection = get_db()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            customer_name TEXT NOT NULL,
            address TEXT NOT NULL,
            phone TEXT NOT NULL,
            items TEXT NOT NULL,
            total REAL NOT NULL,
            status TEXT DEFAULT 'Placed',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    columns = [
        row['name']
        for row in connection.execute("PRAGMA table_info(users)").fetchall()
    ]

    if 'role' not in columns:
        connection.execute(
            "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'customer'"
        )

    admin_email = os.environ.get('ADMIN_EMAIL', '').strip().lower()

    if admin_email:
        result = connection.execute(
            "UPDATE users SET role = 'admin' WHERE lower(email) = ?",
            (admin_email,)
        )
        if result.rowcount == 0:
            print("Admin email not found. Register that account first.")

    connection.commit()
    connection.close()


def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return function(*args, **kwargs)
    return wrapper


def admin_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))

        if session.get('role') != 'admin':
            flash('Admin access only.')
            return redirect(url_for('account'))

        return function(*args, **kwargs)
    return wrapper


def get_cart_items():
    cart = session.get('cart', [])
    cart_items = []
    total = 0

    for index, product_id in enumerate(cart):
        product = next(
            (item for item in products if item['id'] == product_id),
            None
        )

        if product:
            cart_items.append({
                'index': index,
                'id': product['id'],
                'name': product['name'],
                'price': product['price'],
                'image': product['image']
            })
            total += product['price']

    return cart_items, total


def prepare_order(order):
    order_data = dict(order)
    status = order_data.get('status') or 'Placed'

    if status not in ORDER_STEPS:
        status = 'Placed'

    order_data['status'] = status
    order_data['status_index'] = ORDER_STEPS.index(status)
    order_data['tracking_steps'] = ORDER_STEPS

    return order_data


@app.route('/')
def home():
    search = request.args.get('search', '')
    category = request.args.get('category', '')
    filtered_products = products

    if search:
        filtered_products = [
            p for p in filtered_products
            if search.lower() in p['name'].lower()
        ]

    if category:
        filtered_products = [
            p for p in filtered_products
            if p['category'] == category
        ]

    return render_template(
        'index.html',
        products=filtered_products,
        search=search,
        category=category,
        cart_count=len(session.get('cart', [])),
        user_name=session.get('user_name')
    )


@app.route('/product/<int:product_id>')
def product_detail(product_id):
    product = next(
        (p for p in products if p['id'] == product_id),
        None
    )

    if product is None:
        return "Product not found", 404

    return render_template('product.html', product=product)


@app.route('/add-to-cart/<int:product_id>')
def add_to_cart(product_id):
    if any(p['id'] == product_id for p in products):
        cart = session.get('cart', [])
        cart.append(product_id)
        session['cart'] = cart

    return redirect(url_for('view_cart'))


@app.route('/cart')
def view_cart():
    cart_items, total = get_cart_items()

    return render_template(
        'cart.html',
        cart_items=cart_items,
        total=total,
        cart_count=len(session.get('cart', []))
    )


@app.route('/remove-from-cart/<int:item_index>')
def remove_from_cart(item_index):
    cart = session.get('cart', [])

    if 0 <= item_index < len(cart):
        cart.pop(item_index)
        session['cart'] = cart

    return redirect(url_for('view_cart'))


@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    cart_items, total = get_cart_items()

    if not cart_items:
        flash('Your cart is empty.')
        return redirect(url_for('view_cart'))

    if request.method == 'POST':
        customer_name = request.form.get('customer_name', '').strip()
        address = request.form.get('address', '').strip()
        phone = request.form.get('phone', '').strip()

        if not customer_name or not address or not phone:
            flash('Please complete all delivery details.')
            return redirect(url_for('checkout'))

        order_summary = '; '.join(
            f"{item['name']} x 1 - Rs.{item['price']}"
            for item in cart_items
        )

        connection = get_db()
        cursor = connection.execute(
            """
            INSERT INTO orders
            (user_id, customer_name, address, phone, items, total)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                session['user_id'],
                customer_name,
                address,
                phone,
                order_summary,
                total
            )
        )

        order_id = cursor.lastrowid
        connection.commit()
        connection.close()

        session['cart'] = []

        return redirect(url_for('order_success', order_id=order_id))

    return render_template(
        'checkout.html',
        cart_items=cart_items,
        total=total,
        user_name=session.get('user_name')
    )


@app.route('/order-success/<int:order_id>')
@login_required
def order_success(order_id):
    connection = get_db()
    order = connection.execute(
        'SELECT * FROM orders WHERE id = ? AND user_id = ?',
        (order_id, session['user_id'])
    ).fetchone()
    connection.close()

    if order is None:
        return "Order not found", 404

    return render_template('order_success.html', order=order)


@app.route('/my-orders')
@login_required
def my_orders():
    connection = get_db()
    orders = connection.execute(
        'SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC, id DESC',
        (session['user_id'],)
    ).fetchall()
    connection.close()

    orders = [prepare_order(order) for order in orders]

    return render_template(
        'my_orders.html',
        orders=orders,
        user_name=session.get('user_name')
    )


@app.route('/order-details/<int:order_id>')
@login_required
def order_details(order_id):
    connection = get_db()
    order = connection.execute(
        'SELECT * FROM orders WHERE id = ? AND user_id = ?',
        (order_id, session['user_id'])
    ).fetchone()
    connection.close()

    if order is None:
        return "Order not found", 404

    return render_template('order_details.html', order=prepare_order(order))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        if not name or not email or len(password) < 8:
            flash('Enter all details. Password must be at least 8 characters.')
            return redirect(url_for('register'))

        connection = get_db()

        try:
            connection.execute(
                'INSERT INTO users (name, email, password) VALUES (?, ?, ?)',
                (name, email, generate_password_hash(password))
            )
            connection.commit()
            flash('Registration successful. Please log in.')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('This email is already registered.')
        finally:
            connection.close()

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        connection = get_db()
        user = connection.execute(
            'SELECT * FROM users WHERE email = ?',
            (email,)
        ).fetchone()
        connection.close()

        if user and check_password_hash(user['password'], password):
            session.clear()
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['role'] = user['role'] if 'role' in user.keys() else 'customer'

            if session['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))

            return redirect(url_for('account'))

        flash('Invalid email or password.')

    return render_template('login.html')


@app.route('/account')
@login_required
def account():
    return render_template('account.html', user_name=session['user_name'])


@app.route('/admin')
@admin_required
def admin_dashboard():
    connection = get_db()

    total_users = connection.execute(
        'SELECT COUNT(*) FROM users'
    ).fetchone()[0]

    total_orders = connection.execute(
        'SELECT COUNT(*) FROM orders'
    ).fetchone()[0]

    total_sales = connection.execute(
        "SELECT COALESCE(SUM(total), 0) FROM orders WHERE status = 'Delivered'"
    ).fetchone()[0]

    orders = connection.execute("""
        SELECT orders.*, users.email
        FROM orders
        LEFT JOIN users ON orders.user_id = users.id
        ORDER BY orders.created_at DESC, orders.id DESC
    """).fetchall()

    users = connection.execute("""
        SELECT id, name, email, role
        FROM users
        ORDER BY id DESC
    """).fetchall()

    connection.close()

    return render_template(
        'admin.html',
        total_users=total_users,
        total_orders=total_orders,
        total_sales=total_sales,
        orders=[prepare_order(order) for order in orders],
        users=users,
        order_steps=ORDER_STEPS
    )


@app.route('/admin/update-order/<int:order_id>', methods=['POST'])
@admin_required
def admin_update_order(order_id):
    new_status = request.form.get('status', '')

    if new_status not in ORDER_STEPS:
        flash('Invalid order status.')
        return redirect(url_for('admin_dashboard'))

    connection = get_db()
    result = connection.execute(
        'UPDATE orders SET status = ? WHERE id = ?',
        (new_status, order_id)
    )
    connection.commit()
    connection.close()

    if result.rowcount:
        flash(f'Order #{order_id} updated to {new_status}.')
    else:
        flash('Order not found.')

    return redirect(url_for('admin_dashboard'))


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))


if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True)
