import json
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt
import psycopg
import redis
from fastapi import Depends, FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError
from prometheus_client import Counter
from prometheus_fastapi_instrumentator import Instrumentator
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict, Field, field_validator


# --- Modele danych (walidacja JSON) ---

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class RegistrationData(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(max_length=255, pattern=EMAIL_PATTERN)


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(max_length=255, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=15, max_length=128)

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, value):
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("email", mode="before")
    @classmethod
    def clean_email(cls, value):
        if isinstance(value, str):
            return value.strip().lower()
        return value


class UserLogin(BaseModel):
    email: str = Field(max_length=255, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def clean_email(cls, value):
        if isinstance(value, str):
            return value.strip().lower()
        return value


# --- Konfiguracja aplikacji ---

password_hasher = PasswordHash.recommended()
dummy_password_hash = password_hasher.hash(secrets.token_urlsafe(32))

JWT_SECRET = os.environ.get("JWT_SECRET") or secrets.token_urlsafe(32)
bearer_scheme = HTTPBearer(auto_error=False)

app = FastAPI()


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request, exc):
    return JSONResponse(
        status_code=400,
        content={"detail": "Nieprawidłowe dane wejściowe"},
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)

# --- Metryki dla Prometheusa (moduł 3) ---

Instrumentator(
    should_group_status_codes=False,
    excluded_handlers=["/metrics", "/health"],
).instrument(app).expose(app, include_in_schema=False)

LOGIN_ATTEMPTS = Counter(
    "app_login_attempts_total",
    "Liczba prób logowania",
    ["result"],
)


# --- Redis ---

redis_client = redis.Redis(host="redis", decode_responses=True)

EVENTS_CACHE_SECONDS = int(os.environ.get("EVENTS_CACHE_SECONDS", "30"))
LOGIN_MAX_ATTEMPTS = int(os.environ.get("LOGIN_MAX_ATTEMPTS", "5"))
LOGIN_BLOCK_SECONDS = int(os.environ.get("LOGIN_BLOCK_SECONDS", "60"))


# --- Funkcje pomocnicze ---

def get_connection():
    return psycopg.connect(
        host="db",
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=2,
        row_factory=dict_row,
    )


def add_history(conn, action, actor_user_id, registration_id=None,
                target_user_id=None, old_data=None, new_data=None):
    conn.execute(
        """
        INSERT INTO history (registration_id, target_user_id, actor_user_id,
                             action, old_data, new_data)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (
            registration_id,
            target_user_id,
            actor_user_id,
            action,
            Jsonb(old_data) if old_data is not None else None,
            Jsonb(new_data) if new_data is not None else None,
        ),
    )


def add_login_alert(email, user, failed_attempts):
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO alerts (alert_type, email, user_id, failed_attempts)
            VALUES ('login_bruteforce', %s, %s, %s)
            """,
            (email, user["id"] if user is not None else None, failed_attempts),
        )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
):
    auth_error = HTTPException(
        status_code=401,
        detail="Brak lub nieprawidłowy token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise auth_error
    try:
        payload = jwt.decode(
            credentials.credentials,
            JWT_SECRET,
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )
        user_id = int(payload["sub"])
    except (InvalidTokenError, ValueError, TypeError):
        raise auth_error

    with get_connection() as conn:
        user = conn.execute(
            "SELECT id, name, email FROM users WHERE id = %s",
            (user_id,),
        ).fetchone()
    if user is None:
        raise auth_error
    return user


# --- Wydarzenia ---

@app.get("/api/events")
def get_events():
    cached = redis_client.get("events")
    if cached is not None:
        return json.loads(cached)

    with get_connection() as conn:
        events = conn.execute(
            """
            SELECT id, title, description, starts_at,
                   location, address, city, capacity
            FROM events
            ORDER BY starts_at
            """
        ).fetchall()

    redis_client.set(
        "events",
        json.dumps(jsonable_encoder(events)),
        ex=EVENTS_CACHE_SECONDS,
    )
    return events


@app.get("/api/events/{event_id}")
def get_event(event_id: int):
    with get_connection() as conn:
        event = conn.execute(
            """
            SELECT id, title, description, starts_at,
                   location, address, city, capacity
            FROM events
            WHERE id = %s
            """,
            (event_id,),
        ).fetchone()

    if event is None:
        raise HTTPException(
            status_code=404,
            detail="Nie znaleziono wydarzenia",
        )
    return event


# --- Konta ---

@app.post("/api/auth/register", status_code=201)
def register_user(data: UserCreate):
    hashed_password = password_hasher.hash(data.password)
    with get_connection() as conn:
        user = conn.execute(
            """
            INSERT INTO users (name, email, password_hash)
            VALUES (%s, %s, %s)
            ON CONFLICT (email) DO NOTHING
            RETURNING id, name, email
            """,
            (data.name, data.email, hashed_password),
        ).fetchone()
        if user is None:
            raise HTTPException(
                status_code=409,
                detail="Konto z takim adresem email już istnieje",
            )
        add_history(
            conn,
            "created",
            actor_user_id=user["id"],
            target_user_id=user["id"],
            new_data=dict(user),
        )
    return user


@app.post("/api/auth/login")
def login_user(data: UserLogin):
    failures_key = f"login_failures:{data.email}"
    failures = redis_client.get(failures_key)
    if failures is not None and int(failures) >= LOGIN_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=429,
            detail="Za dużo nieudanych prób logowania. Spróbuj ponownie później.",
        )

    with get_connection() as conn:
        user = conn.execute(
            "SELECT id, password_hash FROM users WHERE email = %s",
            (data.email,),
        ).fetchone()

    stored_hash = (
        user["password_hash"] if user is not None else dummy_password_hash
    )
    password_valid = password_hasher.verify(data.password, stored_hash)
    if user is None or not password_valid:
        LOGIN_ATTEMPTS.labels(result="failure").inc()
        failures = redis_client.incr(failures_key)
        if failures == 1:
            redis_client.expire(failures_key, LOGIN_BLOCK_SECONDS)
        if failures == LOGIN_MAX_ATTEMPTS:
            add_login_alert(data.email, user, failures)
        raise HTTPException(
            status_code=401,
            detail="Nieprawidłowy email lub hasło",
            headers={"WWW-Authenticate": "Bearer"},
        )
    LOGIN_ATTEMPTS.labels(result="success").inc()
    redis_client.delete(failures_key)

    token = jwt.encode(
        {
            "sub": str(user["id"]),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=30),
        },
        JWT_SECRET,
        algorithm="HS256",
    )
    return {"access_token": token, "token_type": "bearer"}


@app.get("/api/auth/me")
def get_me(user: dict = Depends(get_current_user)):
    return user


# --- Zgłoszenia ---

@app.get("/api/registrations")
def get_my_registrations(user: dict = Depends(get_current_user)):
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT r.id, r.event_id, r.user_id, r.name, r.email,
                   e.title AS event_title
            FROM registrations AS r
            JOIN events AS e ON e.id = r.event_id
            WHERE r.user_id = %s AND r.deleted_at IS NULL
            ORDER BY r.id DESC
            """,
            (user["id"],),
        ).fetchall()


@app.post("/api/events/{event_id}/registrations", status_code=201)
def create_registration(
    event_id: int,
    data: RegistrationData,
    user: dict = Depends(get_current_user),
):
    with get_connection() as conn:
        event = conn.execute(
            "SELECT id FROM events WHERE id = %s",
            (event_id,),
        ).fetchone()
        if event is None:
            raise HTTPException(
                status_code=404,
                detail="Nie znaleziono wydarzenia",
            )

        registration = conn.execute(
            """
            INSERT INTO registrations (event_id, user_id, name, email)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (event_id, user_id) WHERE deleted_at IS NULL
            DO NOTHING
            RETURNING id, event_id, user_id, name, email
            """,
            (event_id, user["id"], data.name, data.email),
        ).fetchone()
        if registration is None:
            raise HTTPException(
                status_code=409,
                detail="Jesteś już zapisany na to wydarzenie",
            )

        add_history(
            conn,
            "created",
            actor_user_id=user["id"],
            registration_id=registration["id"],
            new_data=dict(registration),
        )
    return registration


@app.put("/api/registrations/{registration_id}")
def update_registration(
    registration_id: int,
    data: RegistrationData,
    user: dict = Depends(get_current_user),
):
    with get_connection() as conn:
        old_registration = conn.execute(
            """
            SELECT id, event_id, user_id, name, email
            FROM registrations
            WHERE id = %s AND user_id = %s AND deleted_at IS NULL
            FOR UPDATE
            """,
            (registration_id, user["id"]),
        ).fetchone()
        if old_registration is None:
            raise HTTPException(
                status_code=404,
                detail="Nie znaleziono zapisu",
            )

        registration = conn.execute(
            """
            UPDATE registrations
            SET name = %s, email = %s
            WHERE id = %s
            RETURNING id, event_id, user_id, name, email
            """,
            (data.name, data.email, registration_id),
        ).fetchone()

        add_history(
            conn,
            "updated",
            actor_user_id=user["id"],
            registration_id=registration["id"],
            old_data=dict(old_registration),
            new_data=dict(registration),
        )
    return registration


@app.delete("/api/registrations/{registration_id}")
def delete_registration(
    registration_id: int,
    user: dict = Depends(get_current_user),
):
    with get_connection() as conn:
        registration = conn.execute(
            """
            UPDATE registrations
            SET deleted_at = CURRENT_TIMESTAMP
            WHERE id = %s AND user_id = %s AND deleted_at IS NULL
            RETURNING id, event_id, user_id, name, email
            """,
            (registration_id, user["id"]),
        ).fetchone()
        if registration is None:
            raise HTTPException(
                status_code=404,
                detail="Nie znaleziono zapisu",
            )

        add_history(
            conn,
            "deleted",
            actor_user_id=user["id"],
            registration_id=registration["id"],
            old_data=dict(registration),
        )
    return {"message": "Zapis anulowany"}


# --- Historia zmian (KM3) ---

HISTORY_SELECT = """
    SELECT h.id, h.registration_id, e.title AS event_title,
           h.action, h.changed_at,
           h.actor_user_id, u.name AS actor_name,
           u.email AS actor_email, h.old_data, h.new_data
    FROM history AS h
    JOIN registrations AS r ON r.id = h.registration_id
    JOIN events AS e ON e.id = r.event_id
    JOIN users AS u ON u.id = h.actor_user_id
"""


@app.get("/api/registrations/history")
def get_my_registrations_history(user: dict = Depends(get_current_user)):
    with get_connection() as conn:
        return conn.execute(
            HISTORY_SELECT + """
            WHERE r.user_id = %s
            ORDER BY h.changed_at DESC, h.id DESC
            """,
            (user["id"],),
        ).fetchall()


@app.get("/api/registrations/{registration_id}/history")
def get_registration_history(
    registration_id: int,
    user: dict = Depends(get_current_user),
):
    with get_connection() as conn:
        registration = conn.execute(
            "SELECT id FROM registrations WHERE id = %s AND user_id = %s",
            (registration_id, user["id"]),
        ).fetchone()
        if registration is None:
            raise HTTPException(
                status_code=404,
                detail="Nie znaleziono zapisu",
            )

        return conn.execute(
            HISTORY_SELECT + """
            WHERE h.registration_id = %s
            ORDER BY h.changed_at, h.id
            """,
            (registration_id,),
        ).fetchall()


# --- Health ---

@app.get("/health")
def health():
    try:
        with get_connection() as conn:
            conn.execute("SET LOCAL statement_timeout = '1s'")
            conn.execute(
                """
                SELECT id, title, description, starts_at,
                       location, address, city, capacity
                FROM events
                LIMIT 1
                """
            ).fetchone()
            conn.execute(
                """
                SELECT id, event_id, user_id, name, email, deleted_at
                FROM registrations
                LIMIT 1
                """
            ).fetchone()
            conn.execute(
                """
                SELECT id, name, email, password_hash, created_at
                FROM users
                LIMIT 1
                """
            ).fetchone()
            conn.execute(
                """
                SELECT id, registration_id, target_user_id, actor_user_id,
                       action, changed_at, old_data, new_data
                FROM history
                LIMIT 1
                """
            ).fetchone()
    except psycopg.Error:
        return JSONResponse(
            status_code=503,
            content={"status": "error"},
        )

    return {"status": "ok"}
