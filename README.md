# image-voca-notifications-server

FastAPI notification service for Firebase Cloud Messaging and Firestore-backed vocabulary delivery.

## Endpoints

- `GET /healthz`
- `POST /v1/devices/register`
- `POST /v1/devices/unregister`
- `POST /internal/dispatch/due-users`

## Environment

Required Firebase and course configuration:

- `GOOGLE_APPLICATION_CREDENTIALS` or `FIREBASE_CREDENTIALS_PATH`
- `PUBLIC_COURSE_PATH_CSAT`
- `PUBLIC_COURSE_PATH_IELTS`
- `PUBLIC_COURSE_PATH_OPIC`
- `PUBLIC_COURSE_PATH_TOEFL`
- `PUBLIC_COURSE_PATH_TOEIC`
- `PUBLIC_COURSE_PATH_TOEIC_SPEAKING`
- `PUBLIC_COURSE_PATH_COLLOCATION`
- `PUBLIC_COURSE_PATH_TOEFL_IELTS`
- `PUBLIC_COURSE_PATH_JLPT_N1`
- `PUBLIC_COURSE_PATH_JLPT_N2`
- `PUBLIC_COURSE_PATH_JLPT_N3`
- `PUBLIC_COURSE_PATH_JLPT_N4`
- `PUBLIC_COURSE_PATH_JLPT_N5`

Optional runtime configuration:

- `COURSE_ITEMS_SUBCOLLECTION=words`
- `USERS_COLLECTION=users`
- `NOTIFICATION_LOGS_COLLECTION=notification_logs`
- `DISPATCH_PAGE_SIZE=100`
- `DISPATCH_BATCH_SIZE=5`
- `COURSE_CACHE_TTL_SECONDS=300`
- `SCHEDULER_AUDIENCE=<cloud-run-url-or-custom-audience>`
- `SCHEDULER_SERVICE_ACCOUNT_EMAIL=<scheduler-service-account-email>`
- `INTERNAL_DISPATCH_TOKEN=<optional-local-dev-token>`

## Local Run

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

## Testing

```bash
pytest
```

## Cloud Run

- Deploy the container to Cloud Run.
- Configure Cloud Scheduler to hit `POST /internal/dispatch/due-users` every 5 minutes.
- Use an OIDC token from the Scheduler service account and set `SCHEDULER_AUDIENCE`.

## Assumption

Vocabulary items are read from a fixed subcollection under each `PUBLIC_COURSE_PATH_*` document. The default subcollection name is `words`, configurable via `COURSE_ITEMS_SUBCOLLECTION`.
