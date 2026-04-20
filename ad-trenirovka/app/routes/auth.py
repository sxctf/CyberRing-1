from flask import Blueprint, request, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from app import db
from app.models import User

bp = Blueprint('auth', __name__)

@bp.route('/register', methods=['POST'])
def register():
    data = request.get_json(force=True)
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({"error": "Missing credentials"}), 400

    if User.query.filter_by(username=username).first():
        return jsonify({"error": "Username already exists"}), 400

    user = User(username=username)
    user.set_password(password)
    user.display_name = username
    user.bio = ""
    db.session.add(user)
    db.session.commit()

    return jsonify({"message": "Registered successfully"}), 201

@bp.route('/login', methods=['POST'])
def login():
    data = request.get_json(force=True)
    username = data.get('username')
    password = data.get('password')

    user = User.query.filter_by(username=username).first()
    if user and user.check_password(password):
        login_user(user)
        return jsonify({"message": "Logged in", "user": {"id": user.id, "username": user.username}})
    return jsonify({"error": "Invalid credentials"}), 401

@bp.route('/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    return jsonify({"message": "Logged out"})

@bp.route('/whoami', methods=['GET'])
def whoami():
    if current_user.is_authenticated:
        return jsonify({"id": current_user.id, "username": current_user.username})
    return jsonify({"error": "Not authenticated"}), 401


@bp.route('/users/<username>', methods=['GET'])
def get_user(username):
    user = User.query.filter_by(username=username).first_or_404()
    return jsonify(user.to_dict())

@bp.route('/me', methods=['PUT'])
@login_required
def update_me():
    data = request.get_json(force=True)
    if 'display_name' in data:
        current_user.display_name = data['display_name']
    if 'bio' in data:
        current_user.bio = data['bio']
    db.session.commit()
    return jsonify({"message": "Profile updated"})