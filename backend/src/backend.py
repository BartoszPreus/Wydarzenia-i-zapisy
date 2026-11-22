import os

import psycopg
from psycopg.rows import dict_row
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

class RegistrationCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    email: str = Field(
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )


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
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


def get_connection():
    return psycopg.connect(
        host="db",
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=2,
        row_factory=dict_row
    )

@app.get("/api/events")
def get_events():
    with get_connection() as conn:
         return conn.execute("""
            SELECT id, title, description, starts_at, location, address, city, capacity
            FROM events
            ORDER BY starts_at
        """).fetchall()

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


@app.post("/api/events/{event_id}/registrations", status_code=201)
def create_registration(event_id: int, data: RegistrationCreate):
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
            INSERT INTO registrations (event_id, name, email)
            VALUES (%s, %s, %s)
            RETURNING id, event_id, name, email
            """,
            (event_id, data.name, data.email),
        ).fetchone()
    return registration

@app.delete("/api/registrations/{registration_id}")
def delete_registration(registration_id: int):
    with get_connection() as conn:
        registration = conn.execute(
            """
            DELETE FROM registrations
            WHERE id = %s
            RETURNING id
            """,
            (registration_id,),
        ).fetchone()

    if registration is None:
        raise HTTPException(
            status_code=404,
            detail="Nie znaleziono zapisu",
        )

    return {"message": "Zapis anulowany"}

@app.get("/health")
def health():
    try:
        with get_connection() as conn:
            conn.execute("SET LOCAL statement_timeout = '1s'")

            conn.execute("""
                SELECT id, title, description, starts_at,
                       location, address, city, capacity
                FROM events
                LIMIT 1
            """).fetchone()

            conn.execute("""
                SELECT id, event_id, name, email
                FROM registrations
                LIMIT 1
            """).fetchone()

    except psycopg.Error:
        return JSONResponse(
            status_code=503,
            content={"status": "error"},
        )

    return {"status": "ok"}