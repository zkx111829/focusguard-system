from flask import jsonify, request, Blueprint, session
from services.face_service import FaceService
from services.eye_tracking_service import EyeTrackingService
from services.camera_capture_service import camera_capture_service
from services.camera_access import is_private_or_loopback
import traceback
import numpy as np

ai_bp = Blueprint('ai', __name__)


def get_services():
    baidu_api = ai_bp.app.config.get('BAIDU_API_KEY', '') if hasattr(ai_bp, 'app') else ''
    baidu_secret = ''
    try:
        import os
        baidu_api = os.environ.get('BAIDU_API_KEY', '')
        baidu_secret = os.environ.get('BAIDU_SECRET_KEY', '')
    except Exception:
        pass
    face = FaceService(baidu_api_key=baidu_api, baidu_secret_key=baidu_secret)
    eye = EyeTrackingService()
    return face, eye


_face_svc = None
_eye_svc = None


def _camera_local_only():
    # LAN access is required when the application is opened through a private
    # address such as 10.x.x.x. Public addresses remain blocked.
    host = (request.host or '').split(':', 1)[0].strip('[]').lower()
    if host == 'localhost':
        return is_private_or_loopback(request.remote_addr)
    return is_private_or_loopback(host) and is_private_or_loopback(request.remote_addr)


def face_service():
    global _face_svc
    if _face_svc is None:
        import os
        _face_svc = FaceService(
            baidu_api_key=os.environ.get('BAIDU_API_KEY', ''),
            baidu_secret_key=os.environ.get('BAIDU_SECRET_KEY', '')
        )
    return _face_svc


def eye_service():
    global _eye_svc
    if _eye_svc is None:
        _eye_svc = EyeTrackingService()
    return _eye_svc


def resolve_tracking_id(data=None, create=False):
    data = data or {}
    tracking_id = data.get('tracking_id') or request.args.get('tracking_id')
    if tracking_id:
        return tracking_id
    tracking_id = session.get('eye_tracking_id')
    if not tracking_id and create:
        tracking_id = eye_service().start()
        session['eye_tracking_id'] = tracking_id
    return tracking_id


@ai_bp.route('/api/detect-face', methods=['POST'])
def detect_face():
    data = request.json or {}
    image_base64 = data.get('image')
    if not image_base64:
        return jsonify({'error': '没有图片数据'}), 400

    try:
        result = face_service().detect(image_base64, prefer_baidu=True)
        if result:
            info_map = {
                '开心': ('😊', '✨ 状态极佳！适合挑战高难度训练！'),
                '微笑': ('😊', '👍 状态良好，继续保持！'),
                '平静': ('😐', '😐 状态平稳，适合进行专注力训练。'),
                '疲劳': ('😴', '💤 建议休息5分钟，喝点水再继续。'),
                '低落': ('😢', '📌 稍微有点分心，休息一下再继续。'),
                '生气': ('😠', '📌 情绪有点波动，深呼吸调整一下。'),
            }
            emotion = result.get('emotion', '平静')
            icon, advice = info_map.get(emotion, ('🎯', '👍 专注状态不错，保持这个节奏~'))
            return jsonify({
                'success': True,
                'emotion': emotion,
                'focus_score': result.get('focus_score', 70),
                'advice': advice,
                'icon': icon,
                'face_rect': result.get('face_rect'),
                'source': result.get('source')
            })
        return jsonify({
            'success': False,
            'error': '未检测到有效人脸，未生成模拟结果',
        }), 422
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@ai_bp.route('/api/detect-face-landmarks', methods=['POST'])
def detect_face_landmarks():
    data = request.json or {}
    image_base64 = data.get('image')
    if not image_base64:
        return jsonify({'error': '没有图片数据'}), 400

    try:
        result = face_service().detect(image_base64, prefer_baidu=True)
        if result:
            return jsonify({
                'success': True,
                'landmarks': result.get('landmarks', []),
                'mouth_angle': result.get('mouth_angle', 0),
                'eye_openness': result.get('eye_openness', 50),
                'focus_score': result.get('focus_score', 70),
                'emotion': result.get('emotion', '平静'),
                'expression': result.get('expression', 'none'),
                'face_rect': result.get('face_rect'),
                'source': result.get('source')
            })
        return jsonify({'error': '未检测到人脸', 'no_face': True}), 400
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@ai_bp.route('/api/yolo-face', methods=['POST'])
def yolo_face_detect():
    data = request.json or {}
    image_base64 = data.get('image')
    if not image_base64:
        return jsonify({'error': '没有图片数据'}), 400

    try:
        result = face_service().detect(image_base64, prefer_baidu=False)
        if result:
            yolo_res = face_service().detect_yolo(image_base64)
            if yolo_res:
                result['yolo_confidence'] = yolo_res.get('confidence')
            return jsonify({**result, 'success': True})
        return jsonify({'error': '未检测到人脸', 'no_face': True}), 400
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@ai_bp.route('/api/eye-tracking', methods=['POST'])
def eye_tracking():
    data = request.get_json(silent=True) or {}
    if not data or not data.get('image'):
        return jsonify({'error': '无图片'}), 400
    try:
        tracking_id = resolve_tracking_id(data, create=True)
        result = eye_service().process_frame(data['image'], tracking_id)
        result['tracking_id'] = tracking_id
        return jsonify(result)
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@ai_bp.route('/api/eye-tracking/start', methods=['POST'])
def eye_tracking_start():
    tracking_id = eye_service().start()
    session['eye_tracking_id'] = tracking_id
    return jsonify({'success': True, 'tracking_id': tracking_id})


@ai_bp.route('/api/eye-tracking/stop', methods=['POST'])
def eye_tracking_stop():
    data = request.get_json(silent=True) or {}
    tracking_id = resolve_tracking_id(data)
    if not tracking_id:
        return jsonify({'success': False, 'message': '当前没有追踪会话'})
    return jsonify(eye_service().stop(tracking_id))


@ai_bp.route('/api/eye-tracking/reset', methods=['POST'])
def eye_tracking_reset():
    data = request.get_json(silent=True) or {}
    tracking_id = resolve_tracking_id(data)
    eye_service().reset(tracking_id)
    session.pop('eye_tracking_id', None)
    return jsonify({'success': True})


@ai_bp.route('/api/eye-tracking/report', methods=['GET'])
def eye_tracking_report():
    tracking_id = resolve_tracking_id()
    if not tracking_id:
        return jsonify({'success': False, 'message': '尚未开始眼动追踪'})
    return jsonify(eye_service().generate_report(tracking_id))


@ai_bp.route('/api/eye-tracking-test', methods=['GET'])
def eye_tracking_test():
    from services.media_pipe_service import mp_service
    return jsonify({
        'status': 'ok',
        'engine': 'mediapipe-face-landmarker',
        'model_ready': mp_service is not None,
        'face_cascade': face_service().face_cascade is not None,
    })


@ai_bp.route('/api/camera/start', methods=['POST'])
def camera_start():
    if not _camera_local_only():
        return jsonify({'success': False, 'message': '摄像头回传仅允许本机或私有局域网访问'}), 403
    data = request.get_json(silent=True) or {}
    return jsonify(camera_capture_service.start(data.get('device_index', 0)))


@ai_bp.route('/api/camera/frame', methods=['GET'])
def camera_frame():
    if not _camera_local_only():
        return jsonify({'success': False, 'message': '摄像头回传仅允许本机或私有局域网访问'}), 403
    return jsonify(camera_capture_service.frame())


@ai_bp.route('/api/camera/stop', methods=['POST'])
def camera_stop():
    if not _camera_local_only():
        return jsonify({'success': False, 'message': '摄像头回传仅允许本机或私有局域网访问'}), 403
    return jsonify(camera_capture_service.stop())


@ai_bp.route('/api/camera/status', methods=['GET'])
def camera_status():
    if not _camera_local_only():
        return jsonify({'success': False, 'message': '摄像头回传仅允许本机或私有局域网访问'}), 403
    return jsonify(camera_capture_service.status())


def register_views(app):
    app.register_blueprint(ai_bp)
