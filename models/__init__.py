# models/__init__.py
from .user import UserModel
from .training_record import TrainingRecordModel
from .message import MessageModel
from .knowledge import KnowledgeModel

__all__ = ['UserModel', 'TrainingRecordModel', 'MessageModel', 'KnowledgeModel']