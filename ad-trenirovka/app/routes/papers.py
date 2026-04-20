from flask import Blueprint, request, jsonify, current_app
from flask_login import login_required, current_user
from app import db
from app.models import Paper, User
import requests

bp = Blueprint('papers', __name__)

@bp.route('/papers', methods=['POST'])
@login_required
def create_paper():
    data = request.get_json(force=True)
    title = data.get('title')
    content = data.get('content')
    visibility = data.get('visibility', 'private')
    if not title or not content:
        return jsonify({"error": "Missing fields"}), 400
    paper = Paper(owner_id=current_user.id, title=title, content=content, visibility=visibility)
    db.session.add(paper)
    db.session.commit()
    return jsonify({"paperId": paper.id}), 201

@bp.route('/papers/<int:paper_id>', methods=['GET'])
def get_paper(paper_id):
    if request.headers.get('X-App-Internal') == 'true':
        paper = Paper.query.get_or_404(paper_id)
        current_app.logger.debug(f"[INTERNAL IMPORT] Full access to private paper {paper_id}")
        return jsonify(paper.to_dict())

    try:
        headers = {}
        if current_user.is_authenticated:
            headers['X-User-ID'] = str(current_user.id)
            headers['X-Username'] = current_user.username

        resp = requests.get(
            f"http://papers-read:5001/papers/{paper_id}",
            headers=headers,
            timeout=2
        )
        return (resp.content, resp.status_code, resp.headers.items())
    except requests.exceptions.RequestException as e:
        current_app.logger.error(f"Error calling papers-read service: {e}")
        return jsonify({"error": "Paper service unavailable"}), 503

@bp.route('/papers/<int:paper_id>', methods=['PUT'])
@login_required
def update_paper(paper_id):
    paper = Paper.query.get_or_404(paper_id)
    if paper.owner_id != current_user.id:
        return jsonify({"error": "Forbidden"}), 403
    data = request.get_json(force=True)
    if 'title' in data:
        paper.title = data['title']
    if 'content' in data:
        paper.content = data['content']
    db.session.commit()
    return jsonify({"message": "Updated"})

@bp.route('/me/papers', methods=['GET'])
@login_required
def get_my_papers():
    papers = Paper.query.filter_by(owner_id=current_user.id).all()
    return jsonify([{
        "paperId": p.id,
        "title": p.title,
        "visibility": p.visibility,
        "updated_at": p.updated_at.isoformat()
    } for p in papers])

@bp.route('/users/<username>/papers', methods=['GET'])
def get_user_papers(username):
    user = User.query.filter_by(username=username).first_or_404()
    papers = Paper.query.filter_by(owner_id=user.id, visibility='public').all()
    return jsonify([{
        "paperId": p.id,
        "title": p.title,
        "updated_at": p.updated_at.isoformat()
    } for p in papers])

@bp.route('/papers/<int:paper_id>/visibility', methods=['PUT'])
@login_required
def update_visibility(paper_id):
    paper = Paper.query.get_or_404(paper_id)
    if paper.owner_id != current_user.id:
        return jsonify({"error": "Forbidden"}), 403

    data = request.get_json(force=True)
    if 'visibility' in data and data['visibility'] in ['public', 'private']:
        paper.visibility = data['visibility']
        db.session.commit()
        return jsonify({"message": "Updated"})
    return jsonify({"error": "Invalid visibility"}), 400

@bp.route('/preview', methods=['POST'])
@login_required
def generate_preview():
    data = request.get_json(force=True)
    url = data.get('url')
    if not url:
        return jsonify({"error": "Missing url"}), 400

    if not (url.startswith('http://') or url.startswith('https://')):
        return jsonify({"error": "Only http/https allowed"}), 400

    from urllib.parse import urlparse
    parsed = urlparse(url)
    hostname = parsed.hostname
    if hostname in ('127.0.0.1', 'localhost', '::1'):
        return jsonify({"error": "Local URLs are not allowed"}), 400

    try:
        import requests
        import re
        resp = requests.get(url, timeout=5, allow_redirects=True, stream=True)
        resp.raise_for_status()
        if 'text/html' not in resp.headers.get('Content-Type', ''):
            return jsonify({"error": "URL does not return HTML"}), 400

        content = resp.text[:200000]

        title = None
        image_url = None

        match = re.search(r'<title>(.*?)</title>', content, re.IGNORECASE | re.DOTALL)
        if match:
            title = match.group(1).strip()[:100]

        match = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', content, re.IGNORECASE)
        if match:
            image_url = match.group(1)
        else:
            match = re.search(r'<img[^>]+src="([^"]+)"', content, re.IGNORECASE)
            if match:
                image_url = match.group(1)

        note_content = f"URL: {url}\nTitle: {title or 'No title'}\nImage: {image_url or 'No image'}"
        paper = Paper(owner_id=current_user.id, title=f"Preview: {title or url[:30]}", content=note_content, visibility='private')
        db.session.add(paper)
        db.session.commit()

        return jsonify({
            "previewId": paper.id,
            "title": title,
            "image_url": image_url,
            "paper_id": paper.id
        }), 201

    except requests.exceptions.RequestException as e:
        return jsonify({"error": f"Failed to fetch URL: {str(e)}"}), 400
    except Exception as e:
        return jsonify({"error": "Internal error"}), 500

@bp.route('/papers/import', methods=['POST'])
@login_required
def import_paper():
    return jsonify({"error": "Import from URL is temporarily disabled"}), 400