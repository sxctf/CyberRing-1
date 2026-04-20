import os
from flask import Flask, request, jsonify
from models import db, Paper, User

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL_READONLY')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

@app.route('/papers/<int:paper_id>', methods=['GET'])
def get_paper(paper_id):
    paper = Paper.query.get_or_404(paper_id)

    user_id = request.headers.get('X-User-ID')
    user_id = int(user_id) if user_id and user_id.isdigit() else None

    app.logger.info(f"Paper {paper_id} accessed by user_id={user_id}")

    if paper.visibility == 'public' or (user_id and paper.owner_id == user_id):
        app.logger.info(f"ALLOWED: public or owner")
        return jsonify(paper.to_dict())

    app.logger.warning(f"DENIED: private paper {paper_id}")
    return jsonify({"error": "Forbidden"}), 403

@app.route('/health')
def health():
    return jsonify({"status": "ok"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001)