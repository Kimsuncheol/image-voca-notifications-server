from __future__ import annotations

import secrets

from fastapi import Depends, HTTPException, Request, status
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from notifications_server.config import Settings, get_settings


def verify_internal_dispatch_request(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    authorization = request.headers.get("Authorization", "")
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token.")

    raw_token = authorization.removeprefix("Bearer ").strip()
    if settings.internal_dispatch_token and secrets.compare_digest(raw_token, settings.internal_dispatch_token):
        return

    if not settings.scheduler_audience:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Scheduler audience is not configured.",
        )

    try:
        claims = id_token.verify_oauth2_token(
            raw_token,
            google_requests.Request(),
            audience=settings.scheduler_audience,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid scheduler token.") from exc

    token_email = claims.get("email")
    if settings.scheduler_service_account_email and token_email != settings.scheduler_service_account_email:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Scheduler identity is not allowed.")
