import base64
import time
import requests
import numpy as np
import cv2

try:
    from ultralytics import YOLO
    _YOLO_AVAILABLE = True
except ImportError:
    _YOLO_AVAILABLE = False


def _encode_img(img):
    ok, buf = cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        return None
    return base64.b64encode(buf).decode('ascii')


class FaceService:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, baidu_api_key='', baidu_secret_key='', yolo_path='yolov8n.pt'):
        if hasattr(self, '_initialized'):
            return
        self._initialized = True
        self.baidu_api_key = baidu_api_key
        self.baidu_secret_key = baidu_secret_key
        self.baidu_token = None
        self.baidu_token_expire = 0
        self._smooth = {'focus': [], 'eye': [], 'smile': []}
        self._window = 5

        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        self.smile_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_smile.xml'
        )
        self.eye_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_eye.xml'
        )

        self.yolo_model = None
        if _YOLO_AVAILABLE:
            try:
                self.yolo_model = YOLO(yolo_path)
                print("[FaceService] YOLOv8 模型加载成功")
            except Exception as e:
                print(f"[FaceService] YOLOv8 加载失败: {e}")

        print("[FaceService] 初始化完成")

    def decode_image(self, image_base64):
        img_str = image_base64.split(',')[1] if ',' in image_base64 else image_base64
        try:
            img_data = base64.b64decode(img_str, validate=False)
        except Exception:
            padding = 4 - (len(img_str) % 4)
            if padding != 4:
                img_str += '=' * padding
            img_data = base64.b64decode(img_str, validate=False)
        np_arr = np.frombuffer(img_data, np.uint8)
        return cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    def detect_local(self, image_base64):
        img = self.decode_image(image_base64)
        if img is None:
            return None, {'error': '图片解码失败'}

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)
        faces = self.face_cascade.detectMultiScale(
            gray, 1.08, 3, minSize=(30, 30),
            flags=cv2.CASCADE_SCALE_IMAGE
        )

        if len(faces) == 0:
            annotated = img.copy()
            h, w = annotated.shape[:2]
            cv2.putText(annotated, 'No face detected', (10, h//2),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            return None, {'annotated': _encode_img(annotated)}

        faces = sorted(faces, key=lambda f: f[2] * f[3], reverse=True)
        x, y, w, h = faces[0]
        face_roi = gray[y:y + h, x:x + w]

        eyes = self.eye_cascade.detectMultiScale(
            face_roi, 1.05, 5, minSize=(10, 10)
        )
        eye_count = len(eyes)
        eye_area_total = 0
        for ex, ey, ew, eh in eyes:
            eye_area_total += ew * eh
        face_area_in_roi = w * h
        eye_area_ratio = eye_area_total / face_area_in_roi if face_area_in_roi > 0 else 0
        eye_openness = int(min(95, max(15, eye_area_ratio * 800 + 25)))

        smiles = self.smile_cascade.detectMultiScale(face_roi, 1.3, 20)
        smile_intensity = 15
        if len(smiles) > 0:
            total_area = sum(sw * sh for sx, sy, sw, sh in smiles)
            smile_area_ratio = total_area / face_area_in_roi
            smile_intensity = int(min(85, max(15, smile_area_ratio * 400 + 20)))

        face_area_ratio = (w * h) / (img.shape[0] * img.shape[1])
        face_size_score = int(min(100, max(20, 200 * face_area_ratio + 30)))

        focus_score = int(
            smile_intensity * 0.35 +
            eye_openness * 0.45 +
            face_size_score * 0.20
        )
        focus_score = max(20, min(98, focus_score))

        self._smooth['focus'].append(focus_score)
        self._smooth['eye'].append(eye_openness)
        self._smooth['smile'].append(smile_intensity)
        for k in self._smooth:
            if len(self._smooth[k]) > self._window:
                self._smooth[k].pop(0)

        def _avg(arr):
            return int(sum(arr) / len(arr)) if arr else 0

        focus_smooth = _avg(self._smooth['focus'])
        eye_smooth = _avg(self._smooth['eye'])
        smile_smooth = _avg(self._smooth['smile'])

        if smile_smooth > 55:
            emotion = '开心'
        elif smile_smooth > 35:
            emotion = '微笑'
        elif eye_smooth < 35:
            emotion = '疲劳'
        else:
            emotion = '平静'

        color = (74, 154, 106) if focus_smooth >= 70 else \
                (196, 154, 74) if focus_smooth >= 50 else (196, 106, 106)
        annotated = img.copy()
        tl = max(2, min(annotated.shape[:2]) // 80)
        cv2.rectangle(annotated, (x, y), (x + w, y + h), color, tl)
        label = f'Focus: {focus_smooth}%'
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        cv2.rectangle(annotated, (x, y - th - 8), (x + tw + 8, y), color, -1)
        cv2.putText(annotated, label, (x + 4, y - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)

        landmarks = [
            {'x': x + w * 0.2, 'y': y + h * 0.2},
            {'x': x + w * 0.8, 'y': y + h * 0.2},
            {'x': x + w * 0.5, 'y': y + h * 0.45},
            {'x': x + w * 0.35, 'y': y + h * (0.60 if smile_smooth > 40 else 0.68)},
            {'x': x + w * 0.65, 'y': y + h * (0.60 if smile_smooth > 40 else 0.68)},
            {'x': x + w * 0.5, 'y': y + h * 0.8},
        ]

        result = {
            'landmarks': landmarks,
            'mouth_angle': smile_smooth,
            'eye_openness': eye_smooth,
            'focus_score': focus_smooth,
            'emotion': emotion,
            'face_rect': {'x': int(x), 'y': int(y), 'w': int(w), 'h': int(h)},
            'source': 'opencv',
            'annotated': _encode_img(annotated),
            'raw_metrics': {
                'eye_area_ratio': round(eye_area_ratio, 4),
                'smile_area_ratio': round(smile_area_ratio, 4) if len(smiles) > 0 else 0,
                'face_area_ratio': round(face_area_ratio, 4),
                'eye_count': eye_count,
                'raw_eye_openness': eye_openness,
                'raw_smile_intensity': smile_intensity,
                'raw_face_size_score': face_size_score,
                'raw_focus': focus_score
            }
        }
        return result, None

    def detect_yolo(self, image_base64):
        if self.yolo_model is None:
            return None
        try:
            img = self.decode_image(image_base64)
            if img is None:
                return None
            results = self.yolo_model(img, verbose=False)
            for r in results:
                boxes = r.boxes
                for box in boxes:
                    cls_id = int(box.cls[0])
                    cls_name = r.names[cls_id]
                    if cls_name == 'person':
                        x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                        conf = float(box.conf[0])
                        return {
                            'face_rect': {'x': x1, 'y': y1, 'w': x2 - x1, 'h': y2 - y1},
                            'confidence': round(conf, 3),
                            'source': 'yolov8'
                        }
        except Exception as e:
            print(f"[FaceService] YOLO 检测失败: {e}")
        return None

    def get_baidu_token(self):
        if self.baidu_token and time.time() < self.baidu_token_expire - 60:
            return self.baidu_token
        if not self.baidu_api_key or not self.baidu_secret_key:
            return None
        try:
            url = f"https://aip.baidubce.com/oauth/2.0/token?grant_type=client_credentials&client_id={self.baidu_api_key}&client_secret={self.baidu_secret_key}"
            resp = requests.post(url, timeout=10)
            data = resp.json()
            self.baidu_token = data.get('access_token')
            self.baidu_token_expire = time.time() + data.get('expires_in', 2592000)
            return self.baidu_token
        except Exception as e:
            print(f"[FaceService] 获取百度 token 失败: {e}")
            return None

    def detect_baidu(self, image_base64):
        token = self.get_baidu_token()
        if not token:
            return None
        try:
            url = f"https://aip.baidubce.com/rest/2.0/face/v3/detect?access_token={token}"
            payload = {
                "image": image_base64,
                "image_type": "BASE64",
                "face_field": "landmark,expression,emotion,beauty,age,gender"
            }
            headers = {'Content-Type': 'application/json'}
            resp = requests.post(url, headers=headers, json=payload, timeout=10)
            data = resp.json()
            if data.get('error_code') == 0 and data['result'].get('face_list'):
                face = data['result']['face_list'][0]
                emotion_type = face.get('emotion', {}).get('type', 'neutral')
                expression_type = face.get('expression', {}).get('type', 'none')
                emotion_map = {
                    'happy': '开心', 'sad': '低落', 'angry': '生气',
                    'fear': '紧张', 'surprise': '惊讶', 'neutral': '平静', 'disgust': '厌恶'
                }
                emotion_cn = emotion_map.get(emotion_type, '平静')

                base_score = {
                    'happy': 85, 'surprise': 78, 'neutral': 72,
                    'fear': 55, 'sad': 50, 'angry': 45, 'disgust': 40
                }.get(emotion_type, 70)
                if expression_type in ('smile',):
                    base_score += 8
                elif expression_type == 'laugh':
                    base_score += 15

                landmarks = face.get('landmark', [])
                points = [{'x': lm['x'], 'y': lm['y']} for lm in landmarks]
                mouth_angle = 0
                left_mouth = right_mouth = None
                eye_top = eye_bottom = None
                for lm in landmarks:
                    n = lm.get('name', '')
                    if n == 'mouth_left_corner': left_mouth = lm
                    if n == 'mouth_right_corner': right_mouth = lm
                    if n == 'left_eye_top': eye_top = lm
                    if n == 'left_eye_bottom': eye_bottom = lm
                if left_mouth and right_mouth:
                    dx = right_mouth['x'] - left_mouth['x']
                    dy = right_mouth['y'] - left_mouth['y']
                    mouth_angle = round(np.degrees(np.arctan2(dy, dx)), 1)
                eye_openness = 50
                if eye_top and eye_bottom:
                    eye_openness = max(20, min(100, abs(eye_top['y'] - eye_bottom['y']) * 2))

                loc = face.get('location', {})
                return {
                    'face_rect': {
                        'x': int(loc.get('left', 0)),
                        'y': int(loc.get('top', 0)),
                        'w': int(loc.get('width', 0)),
                        'h': int(loc.get('height', 0))
                    },
                    'landmarks': points,
                    'mouth_angle': mouth_angle,
                    'eye_openness': round(eye_openness, 1),
                    'focus_score': max(35, min(98, base_score)),
                    'emotion': emotion_cn,
                    'expression': expression_type,
                    'age': face.get('age'),
                    'gender': face.get('gender', {}).get('type'),
                    'source': 'baidu'
                }
        except Exception as e:
            print(f"[FaceService] 百度检测失败: {e}")
        return None

    def detect(self, image_base64, prefer_baidu=True):
        if prefer_baidu:
            baidu_res = self.detect_baidu(image_base64)
            if baidu_res:
                return baidu_res

        local_res, err = self.detect_local(image_base64)
        if local_res:
            if self.yolo_model:
                yolo_res = self.detect_yolo(image_base64)
                if yolo_res:
                    local_res['yolo_confidence'] = yolo_res.get('confidence')
            return local_res

        return None

