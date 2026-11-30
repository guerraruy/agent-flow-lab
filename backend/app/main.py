import os
from typing import Literal

import psycopg
from fastapi import FastAPI, Response
from pydantic import BaseModel

app = FastAPI(title="AgentFlow Lab API")


class Health(BaseModel):
    status: Literal["ok", "unavailable"]
    database: Literal["ok", "unavailable"]
    live_enabled: Literal[False] = False


def check_database() -> None:
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3) as connection:
        connection.execute("SELECT 1").fetchone()


@app.get("/health", responses={503: {"model": Health}})
def health(response: Response) -> Health:
    try:
        check_database()
    except KeyError, psycopg.Error:
        response.status_code = 503
        return Health(status="unavailable", database="unavailable")
    return Health(status="ok", database="ok")
