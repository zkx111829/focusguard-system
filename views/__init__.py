from views.auth_view import register_views as register_auth
from views.training_view import register_views as register_training
from views.ai_view import register_views as register_ai
from views.adaptive_view import register_views as register_adaptive
from views.parent_view import register_views as register_content
from views.dashboard_view import register_views as register_dashboard


def register_all_views(app):
    register_auth(app)
    register_training(app)
    register_ai(app)
    register_adaptive(app)
    register_content(app)
    register_dashboard(app)
