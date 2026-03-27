from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    gender = db.Column(db.String(20), default='Unisex')
    style_pref = db.Column(db.String(50), default='Minimalist')
    location = db.Column(db.String(100), default='London')
    
    items = db.relationship('Item', backref='owner', lazy=True)
    outfits = db.relationship('Outfit', backref='owner', lazy=True)
    planned_looks = db.relationship('PlannedLook', backref='owner', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category = db.Column(db.String(50))  # Tops, Bottoms, Shoes, Accessories
    image_url = db.Column(db.String(255))
    color = db.Column(db.String(30))
    style = db.Column(db.String(50))
    last_worn = db.Column(db.String(20)) # Date string
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Outfit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(100))
    top_id = db.Column(db.Integer, db.ForeignKey('item.id'))
    bottom_id = db.Column(db.Integer, db.ForeignKey('item.id'))
    shoes_id = db.Column(db.Integer, db.ForeignKey('item.id'))
    accessory_id = db.Column(db.Integer, db.ForeignKey('item.id'))
    occasion = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class PlannedLook(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    date_str = db.Column(db.String(20), nullable=False) # e.g. YYYY-MM-DD
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

