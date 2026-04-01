from __future__ import annotations

from functools import lru_cache

import firebase_admin
from firebase_admin import credentials, firestore

from notifications_server.config import get_settings


@lru_cache(maxsize=1)
def get_firebase_app():
    settings = get_settings()
    if firebase_admin._apps:
        return firebase_admin.get_app()

    if settings.firebase_credentials_path:
        credential = credentials.Certificate(settings.firebase_credentials_path)
    else:
        credential = credentials.ApplicationDefault()

    return firebase_admin.initialize_app(credential)


@lru_cache(maxsize=1)
def get_firestore_client():
    app = get_firebase_app()
    return firestore.client(app=app)
