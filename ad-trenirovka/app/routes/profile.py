from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import User, Profile

bp = Blueprint('profile', __name__)

@bp.route('/users/<username>/profile', methods=['GET'])
def get_profile(username):
    user = User.query.filter_by(username=username).first_or_404()
    profile = user.profile
    if not profile:
        return jsonify({"username": username, "display_name": username, "bio": ""})
    return jsonify({
        "username": username,
        "display_name": profile.display_name or username,
        "bio": profile.bio or ""
    })

@bp.route('/me/profile', methods=['PUT'])
@login_required
def update_profile():
    data = request.get_json(force=True)
    profile = current_user.profile
    if not profile:
        profile = Profile(user_id=current_user.id)
        db.session.add(profile)

    if 'display_name' in data:
        profile.display_name = data['display_name']
    if 'bio' in data:
        profile.bio = data['bio']

    db.session.commit()
    return jsonify({"message": "Profile updated"})