import base64
import threading
import time

import cv2


class CameraCaptureService:
    _instance = None
    _instance_lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, '_initialized'):
            return
        self._initialized = True
        self._capture = None
        self._lock = threading.RLock()
        self._device_index = 0
        self._last_frame_at = 0

    def start(self, device_index=0):
        with self._lock:
            if self._capture is not None and self._capture.isOpened():
                return {'success': True, 'already_running': True}
            self._release_unlocked()
            self._device_index = max(0, int(device_index or 0))
            backends = [cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY]
            for backend in backends:
                capture = cv2.VideoCapture(self._device_index, backend)
                if capture.isOpened():
                    capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                    capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    ok, _ = capture.read()
                    if ok:
                        self._capture = capture
                        self._last_frame_at = time.monotonic()
                        return {
                            'success': True,
                            'device_index': self._device_index,
                            'backend': int(backend),
                        }
                capture.release()
            return {
                'success': False,
                'message': '本机摄像头无法打开，可能被其他程序占用或 Windows 摄像头权限未开放',
            }

    def frame(self):
        with self._lock:
            if self._capture is None or not self._capture.isOpened():
                started = self.start(self._device_index)
                if not started.get('success'):
                    return started
            ok, frame = self._capture.read()
            if not ok or frame is None:
                return {'success': False, 'message': '摄像头当前没有返回画面'}
            self._last_frame_at = time.monotonic()
            encoded, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 78])
            if not encoded:
                return {'success': False, 'message': '摄像头画面编码失败'}
            image = 'data:image/jpeg;base64,' + base64.b64encode(buffer).decode('ascii')
            height, width = frame.shape[:2]
            return {
                'success': True,
                'image': image,
                'width': int(width),
                'height': int(height),
                'captured_at': round(self._last_frame_at, 3),
            }

    def stop(self):
        with self._lock:
            self._release_unlocked()
            return {'success': True}

    def status(self):
        with self._lock:
            running = self._capture is not None and self._capture.isOpened()
            return {
                'success': True,
                'running': running,
                'device_index': self._device_index,
            }

    def _release_unlocked(self):
        if self._capture is not None:
            self._capture.release()
            self._capture = None


camera_capture_service = CameraCaptureService()
