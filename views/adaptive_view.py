from flask import Blueprint, jsonify, request

from services.adaptive_training_service import AdaptiveTrainingService


adaptive_bp = Blueprint('adaptive_training', __name__)
adaptive_service = AdaptiveTrainingService()


@adaptive_bp.route('/api/adaptive-training/start', methods=['POST'])
def adaptive_start():
    data = request.get_json(silent=True) or {}
    return jsonify(adaptive_service.start(data.get('target_duration', 60)))


@adaptive_bp.route('/api/adaptive-training/observe', methods=['POST'])
def adaptive_observe():
    data = request.get_json(silent=True) or {}
    session_id = data.get('session_id')
    if not session_id:
        return jsonify({'success': False, 'message': '缺少自适应训练会话'}), 400
    return jsonify(adaptive_service.observe(session_id, data))


@adaptive_bp.route('/api/adaptive-training/stop', methods=['POST'])
def adaptive_stop():
    data = request.get_json(silent=True) or {}
    session_id = data.get('session_id')
    if not session_id:
        return jsonify({'success': False, 'message': '缺少自适应训练会话'}), 400
    return jsonify(adaptive_service.stop(session_id))


@adaptive_bp.route('/api/adaptive-training/reset', methods=['POST'])
def adaptive_reset():
    data = request.get_json(silent=True) or {}
    adaptive_service.reset(data.get('session_id'))
    return jsonify({'success': True})


def register_views(app):
    app.register_blueprint(adaptive_bp)
