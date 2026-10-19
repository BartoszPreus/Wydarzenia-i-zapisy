import os

import psycopg
from psycopg.rows import dict_row
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(CORSMiddleware, allow_origins=["*"])

def get_connection():
    return psycopg.connect(
        host="db",
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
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