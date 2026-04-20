from datetime import datetime
import secrets

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from app import db, login_manager

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    password_hash = db.Column(db.String(256))
    display_name = db.Column(db.String(64), default='')
    bio = db.Column(db.Text, default='')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    papers = db.relationship('Paper', backref='author', lazy='dynamic')
    labs = db.relationship('Lab', backref='owner', lazy='dynamic')
    image_tokens = db.relationship('ImageToken', backref='owner', lazy='dynamic')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'display_name': self.display_name or self.username,
            'bio': self.bio or ''
        }

class Paper(db.Model):
    __tablename__ = 'papers'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(128))
    content = db.Column(db.Text)
    visibility = db.Column(db.String(10), default='private')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'paperId': self.id,
            'author': self.author.username,
            'title': self.title,
            'content': self.content,
            'visibility': self.visibility,
            'updated_at': self.updated_at.isoformat()
        }

class Lab(db.Model):
    __tablename__ = 'labs'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)

    name = db.Column(db.String(96), nullable=False)
    description = db.Column(db.Text, default="")

    image_path = db.Column(db.Text, nullable=True)
    image_content_type = db.Column(db.String(128), nullable=True)
    image_sha256 = db.Column(db.String(64), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            "labId": self.id,
            "name": self.name,
            "description": self.description or "",
            "has_image": bool(self.image_path),
            "updated_at": self.updated_at.isoformat()
        }

class ImageImportJob(db.Model):
    __tablename__ = 'image_import_jobs'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    lab_id = db.Column(db.Integer, db.ForeignKey('labs.id'), nullable=False)

    source_url = db.Column(db.Text, nullable=False) 
    extracted_image_url = db.Column(db.Text, nullable=True)

    status = db.Column(db.String(16), default="done")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class ImageToken(db.Model):
    __tablename__ = 'image_tokens'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    lab_id = db.Column(db.Integer, db.ForeignKey('labs.id'), nullable=False)

    token = db.Column(db.String(64), unique=True, nullable=False, default=lambda: secrets.token_urlsafe(24))
    revoked = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)