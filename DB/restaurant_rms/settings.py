# restaurant_rms/settings.py

from pathlib import Path
import os

# ==========================
# BASIC CONFIG
# ==========================

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = "change-this-secret-key-to-something-secure"

DEBUG = True

ALLOWED_HOSTS = []


# ==========================
# INSTALLED APPS
# ==========================

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    # Your RMS app
    "restaurant",
]


# ==========================
# MIDDLEWARE
# ==========================

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# ==========================
# URLS / WSGI
# ==========================

ROOT_URLCONF = "restaurant_rms.urls"

WSGI_APPLICATION = "restaurant_rms.wsgi.application"


# ==========================
# TEMPLATES
# ==========================

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",

        # Put your global templates folder here:
        "DIRS": [BASE_DIR / "templates"],

        "APP_DIRS": True,

        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]


# ==========================
# DATABASE (POSTGRESQL)
# ==========================

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "restaurant_db",      # <-- change to your DB name
        "USER": "postgres",           # <-- your PostgreSQL username
        "PASSWORD": "areeba",   # <-- your PostgreSQL password
        "HOST": "localhost",
        "PORT": "5432",
    }
}


# ==========================
# CUSTOM USER MODEL
# ==========================

AUTH_USER_MODEL = "restaurant.User"


# ==========================
# PASSWORD VALIDATION
# ==========================

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
]


# ==========================
# INTERNATIONALIZATION
# ==========================

LANGUAGE_CODE = "en-us"

TIME_ZONE = "Asia/Karachi"

USE_I18N = True

USE_TZ = True


# ==========================
# STATIC FILES
# ==========================

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"     # for collectstatic (deployment)
STATICFILES_DIRS = [
    BASE_DIR / "static",                   # your dev static folder
]


# ==========================
# MEDIA FILES (optional but ready)
# ==========================

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"


# ==========================
# DEFAULT PRIMARY KEY TYPE
# ==========================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ==========================
# LOGIN REDIRECTS
# ==========================
LOGIN_URL = 'restaurant:login'
LOGIN_REDIRECT_URL = 'restaurant:dashboard'
LOGOUT_REDIRECT_URL = 'restaurant:login'

APPEND_SLASH = True
