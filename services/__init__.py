__all__ = ['FaceService', 'EyeTrackingService']


def __getattr__(name):
    # Keep the package import light. FaceService loads Ultralytics and writes
    # its own config; importing EyeTrackingService must not depend on that.
    if name == 'FaceService':
        from .face_service import FaceService
        return FaceService
    if name == 'EyeTrackingService':
        from .eye_tracking_service import EyeTrackingService
        return EyeTrackingService
    raise AttributeError(name)
