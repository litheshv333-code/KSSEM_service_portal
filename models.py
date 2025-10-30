from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Complaint(db.Model):
    __tablename__ = "complaints"
    id = db.Column(db.Integer, primary_key=True)
    tracking_id = db.Column(db.String(48), unique=True, nullable=False)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(80), nullable=False)
    subcategory = db.Column(db.String(80), nullable=True)
    location = db.Column(db.String(200), nullable=True)
    contact = db.Column(db.String(200), nullable=True)
    image_path = db.Column(db.String(300), nullable=True)
    status = db.Column(db.String(40), default="Pending", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
