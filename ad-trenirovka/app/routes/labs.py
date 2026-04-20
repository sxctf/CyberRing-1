import os
import re
import hashlib
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from flask import Blueprint, request, jsonify, render_template, current_app
from flask_login import login_required, current_user
from flask import send_file

from app import db
from app.models import Lab, ImageImportJob

bp = Blueprint('labs', __name__)

def _media_root():
    return os.environ.get("MEDIA_STORAGE", "/tmp/media")

def _ensure_dir(path):
    os.makedirs(path, exist_ok=True)

def _safe_filename(s: str):
    return re.sub(r'[^a-zA-Z0-9_.-]+', '_', s)[:120]

def _fetch(url: str, *, timeout=4, allow_redirects=True, max_bytes=1_500_000, extra_headers=None):
    headers = {'User-Agent': 'Mozilla/5.0 (compatible; ResearchHub-Bot/1.0)'}
    if extra_headers:
        headers.update(extra_headers)
    
    current_app.logger.info(f"Fetching URL: {url}")
    current_app.logger.info(f"Headers: {headers}")
    
    try:
        r = requests.get(url, timeout=timeout, allow_redirects=allow_redirects, 
                         stream=True, headers=headers)
        r.raise_for_status()
        data = b""
        for chunk in r.iter_content(chunk_size=8192):
            if not chunk:
                continue
            data += chunk
            if len(data) > max_bytes:
                raise ValueError("response too large")
        
        current_app.logger.info(f"Fetch successful, status: {r.status_code}, size: {len(data)}")
        return r, data
    except Exception as e:
        current_app.logger.error(f"Fetch failed: {str(e)}")
        raise

def _extract_image_url(html: str):
    soup = BeautifulSoup(html, "html.parser")
    tag = soup.find("meta", attrs={"property": "og:image"}) or \
          soup.find("meta", attrs={"name": "og:image"})
    if tag and (tag.get("content") or "").strip():
        return (tag.get("content") or "").strip()
    img = soup.find("img", attrs={"id": "cover"})
    if img and (img.get("src") or "").strip():
        return (img.get("src") or "").strip()
    return None

def _save_image_to_disk(data, content_type, user_id, lab_id):
    sha = hashlib.sha256(data).hexdigest()
    user_dir = os.path.join(_media_root(), f"u{user_id}")
    _ensure_dir(user_dir)
    fn = _safe_filename(f"lab{lab_id}_{sha}.bin")
    abs_path = os.path.join(user_dir, fn)
    with open(abs_path, "wb") as f:
        f.write(data)
    return f"u{user_id}/{fn}", content_type, sha

@bp.route('/labs', methods=['POST'])
@login_required
def create_lab():
    data = request.get_json(force=True)
    name = (data.get("name") or "").strip()
    description = data.get("description") or ""
    if not name:
        return jsonify({"error": "Missing name"}), 400
    lab = Lab(owner_id=current_user.id, name=name, description=description)
    db.session.add(lab)
    db.session.commit()
    return jsonify(lab.to_dict()), 201

@bp.route('/labs', methods=['GET'])
@login_required
def my_labs():
    labs = Lab.query.filter_by(owner_id=current_user.id).order_by(Lab.updated_at.desc()).all()
    return jsonify([lab.to_dict() for lab in labs])

@bp.route('/labs/<int:lab_id>', methods=['GET'])
@login_required
def get_lab(lab_id):
    lab = Lab.query.get_or_404(lab_id)
    if lab.owner_id != current_user.id:
        return jsonify({"error": "Forbidden"}), 403
    return jsonify(lab.to_dict())

@bp.route('/labs/<int:lab_id>/image/import', methods=['POST'])
@login_required
def import_image(lab_id):
    lab = Lab.query.get_or_404(lab_id)
    if lab.owner_id != current_user.id:
        return jsonify({"error": "Forbidden"}), 403

    data = request.get_json(force=True)
    source_url = data.get("url")
    if not source_url:
        return jsonify({"error": "Missing url"}), 400
    if not (source_url.startswith("http://") or source_url.startswith("https://")):
        return jsonify({"error": "Only http/https allowed"}), 400

    current_app.logger.info(f"=== IMAGE IMPORT STARTED for lab {lab_id}, url={source_url}")

    job = ImageImportJob(owner_id=current_user.id, lab_id=lab.id, source_url=source_url, status="failed")
    db.session.add(job)
    db.session.commit()
    job_id = job.id

    try:
        r1, data = _fetch(source_url, timeout=4, allow_redirects=True, max_bytes=1_500_000)
        content_type = r1.headers.get('Content-Type', '').lower()
        
        if content_type.startswith('image/'):
            current_app.logger.info(f"Direct image detected: {content_type}")
            
            if lab.image_path:
                old_path = os.path.join(_media_root(), lab.image_path)
                try:
                    if os.path.exists(old_path):
                        os.remove(old_path)
                        current_app.logger.info(f"Deleted old image: {old_path}")
                except Exception as e:
                    current_app.logger.error(f"Failed to delete old image: {e}")
            
            path, content_type, sha = _save_image_to_disk(data, content_type, current_user.id, lab.id)
            lab.image_path = path
            lab.image_content_type = content_type
            lab.image_sha256 = sha
            job.status = "done"
            db.session.commit()
            current_app.logger.info(f"Direct image saved: {path}")
            return jsonify({"labId": lab.id, "jobId": job_id, "status": "done"}), 200
        
        html = data.decode(errors="ignore")
        current_app.logger.info(f"HTML fetched, size={len(html)}")
    except Exception as e:
        current_app.logger.error(f"Step 1 failed: {e}")
        job.status = "failed"
        db.session.commit()
        return jsonify({"error": f"Failed to fetch source URL: {str(e)}"}), 400

    extracted = _extract_image_url(html)
    if extracted:
        extracted = urljoin(source_url, extracted)
        current_app.logger.info(f"Extracted image URL: {extracted}")
    else:
        current_app.logger.warning("No image URL found")
        job.extracted_image_url = None
        job.status = "failed"
        db.session.commit()
        return jsonify({"labId": lab.id, "jobId": job_id, "status": "failed", "error": "No image URL found"}), 200

    job.extracted_image_url = extracted
    db.session.commit()

    try:
        internal_headers = {'X-App-Internal': 'true'}
        r2, img = _fetch(extracted, timeout=4, allow_redirects=True, max_bytes=1_500_000, extra_headers=internal_headers)
        current_app.logger.info(f"Image fetched, size={len(img)}")
        
        if lab.image_path:
            old_path = os.path.join(_media_root(), lab.image_path)
            try:
                if os.path.exists(old_path):
                    os.remove(old_path)
                    current_app.logger.info(f"Deleted old image: {old_path}")
            except Exception as e:
                current_app.logger.error(f"Failed to delete old image: {e}")

        path, content_type, sha = _save_image_to_disk(img, r2.headers.get("Content-Type", "application/octet-stream"), current_user.id, lab.id)
        lab.image_path = path
        lab.image_content_type = content_type
        lab.image_sha256 = sha
        job.status = "done"
        current_app.logger.info("Image saved successfully")
    except Exception as e:
        current_app.logger.error(f"Step 3 failed: {e}")
        job.status = "failed"

    db.session.commit()
    return jsonify({"labId": lab.id, "jobId": job_id, "status": job.status}), 200

@bp.route('/labs/<int:lab_id>/image', methods=['GET'])
@login_required
def get_lab_image(lab_id):
    lab = Lab.query.get_or_404(lab_id)
    if lab.owner_id != current_user.id:
        return jsonify({"error": "Forbidden"}), 403
    if not lab.image_path:
        return jsonify({"error": "No image"}), 404

    abs_path = os.path.join(_media_root(), lab.image_path)
    current_app.logger.info(f"Serving image for lab {lab_id}: {abs_path}")
    return send_file(abs_path, mimetype=lab.image_content_type or "application/octet-stream")

@bp.route('/labs/<int:lab_id>/image', methods=['DELETE'])
@login_required
def delete_lab_image(lab_id):
    lab = Lab.query.get_or_404(lab_id)
    if lab.owner_id != current_user.id:
        return jsonify({"error": "Forbidden"}), 403
    if not lab.image_path:
        return jsonify({"error": "No image to delete"}), 404

    abs_path = os.path.join(_media_root(), lab.image_path)
    try:
        if os.path.exists(abs_path):
            os.remove(abs_path)
            current_app.logger.info(f"Deleted image file: {abs_path}")
    except Exception as e:
        current_app.logger.error(f"Failed to delete file: {e}")

    lab.image_path = None
    lab.image_content_type = None
    lab.image_sha256 = None
    db.session.commit()

    return jsonify({"message": "Image deleted successfully"}), 200

@bp.route('/labs/<int:lab_id>/image/share', methods=['POST'])
@login_required
def create_image_share(lab_id):
    from app.models import ImageToken
    lab = Lab.query.get_or_404(lab_id)
    if lab.owner_id != current_user.id:
        return jsonify({"error": "Forbidden"}), 403
    if not lab.image_path:
        return jsonify({"error": "No image"}), 400
    t = ImageToken(owner_id=current_user.id, lab_id=lab.id)
    db.session.add(t)
    db.session.commit()
    return jsonify({"shareId": t.id, "token": t.token}), 201

@bp.route('/labs-ui', methods=['GET'])
@login_required
def labs_ui():
    return render_template("labs_list.html")

@bp.route('/labs-ui/<int:lab_id>', methods=['GET'])
@login_required
def lab_ui(lab_id):
    return render_template("lab.html", lab_id=lab_id)