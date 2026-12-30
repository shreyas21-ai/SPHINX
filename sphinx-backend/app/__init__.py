from flask import Flask
from config import config_by_name
from app.extensions import db, ma, jwt, cors
from app.utils.exceptions import register_error_handlers
from app.api import v1_blueprints


def create_app(config_name: str = 'development') -> Flask:
    """
    Application Factory for Project SPHINX Backend.
    Sets up configuration, extensions, RBAC, JWT, CORS, error handling, and blueprints.
    """
    app = Flask(__name__)
    app.config.from_object(config_by_name.get(config_name, config_by_name['default']))

    # Initialize extensions
    db.init_app(app)
    ma.init_app(app)
    jwt.init_app(app)
    raw_origins = app.config.get(
        'CORS_ORIGINS',
        'https://sphinx-two.vercel.app,http://localhost:3000,http://127.0.0.1:3000'
    )
    allowed_origins = [o.strip() for o in raw_origins.split(',') if o.strip()]
    cors.init_app(app, resources={r"/api/*": {"origins": allowed_origins}})

    # Token invalidation / revocation loader for deactivated accounts
    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(_jwt_header, jwt_payload):
        user_id = jwt_payload.get('sub')
        if not user_id:
            return False
        from app.models.user import User
        try:
            user = db.session.get(User, int(user_id)) if str(user_id).isdigit() else None
            if not user or not user.is_active:
                return True
            token_role = jwt_payload.get('role')
            if user.role and token_role and token_role != user.role.name:
                return True
            return False
        except Exception:
            return False

    # Register custom error handlers
    register_error_handlers(app)

    # Register API Blueprints
    for bp in v1_blueprints:
        app.register_blueprint(bp)

    @app.route('/health', methods=['GET'])
    def health_check():
        return {
            'status': 'healthy',
            'system': 'SPHINX Secure Patient Healthcare Information Platform',
            'version': '1.0.0'
        }, 200

    return app
