
import os
import psycopg
from fastapi import FastAPI
from psycopg.rows import dict_row



app = FastAPI()

@app.get("/api/events")
def get_events():
    with psycopg.connect(
        os.environ["DATABASE_URL"],
        row_factory=dict_row,
    ) as connection:
        result = connection.execute(
            "SELECT id, title, description, city FROM events ORDER BY id"
        )

        events = result.fetchall()

    return events
