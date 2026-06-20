import os


def _env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


class Config():
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-change-me')

class DevelopmentConfig(Config):
    DEBUG = _env_bool('FLASK_DEBUG', True)
    MYSQL_HOST = os.environ.get('MYSQL_HOST', 'localhost')
    MYSQL_USER = os.environ.get('MYSQL_USER', 'root')
    MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', '')
    MYSQL_DB = os.environ.get('MYSQL_DB', 'administracion_los_andes')

config = {
    'development': DevelopmentConfig
}
