from flask import Blueprint, render_template
from flask_login import login_required
from flask import request
import html

bp = Blueprint('main', __name__)

@bp.route('/')
def index():
    return render_template('index.html')

@bp.route('/login')
def login_page():
    return render_template('login.html')

@bp.route('/register')
def register_page():
    return render_template('register.html')

@bp.route('/my-papers')
@login_required
def my_papers():
    return render_template('my_papers.html')

@bp.route('/papers/<int:paper_id>')
def view_paper(paper_id):
    return render_template('paper.html', paper_id=paper_id)

@bp.route('/u/<username>')
def profile(username):
    return render_template('profile.html', username=username)

@bp.route('/labs')
@login_required
def labs_page():
    return render_template('labs.html')

@bp.route('/labs/<int:lab_id>')
@login_required
def lab_page(lab_id):
    return render_template('lab.html', lab_id=lab_id)

@bp.route('/labs-ui', methods=['GET'])
@login_required
def labs_ui():
    return render_template("labs.html")

@bp.route('/labs-ui/<int:lab_id>', methods=['GET'])
@login_required
def lab_ui(lab_id):
    return render_template("lab.html", lab_id=lab_id)