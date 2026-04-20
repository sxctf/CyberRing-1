import os
from flask import Blueprint, request, jsonify, send_file
from flask_login import login_required, current_user

from app import db
from app.models import Lab, ImageToken

bp = Blueprint('image_cdn', __name__)

def _media_root():
    return os.environ.get("MEDIA_STORAGE", "/tmp/media")

@bp.route('/labs/<int:lab_id>/image/share', methods=['POST'])
@login_required
def create_image_share(lab_id):
    lab = Lab.query.get_or_404(lab_id)
    if lab.owner_id != current_user.id:
        return jsonify({"error": "Forbidden"}), 403
    if not lab.image_path:
        return jsonify({"error": "No image"}), 400

    t = ImageToken(owner_id=current_user.id, lab_id=lab.id)
    db.session.add(t)
    db.session.commit()
    return jsonify({"shareId": t.id, "token": t.token}), 201

@bp.route('/cdn/image', methods=['GET'])
def public_image():
    token = request.args.get("token")
    if not token:
        return jsonify({"error": "Missing token"}), 400

    t = ImageToken.query.filter_by(token=token, revoked=False).first()
    if t is None and token.isdigit():
        t = ImageToken.query.get(int(token))

    if t is None:
        return jsonify({"error": "Invalid token"}), 404

    lab = Lab.query.get_or_404(t.lab_id)
    if not lab.image_path:
        return jsonify({"error": "No image"}), 404

    abs_path = os.path.join(_media_root(), lab.image_path)
    return send_file(abs_path, mimetype=lab.image_content_type or "application/octet-stream")