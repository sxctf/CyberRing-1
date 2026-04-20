from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user
from app import db
from app.models import User

bp = Blueprint('users', __name__)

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