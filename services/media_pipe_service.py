import cv2
import mediapipe as mp
import numpy as np
import os
import threading
import binascii
import time

BaseOptions = mp.tasks.BaseOptions
FaceLandmarker = mp.tasks.vision.FaceLandmarker
FaceLandmarkerOptions = mp.tasks.vision.FaceLandmarkerOptions
VisionRunningMode = mp.tasks.vision.RunningMode

class MediaPipeFaceService:
    def __init__(self):
        model_path = os.path.join(os.path.dirname(__file__), '..', 'face_landmarker.task')
        self._download_model(model_path)
        options = FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=model_path),
            running_mode=VisionRunningMode.VIDEO,
            num_faces=1,
            min_face_detection_confidence=0.60,
            min_face_presence_confidence=0.60,
            min_tracking_confidence=0.60,
            output_face_blendshapes=True,
            output_facial_transformation_matrixes=True,
        )
        self.landmarker = FaceLandmarker.create_from_options(options)
        self._process_lock = threading.Lock()
        self._last_video_timestamp_ms = -1

    def _download_model(self, path):
        if os.path.exists(path):
            return
        import urllib.request
        url = 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'
        print(f"[MediaPipe] downloading model to {path}")
        urllib.request.urlretrieve(url, path)

    def process(self, image_base64, include_annotation=False):
        # MediaPipe's image landmarker is not safe to call concurrently. Requests
        # from several camera panels used to race here and mix the same smoother.
        with self._process_lock:
            return self._process_unlocked(image_base64, include_annotation)

    def _process_unlocked(self, image_base64, include_annotation=False):
        import base64
        img_str = image_base64.split(',')[1] if ',' in image_base64 else image_base64
        img_str = ''.join(img_str.split())
        img_str += '=' * (-len(img_str) % 4)
        try:
            img_data = base64.b64decode(img_str, validate=False)
        except (binascii.Error, ValueError):
            return None
        np_arr = np.frombuffer(img_data, np.uint8)
        img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        if img is None:
            return None

        h, w = img.shape[:2]
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        timestamp_ms = max(
            self._last_video_timestamp_ms + 1,
            int(time.monotonic() * 1000),
        )
        self._last_video_timestamp_ms = timestamp_ms
        result = self.landmarker.detect_for_video(mp_img, timestamp_ms)

        if not result.face_landmarks:
            return None

        lm = result.face_landmarks[0]
        blendshape_scores = {}
        if result.face_blendshapes:
            blendshape_scores = {
                category.category_name: float(category.score)
                for category in result.face_blendshapes[0]
            }

        LEFT_EYE = [33, 160, 158, 133, 153, 144]
        RIGHT_EYE = [362, 385, 387, 263, 373, 380]
        MOUTH = [13, 14, 78, 308]
        NOSE, CHIN, FOREHEAD = 1, 152, 10

        def dist(a, b):
            return np.sqrt((a.x - b.x) ** 2 + (a.y - b.y) ** 2)

        def ear(idx):
            p = [lm[i] for i in idx]
            return (dist(p[1], p[5]) + dist(p[2], p[4])) / (2 * dist(p[0], p[3]))

        def mar():
            p = [lm[i] for i in MOUTH]
            d = dist(p[2], p[3])
            return dist(p[0], p[1]) / d if d > 0 else 0

        left_ear = ear(LEFT_EYE)
        right_ear = ear(RIGHT_EYE)
        avg_ear = (left_ear + right_ear) / 2
        mouth_open = mar()

        # The iris landmarks are available when the 478-point face model is
        # loaded. They provide a camera-relative gaze signal, unlike the old
        # implementation which only measured head pose and eye openness.
        gaze_horizontal = 0.0
        gaze_vertical = 0.0
        gaze_available = len(lm) >= 478
        if gaze_available:
            def iris_offset(iris_idx, inner_idx, outer_idx, upper_idx, lower_idx):
                inner = lm[inner_idx]
                outer = lm[outer_idx]
                upper = lm[upper_idx]
                lower = lm[lower_idx]
                center_x = (inner.x + outer.x) / 2
                center_y = (upper.y + lower.y) / 2
                eye_width = max(dist(inner, outer), 1e-6)
                eye_height = max(dist(upper, lower), 1e-6)
                iris = lm[iris_idx]
                return (
                    float((iris.x - center_x) / eye_width),
                    float((iris.y - center_y) / eye_height),
                )

            right_iris = iris_offset(468, 33, 133, 159, 145)
            left_iris = iris_offset(473, 362, 263, 386, 374)
            gaze_horizontal = (right_iris[0] + left_iris[0]) / 2
            gaze_vertical = (right_iris[1] + left_iris[1]) / 2

        blink_left = blendshape_scores.get('eyeBlinkLeft')
        blink_right = blendshape_scores.get('eyeBlinkRight')
        blink_available = blink_left is not None and blink_right is not None
        blink_blend = (
            (blink_left + blink_right) / 2
            if blink_available else 0.0
        )

        look_up = (
            blendshape_scores.get('eyeLookUpLeft', 0.0)
            + blendshape_scores.get('eyeLookUpRight', 0.0)
        ) / 2
        look_down = (
            blendshape_scores.get('eyeLookDownLeft', 0.0)
            + blendshape_scores.get('eyeLookDownRight', 0.0)
        ) / 2
        look_left = (
            blendshape_scores.get('eyeLookOutRight', 0.0)
            + blendshape_scores.get('eyeLookInLeft', 0.0)
        ) / 2
        look_right = (
            blendshape_scores.get('eyeLookOutLeft', 0.0)
            + blendshape_scores.get('eyeLookInRight', 0.0)
        ) / 2
        gaze_blend_available = any(
            name in blendshape_scores
            for name in ('eyeLookUpLeft', 'eyeLookDownLeft', 'eyeLookInLeft', 'eyeLookOutLeft')
        )
        gaze_blend_horizontal = (look_right - look_left) / 2
        gaze_blend_vertical = (look_down - look_up) / 2

        nose = lm[NOSE]
        chin_pt = lm[CHIN]
        fore = lm[FOREHEAD]
        le_x = (lm[33].x + lm[133].x) / 2
        le_y = (lm[33].y + lm[133].y) / 2
        re_x = (lm[362].x + lm[263].x) / 2
        re_y = (lm[362].y + lm[263].y) / 2
        le = type('P', (), {'x': le_x, 'y': le_y})()
        re = type('P', (), {'x': re_x, 'y': re_y})()
        eye_dist = dist(le, re)
        face_h = dist(fore, chin_pt)

        roll = np.degrees(np.arctan2(re_y - le_y, re_x - le_x))
        yaw = ((nose.x - (le_x + re_x) / 2) / eye_dist) * 45 if eye_dist > 0 else 0
        pitch = ((nose.y - (fore.y + chin_pt.y) / 2) / face_h) * 45 if face_h > 0 else 0

        # Keep this service responsible for measuring, not judging. Attention
        # classification belongs to EyeTrackingService where each user's
        # neutral baseline and temporal state are known.
        eye_openness = int(np.clip(avg_ear / 0.32 * 100, 0, 100))
        raw_focus = eye_openness

        xs = [point.x for point in lm]
        ys = [point.y for point in lm]
        pad_x = max(0.01, (max(xs) - min(xs)) * 0.06)
        pad_y = max(0.01, (max(ys) - min(ys)) * 0.06)
        face_rect = {
            'x': int(max(0, min(xs) - pad_x) * w),
            'y': int(max(0, min(ys) - pad_y) * h),
            'w': int(min(1, max(xs) - min(xs) + 2 * pad_x) * w),
            'h': int(min(1, max(ys) - min(ys) + 2 * pad_y) * h),
        }
        face_area_ratio = (face_rect['w'] * face_rect['h']) / max(1, w * h)

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        brightness = float(np.mean(gray))
        crop = gray[
            max(0, face_rect['y']):min(h, face_rect['y'] + face_rect['h']),
            max(0, face_rect['x']):min(w, face_rect['x'] + face_rect['w']),
        ]
        sharpness_source = crop if crop.size else gray
        sharpness = float(cv2.Laplacian(sharpness_source, cv2.CV_64F).var())
        brightness_score = float(np.clip(100 - abs(brightness - 132) * 0.9, 0, 100))
        sharpness_score = float(np.clip((sharpness - 20) / 3.2, 0, 100))
        if face_area_ratio < 0.08:
            face_size_score = float(np.clip((face_area_ratio - 0.02) / 0.06 * 100, 0, 100))
        elif face_area_ratio <= 0.36:
            face_size_score = 100.0
        else:
            face_size_score = float(np.clip(100 - (face_area_ratio - 0.36) * 220, 0, 100))
        landmark_quality = 100.0 if gaze_available else 72.0
        frame_quality = int(round(
            brightness_score * 0.25
            + sharpness_score * 0.38
            + face_size_score * 0.29
            + landmark_quality * 0.08
        ))

        annotated_b64 = None
        if include_annotation:
            annotated = img.copy()
            color = (74, 154, 106)
            for lmi in lm:
                px, py = int(lmi.x * w), int(lmi.y * h)
                cv2.circle(annotated, (px, py), 1, color, -1)

            label = f'EAR:{avg_ear:.3f} Gaze:{gaze_horizontal:+.2f},{gaze_vertical:+.2f}'
            cv2.putText(annotated, label, (int(nose.x * w) + 8, int(nose.y * h) - 25),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.35, color, 1, cv2.LINE_AA)
            ok, buf = cv2.imencode('.jpg', annotated, [cv2.IMWRITE_JPEG_QUALITY, 85])
            annotated_b64 = base64.b64encode(buf).decode('ascii') if ok else None

        return {
            'face_detected': True,
            'focus_score': raw_focus,
            'raw_focus': raw_focus,
            'eye_openness': eye_openness,
            'avg_ear': round(float(avg_ear), 3),
            'left_ear': round(float(left_ear), 3),
            'right_ear': round(float(right_ear), 3),
            'gaze_horizontal': round(gaze_horizontal, 4),
            'gaze_vertical': round(gaze_vertical, 4),
            'gaze_available': gaze_available,
            'gaze_blend_horizontal': round(float(gaze_blend_horizontal), 4),
            'gaze_blend_vertical': round(float(gaze_blend_vertical), 4),
            'gaze_blend_available': gaze_blend_available,
            'blink_left': round(float(blink_left), 4) if blink_available else 0.0,
            'blink_right': round(float(blink_right), 4) if blink_available else 0.0,
            'blink_blend': round(float(blink_blend), 4),
            'blink_available': blink_available,
            'mouth_openness': round(float(mouth_open), 3),
            'roll': round(float(roll), 1),
            'yaw': round(float(yaw), 1),
            'pitch': round(float(pitch), 1),
            'face_rect': face_rect,
            'face_area_ratio': round(float(face_area_ratio), 4),
            'brightness': round(brightness, 1),
            'sharpness': round(sharpness, 1),
            'frame_quality': frame_quality,
            'pose_matrix_available': bool(result.facial_transformation_matrixes),
            'tracking_mode': 'video',
            'annotated': annotated_b64,
        }

    def reset(self):
        return None


mp_service = MediaPipeFaceService()
