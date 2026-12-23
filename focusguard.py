import os
import sys
import traceback
from datetime import datetime, timedelta
from functools import wraps

from dotenv import load_dotenv
load_dotenv()

from flask import Flask, request, jsonify, session, render_template, make_response, redirect
from flask_cors import CORS
import numpy as np

from config import Config
from database.init_db import ensure_database, init_database, migrate_database
from views import register_all_views


def ensure_instance_dir():
    instance_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance')
    os.makedirs(instance_dir, exist_ok=True)


def create_app():
    ensure_instance_dir()

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    CORS(app, supports_credentials=True)

    ensure_db_path = app.config.get('DATABASE_PATH') or os.environ.get('DATABASE_PATH') or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), 'instance', 'focusguard.db'
    )
    ensure_db_path = os.path.abspath(ensure_db_path)
    os.makedirs(os.path.dirname(ensure_db_path), exist_ok=True)
    os.environ['DATABASE_PATH'] = ensure_db_path
    ensure_database(ensure_db_path)

    register_all_views(app)

    register_page_routes(app)
    register_error_handlers(app)

    @app.before_request
    def require_login_for_pages():
        if request.path.startswith('/api/') or request.path.startswith('/static/'):
            return None
        if request.path in ('/login', '/register', '/favicon.ico'):
            return None
        if not session.get('user_id'):
            return redirect('/login')
        return None

    @app.after_request
    def disable_html_cache(response):
        if response.mimetype == 'text/html':
            response.headers['Cache-Control'] = 'no-store, max-age=0'
            response.headers['Pragma'] = 'no-cache'
        return response

    return app


def register_page_routes(app):
    @app.route('/favicon.ico')
    def favicon():
        return app.send_static_file('favicon.ico')

    @app.route('/')
    def index():
        response = make_response(render_template('base.html'))
        response.headers['Cache-Control'] = 'no-store, max-age=0'
        return response

    @app.route('/login')
    def login_page():
        return render_template('login.html')

    @app.route('/register')
    def register_page():
        return render_template('register.html')

    @app.route('/parent')
    def parent_dashboard():
        return render_template('parent_base.html')

    @app.route('/game/schulte')
    def schulte_game():
        return render_template('schulte.html')

    @app.route('/game/math')
    def math_game():
        return render_template('math.html')

    @app.route('/game/anti')
    def anti_game():
        return render_template('anti.html')

    @app.route('/game/exec')
    def exec_game():
        return render_template('exec.html')

    @app.route('/statistics-content')
    def statistics_content():
        return render_template('statistics.html')

    @app.route('/knowledge')
    def knowledge():
        return render_template('knowledge.html')

    @app.route('/consult')
    def consult():
        return render_template('consult.html')

    @app.route('/achievement-content')
    def achievement_content():
        return render_template('achievement.html')

    @app.route('/calendar-content')
    def calendar_content():
        return render_template('calendar.html')

    @app.route('/export-content')
    def export_content():
        return render_template('export.html')

    @app.route('/assessment-content')
    def assessment_content():
        return render_template('assessment.html')

    @app.route('/emotion-content')
    def emotion_content():
        return render_template('emotion.html')

    @app.route('/ai-assessment-content')
    def ai_assessment_content():
        return render_template('ai-assessment.html')

    @app.route('/eye-tracking-content')
    def eye_tracking_content():
        return render_template('eye-tracking.html')

    @app.route('/focus-plan-content')
    def focus_plan_content():
        return render_template('focus-plan.html')

    @app.route('/focus-reset-content')
    def focus_reset_content():
        return render_template('focus-reset.html')

    @app.route('/adaptive-training-content')
    def adaptive_training_content():
        response = make_response(render_template('adaptive-training.html'))
        response.headers['Cache-Control'] = 'no-store, max-age=0'
        response.headers['Pragma'] = 'no-cache'
        return response

    @app.route('/parent-observations-content')
    def parent_observations_content():
        return render_template('parent-observations.html')

    @app.route('/parent-goals-content')
    def parent_goals_content():
        return render_template('parent-goals.html')

    @app.route('/family-messages-content')
    def family_messages_content():
        return render_template('family-messages.html')

    @app.route('/reminder-content')
    def reminder_content():
        try:
            return render_template('reminder.html')
        except Exception:
            return "<h2>提醒模块开发中...</h2>"


def register_error_handlers(app):
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({'success': False, 'error': 'Not Found', 'path': request.path}), 404

    @app.errorhandler(500)
    def server_error(e):
        traceback.print_exc()
        return jsonify({'success': False, 'error': 'Internal Server Error', 'detail': str(e)}), 500

    @app.errorhandler(413)
    def too_large(e):
        return jsonify({'success': False, 'error': '图片太大，请压缩后再上传'}), 413


app = create_app()


if __name__ == '__main__':
    print("\n" + "=" * 52)
    print("  FocusGuard 专注力训练系统  v2.0 (升级版)")
    print("  访问地址:  http://localhost:5002")
    print("  测试账号:  test / 123456")
    print("=" * 52 + "\n")
    app.run(host='0.0.0.0', port=5002, debug=True)
