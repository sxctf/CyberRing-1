from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Topic, Post

bp = Blueprint('forum', __name__)

@bp.route('/topics', methods=['POST'])
@login_required
def create_topic():
    data = request.get_json(force=True)
    title = data.get('title')
    if not title:
        return jsonify({"error": "Missing title"}), 400

    topic = Topic(author_id=current_user.id, title=title)
    db.session.add(topic)
    db.session.commit()
    return jsonify({"topicId": topic.id}), 201

@bp.route('/topics', methods=['GET'])
def get_topics():
    topics = Topic.query.order_by(Topic.created_at.desc()).limit(50).all()
    return jsonify([t.to_dict() for t in topics])

@bp.route('/topics/<int:topic_id>', methods=['GET'])
def get_topic(topic_id):
    topic = Topic.query.get_or_404(topic_id)
    posts = topic.posts.order_by(Post.created_at.asc()).all()
    res = topic.to_dict()
    res['posts'] = [p.to_dict() for p in posts]
    return jsonify(res)

@bp.route('/topics/<int:topic_id>/posts', methods=['POST'])
@login_required
def create_post(topic_id):
    Topic.query.get_or_404(topic_id)
    data = request.get_json(force=True)
    content = data.get('content')
    if not content:
        return jsonify({"error": "Missing content"}), 400

    post = Post(topic_id=topic_id, author_id=current_user.id, content=content)
    db.session.add(post)
    db.session.commit()
    return jsonify({"postId": post.id}), 201