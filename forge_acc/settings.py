import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.getenv('DJANGO_DEBUG') == 'True'
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY')
ALLOWED_HOSTS = os.getenv('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')

INSTALLED_APPS = [
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.staticfiles',
    'acc_issues'
]
MIDDLEWARE = [
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware'
]
ROOT_URLCONF = 'forge_acc.urls'

# We don't need templates for this API-only project
TEMPLATES = []
WSGI_APPLICATION = 'forge_acc.wsgi.application'
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3'
    }
}
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
TIME_ZONE = os.getenv('REPORT_TIMEZONE')
USE_I18N = False
USE_TZ = True
STATIC_URL = 'static/'

# Autodesk Forge Configuration
FORGE_CLIENT_ID = os.getenv('FORGE_CLIENT_ID')
FORGE_CLIENT_RATE_LIMIT = int(os.getenv('FORGE_CLIENT_RATE_LIMIT')) #seconds to wait for next request
FORGE_CLIENT_SECRET = os.getenv('FORGE_CLIENT_SECRET')
FORGE_CALLBACK_URL = os.getenv('FORGE_CALLBACK_URL')
FORGE_BASE_URL = os.getenv('FORGE_BASE_URL')
ACC_ACCOUNT_ID = os.getenv('ACC_ACCOUNT_ID')
ACC_TARGET_PROJECT_NAME = os.getenv('ACC_TARGET_PROJECT_NAME')
REPORT_OUTPUT_DIR = os.getenv('REPORT_OUTPUT_DIR')
os.makedirs(REPORT_OUTPUT_DIR, exist_ok=True)

# Default primary key field type
# https://docs.djangoproject.com/en/5.0/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Cache Configuration
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'unique-snowflake',
    }
}