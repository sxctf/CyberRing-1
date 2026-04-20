import os
from flask import Flask, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_migrate import Migrate

db = SQLAlchemy()
login_manager = LoginManager()
migrate = Migrate()

def create_app():
    app = Flask(__name__)

    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-this')
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///app.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'main.login_page'
    migrate.init_app(app, db)

    from app.routes.auth import bp as auth_bp
    from app.routes.papers import bp as papers_bp
    from app.routes.labs import bp as labs_bp
    from app.routes.image_cdn import bp as image_cdn_bp
    from app.routes.main import bp as main_bp
    from app.routes.users import bp as users_bp

    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(users_bp, url_prefix='/api')
    app.register_blueprint(papers_bp, url_prefix='/api')
    app.register_blueprint(labs_bp, url_prefix='/api')
    app.register_blueprint(image_cdn_bp, url_prefix='/api')
    app.register_blueprint(main_bp)

    @app.route('/api/health')
    def health():
        return jsonify({"status": "ok"})

    @app.route('/api/ping.txt')
    def ping():
        return "PONG", 200, {'Content-Type': 'text/plain'}
    
    with app.app_context():
        try:
            os.makedirs(app.instance_path, exist_ok=True)
            print(f"Instance path: {app.instance_path}")
        except Exception as e:
            print(f"Error creating instance folder: {e}")
        
        db_path = os.path.join(app.instance_path, 'app.db')
        print(f"Database path: {db_path}")
        
        try:
            db.create_all()
            print(f"Database created/verified at {db_path}")
        except Exception as e:
            print(f"Error creating database: {e}")
            
    return app
