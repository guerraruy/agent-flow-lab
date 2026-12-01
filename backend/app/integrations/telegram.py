"""Private Telegram Bot API transport and an in-memory local test double."""

import logging
import os
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Protocol

import httpx2

logger = logging.getLogger(__name__)


class Notifier(Protocol):
    async def call(self, method: str, **payload: object) -> bool: ...


@dataclass(frozen=True)
class TelegramSettings:
    secret: str
    owner: int
    chat: int


@dataclass
class FakeTelegram:
    calls: list[tuple[str, dict[str, object]]] = field(default_factory=list)
    failures: set[str] = field(default_factory=set)

    async def call(self, method: str, **payload: object) -> bool:
        self.calls.append((method, payload))
        return method not in self.failures


class TelegramBot:
    def __init__(self, client: httpx2.AsyncClient, token: str) -> None:
        self.client = client
        self.url = f"https://api.telegram.org/bot{token}"

    async def call(self, method: str, **payload: object) -> bool:
        try:
            response = await self.client.post(f"{self.url}/{method}", json=payload)
            data = response.json()
            if isinstance(data, dict):
                if response.is_success and data.get("ok") is True:
                    return True
                # A redelivered decision may already have updated the message.
                if method == "editMessageText" and data.get("error_code") == 400:
                    description = data.get("description")
                    if isinstance(description, str) and description.startswith(
                        "Bad Request: message is not modified"
                    ):
                        return True
        except httpx2.HTTPError, ValueError:
            pass
        logger.warning("Telegram %s could not be confirmed", method)
        return False


@asynccontextmanager
async def telegram_from_env() -> AsyncIterator[
    tuple[TelegramSettings, Notifier] | None
]:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    secret = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
    owner = os.getenv("TELEGRAM_OWNER_USER_ID", "")
    chat = os.getenv("TELEGRAM_OWNER_CHAT_ID", "")
    if not any((token, secret, owner, chat)):
        yield None
        return
    if not (
        re.fullmatch(r"[0-9]{1,20}:[A-Za-z0-9_-]{20,128}", token)
        and re.fullmatch(r"[A-Za-z0-9_-]{32,256}", secret)
        and re.fullmatch(r"[1-9][0-9]{0,15}", owner)
        and re.fullmatch(r"[1-9][0-9]{0,15}", chat)
    ):
        logger.warning("Invalid or incomplete private Telegram configuration")
        yield None
        return

    # HTTPX INFO logs complete URLs, including Telegram's token path. Low-level
    # HTTP traces can include request details. Keep both out of application logs.
    for name in ("httpx2", "httpcore2"):
        logging.getLogger(name).setLevel(logging.WARNING)
    client = httpx2.AsyncClient(
        timeout=4,
        trust_env=False,
        follow_redirects=False,
        limits=httpx2.Limits(max_connections=4, max_keepalive_connections=2),
    )
    async with client:
        yield (
            TelegramSettings(secret, int(owner), int(chat)),
            TelegramBot(client, token),
        )
