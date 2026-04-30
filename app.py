from flask import Flask, render_template, redirect, url_for, request, flash, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from functools import wraps
from sqlalchemy import func

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)

class Ingredient(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    level = db.Column(db.String(20), nullable=False) # 'none', 'default', 'extra'
    price = db.Column(db.Float, nullable=False)

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    product_id = db.Column(db.String(50), default='lavash')
    xamir_size = db.Column(db.String(10), nullable=False) # '1x', '2x'
    piyoz = db.Column(db.String(10), nullable=False) # 'none', 'default', 'extra'
    ketchup = db.Column(db.String(10), nullable=False)
    mayonez = db.Column(db.String(10), nullable=False)
    pomidor = db.Column(db.String(10), nullable=False)
    bodring = db.Column(db.String(10), nullable=False)
    mol_gosht = db.Column(db.String(10), nullable=False)
    sir = db.Column(db.String(10), nullable=False)
    salat_bargi = db.Column(db.String(10), nullable=False)
    total_price = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='pending')
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///fastfood_new.db'
app.config['SECRET_KEY'] = 'dev-secret-key'
db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        user = User.query.filter_by(username=username).first()
        if user:
            flash('Username already exists.')
            return redirect(url_for('signup'))

        new_user = User(username=username, password=generate_password_hash(password, method='pbkdf2:sha256'))
        db.session.add(new_user)
        db.session.commit()

        return redirect(url_for('login'))
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        user = User.query.filter_by(username=username).first()
        if not user or not check_password_hash(user.password, password):
            flash('Please check your login details and try again.')
            return redirect(url_for('login'))

        login_user(user)
        return redirect(url_for('index'))
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/')
@login_required
def index():
    # Foydalanuvchining barcha buyurtmalarini ID bo'yicha kamayish tartibida olamiz
    current_orders = Order.query.filter_by(user_id=current_user.id, status='pending').order_by(Order.id.desc()).all()
    order_history = Order.query.filter_by(user_id=current_user.id, status='completed').order_by(Order.id.desc()).all()
    return render_template('index.html', current_orders=current_orders, order_history=order_history)

@app.route('/customize')
@login_required
def customize():
    ingredients = Ingredient.query.all()
    # Group ingredients by name for easier rendering
    grouped_ingredients = {}
    for ing in ingredients:
        if ing.name not in grouped_ingredients:
            grouped_ingredients[ing.name] = {}
        grouped_ingredients[ing.name][ing.level] = ing.price

    return render_template('customize.html', ingredients=grouped_ingredients)

@app.route('/chef')
@login_required
def chef_panel():
    orders = Order.query.filter_by(status='pending').order_by(Order.id.desc()).all()
    return render_template('chef.html', orders=orders)

@app.route('/admin')
@login_required
@admin_required
def admin_dashboard():
    # Key Metrics
    total_revenue = db.session.query(func.sum(Order.total_price)).filter(Order.status == 'completed').scalar() or 0
    total_orders = Order.query.filter_by(status='completed').count()
    active_users = User.query.count()

    # Ingredient Analytics (Extra levels)
    ingredients = ['piyoz', 'ketchup', 'mayonez', 'pomidor', 'bodring', 'mol_gosht', 'sir', 'salat_bargi']
    extra_counts = {}
    for ing in ingredients:
        count = Order.query.filter(getattr(Order, ing) == 'extra').count()
        extra_counts[ing] = count

    # Dough Size Statistics
    xamir_1x = Order.query.filter_by(xamir_size='1x').count()
    xamir_2x = Order.query.filter_by(xamir_size='2x').count()
    total_xamir = xamir_1x + xamir_2x
    xamir_stats = {
        '1x': round((xamir_1x / total_xamir * 100), 1) if total_xamir > 0 else 0,
        '2x': round((xamir_2x / total_xamir * 100), 1) if total_xamir > 0 else 0
    }

    # Recent Activity (Last 10 completed orders)
    recent_orders = Order.query.filter_by(status='completed').order_by(Order.timestamp.desc()).limit(10).all()

    return render_template('admin.html',
                           total_revenue=total_revenue,
                           total_orders=total_orders,
                           active_users=active_users,
                           extra_counts=extra_counts,
                           xamir_stats=xamir_stats,
                           recent_orders=recent_orders)

@app.route('/complete_order/<int:order_id>')
@login_required
def complete_order(order_id):
    order = Order.query.get_or_404(order_id)
    order.status = 'completed'
    db.session.commit()
    flash(f'Order #{order_id} completed!')
    return redirect(url_for('chef_panel'))

@app.route('/order', methods=['POST'])
@login_required
def order():
    data = request.form

    # Server-side price recalculation for security
    ingredients = Ingredient.query.all()
    grouped_prices = {}
    for ing in ingredients:
        if ing.name not in grouped_prices:
            grouped_prices[ing.name] = {}
        grouped_prices[ing.name][ing.level] = ing.price

    selected_ingredients = [
        'piyoz', 'ketchup', 'mayonez', 'pomidor', 'bodring', 'mol_gosht', 'sir', 'salat_bargi'
    ]

    base_total = 0
    for name in selected_ingredients:
        level = data.get(name, 'default')
        base_total += grouped_prices[name].get(level, 0)

    # Include 1x dough for threshold check
    check_total = base_total + grouped_prices['xamir']['default']

    if check_total > 40000:
        xamir_size = '2x'
        xamir_price = grouped_prices['xamir']['extra']
    else:
        xamir_size = '1x'
        xamir_price = grouped_prices['xamir']['default']

    final_price = base_total + xamir_price

    new_order = Order(
        user_id=current_user.id,
        product_id='lavash',
        xamir_size=xamir_size,
        piyoz=data.get('piyoz', 'default'),
        ketchup=data.get('ketchup', 'default'),
        mayonez=data.get('mayonez', 'default'),
        pomidor=data.get('pomidor', 'default'),
        bodring=data.get('bodring', 'default'),
        mol_gosht=data.get('mol_gosht', 'default'),
        sir=data.get('sir', 'default'),
        salat_bargi=data.get('salat_bargi', 'default'),
        total_price=final_price
    )
    db.session.add(new_order)
    db.session.commit()
    flash('Order placed successfully!')
    return redirect(url_for('chef_panel'))
@app.context_processor
def inject_methods():
    return dict(getattr=getattr)

if __name__ == '__main__':
    app.run(debug=True)
