from flask import Flask, render_template, request, redirect, url_for, session
from flask import flash
from flask_sqlalchemy import SQLAlchemy
from models import db, Customer, PaymentHistory  # Import PaymentHistory model

app = Flask(__name__)
app.secret_key = 'your_secret_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///customers.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

# Dummy admin credentials
ADMIN_USERNAME = 'admin'
ADMIN_PASSWORD = 'password'


# Dummy customer data
import os
with app.app_context():
    if not os.path.exists('customers.db'):
        db.create_all()

LAND_RATE = 1000  # ₹1000 per sq ft

@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['admin'] = True
            return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', error='Invalid credentials')
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if not session.get('admin'):
        return redirect(url_for('login'))
    customers = Customer.query.all()
    customer_list = []
    for c in customers:
        customer_dict = c.__dict__.copy()
        if c.payment_option == 'full':
            customer_dict['emi_details'] = None
            customer_dict['months_remaining'] = 0
            customer_dict['emi_remaining'] = 0
        elif c.payment_option == 'emi':
            emi_paid = c.payment_received if c.payment_received else (c.down_payment or 0)
            total_emi = (c.emi or 0) * (c.months or 0)
            emi_remaining = total_emi - (emi_paid - (c.down_payment or 0))
            months_paid = int((emi_paid - (c.down_payment or 0)) // (c.emi or 1))
            months_remaining = (c.months or 0) - months_paid
            customer_dict['emi_details'] = {
                'months': c.months,
                'down_payment': c.down_payment,
                'emi': c.emi,
                'total_interest': c.total_interest
            }
            customer_dict['months_remaining'] = max(months_remaining, 0)
            customer_dict['emi_remaining'] = max(emi_remaining, 0)
        else:
            customer_dict['emi_details'] = None
            customer_dict['months_remaining'] = 0
            customer_dict['emi_remaining'] = 0
        customer_list.append(customer_dict)
    return render_template('dashboard.html', customers=customer_list)

@app.route('/add', methods=['GET', 'POST'])
def add_customer():
    if not session.get('admin'):
        return redirect(url_for('login'))
    if request.method == 'POST':
        name = request.form['name']
        mobile = request.form['mobile']
        land_area = float(request.form['land_area'])
        price = land_area * LAND_RATE
        payment_option = request.form['payment_option']
        emi_details = None
        payment_received = 0
        if payment_option == 'emi':
            months = int(request.form['months'])
            down_payment = float(request.form['down_payment'])
            if down_payment >= price:
                # Treat as full payment
                payment_option = 'full'
                emi_details = None
                payment_received = price
            else:
                remaining = price - down_payment
                emi = remaining / months
                emi_details = {
                    'months': months,
                    'down_payment': down_payment,
                    'emi': round(emi, 2)
                }
                payment_received = down_payment
        else:
            payment_received = price
        if payment_option == 'emi' and emi_details:
            customer = Customer(
                name=name,
                mobile=mobile,
                land_area=land_area,
                price=price,
                payment_option=payment_option,
                down_payment=emi_details['down_payment'],
                months=emi_details['months'],
                emi=emi_details['emi'],
                payment_received=payment_received
            )
        else:
            customer = Customer(
                name=name,
                mobile=mobile,
                land_area=land_area,
                price=price,
                payment_option=payment_option,
                payment_received=payment_received
            )
        db.session.add(customer)
        db.session.commit()
        return redirect(url_for('dashboard'))
    return render_template('add.html', land_rate=LAND_RATE)

@app.route('/logout')
def logout():
    session.pop('admin', None)
    return redirect(url_for('login'))

@app.route('/pay_emi', methods=['POST'])
def pay_emi():
    if not session.get('admin'):
        return redirect(url_for('login'))
    idx = int(request.form['customer_index'])
    customer = Customer.query.offset(idx).first()
    if customer and customer.payment_option == 'emi':
        emi_amt = customer.emi
        customer.payment_received = (customer.payment_received or customer.down_payment or 0) + emi_amt
        # Save transaction in PaymentHistory
        transaction = PaymentHistory(customer_id=customer.id, amount=emi_amt)
        db.session.add(transaction)
        db.session.commit()
        flash(f"EMI of ₹{emi_amt} paid for {customer.name}", "success")
    return redirect(url_for('dashboard'))

@app.route('/pay_full_emi', methods=['POST'])
def pay_full_emi():
    if not session.get('admin'):
        return redirect(url_for('login'))
    idx = int(request.form['customer_index'])
    customer = Customer.query.offset(idx).first()
    if customer and customer.payment_option == 'emi':
        # Calculate remaining EMI
        emi_paid = customer.payment_received if customer.payment_received else (customer.down_payment or 0)
        total_emi = (customer.emi or 0) * (customer.months or 0)
        emi_remaining = total_emi - (emi_paid - (customer.down_payment or 0))
        customer.payment_received += max(emi_remaining, 0)
        # Save transaction in PaymentHistory
        transaction = PaymentHistory(customer_id=customer.id, amount=emi_remaining)
        db.session.add(transaction)
        db.session.commit()
        flash(f"Full remaining EMI of ₹{emi_remaining:.2f} paid for {customer.name}", "success")
    return redirect(url_for('dashboard'))


# Customer detail route
@app.route('/customer/<int:id>')
def customer_detail(id):
    if not session.get('admin'):
        return redirect(url_for('login'))
    customer = Customer.query.get_or_404(id)
    transactions = PaymentHistory.query.filter_by(customer_id=id).all()  # Fetch transactions
    return render_template('customer_detail.html', customer=customer, transactions=transactions)

@app.route('/custom_payment', methods=['POST'])
def custom_payment():
    if not session.get('admin'):
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return {"error": "Not logged in"}, 401
        return redirect(url_for('login'))
    customer_id = request.form.get('customer_id')
    amount = float(request.form.get('amount', 0))
    customer = Customer.query.get_or_404(customer_id)
    customer.payment_received = (customer.payment_received or 0) + amount
    transaction = PaymentHistory(customer_id=customer.id, amount=amount)
    db.session.add(transaction)
    db.session.commit()
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return {"success": True, "remaining": max(customer.price - customer.payment_received, 0)}, 200
    flash(f"Custom payment of ₹{amount} recorded for {customer.name}", "success")
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    app.run(debug=True)
