import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'focusguard_dev_key')
    DATABASE_PATH = os.getenv('DATABASE_PATH', os.path.join(os.path.dirname(__file__), 'instance', 'focusguard.db'))
    PORT = int(os.getenv('PORT', '5002'))

    BAIDU_API_KEY = os.getenv('BAIDU_API_KEY', '')
    BAIDU_SECRET_KEY = os.getenv('BAIDU_SECRET_KEY', '')

    SESSION_PERMANENT = False
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
