from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from functools import lru_cache

from fastapi import Depends, FastAPI

from notifications_server.auth import verify_internal_dispatch_request
from notifications_server.config import Settings, get_settings
from notifications_server.firebase import get_firestore_client
from notifications_server.repositories import FirestoreRepository
from notifications_server.schemas import (
    DeviceRegistrationRequest,
    DeviceRegistrationResponse,
    DeviceUnregisterRequest,
    DispatchResponse,
)
from notifications_server.services import FcmNotificationSender, NotificationDispatchService

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@lru_cache(maxsize=1)
def get_repository() -> FirestoreRepository:
    settings = get_settings()
    return FirestoreRepository(db=get_firestore_client(), settings=settings)


@lru_cache(maxsize=1)
def get_dispatch_service() -> NotificationDispatchService:
    settings = get_settings()
    return NotificationDispatchService(
        repository=get_repository(),
        settings=settings,
        sender=FcmNotificationSender(),
    )


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_settings()
    yield


app = FastAPI(title="Image Voca Notification Server", lifespan=lifespan)


@app.get("/healthz")
def healthz(settings: Settings = Depends(get_settings)) -> dict:
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.environment,
    }


@app.post("/v1/devices/register", response_model=DeviceRegistrationResponse)
def register_device(
    payload: DeviceRegistrationRequest,
    service: NotificationDispatchService = Depends(get_dispatch_service),
) -> DeviceRegistrationResponse:
    record = service.register_device(
        uid=payload.uid,
        token=payload.fcmToken,
        platform=payload.platform,
        app_version=payload.appVersion,
    )
    return DeviceRegistrationResponse(
        status="registered",
        uid=payload.uid,
        tokenId=record.token_id,
        enabled=record.enabled,
    )


@app.post("/v1/devices/unregister", response_model=DeviceRegistrationResponse)
def unregister_device(
    payload: DeviceUnregisterRequest,
    service: NotificationDispatchService = Depends(get_dispatch_service),
) -> DeviceRegistrationResponse:
    token_id = service.unregister_device(uid=payload.uid, token=payload.fcmToken)
    return DeviceRegistrationResponse(
        status="unregistered",
        uid=payload.uid,
        tokenId=token_id,
        enabled=False,
    )


@app.post(
    "/internal/dispatch/due-users",
    response_model=DispatchResponse,
    dependencies=[Depends(verify_internal_dispatch_request)],
)
def dispatch_due_users(
    service: NotificationDispatchService = Depends(get_dispatch_service),
) -> DispatchResponse:
    return DispatchResponse.model_validate(service.dispatch_due_users())
