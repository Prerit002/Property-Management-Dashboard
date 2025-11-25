from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class PaymentHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<PaymentHistory {self.customer_id} {self.amount} {self.date}>'

class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    mobile = db.Column(db.String(20), nullable=False)
    land_area = db.Column(db.Float, nullable=False)
    price = db.Column(db.Float, nullable=False)
    payment_option = db.Column(db.String(10), nullable=False)
    down_payment = db.Column(db.Float)
    months = db.Column(db.Integer)
    emi = db.Column(db.Float)
    payment_received = db.Column(db.Float, default=0)


    total_interest = db.Column(db.Float)

    def __repr__(self):
        return f'<Customer {self.name}>'
