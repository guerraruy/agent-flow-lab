import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import httpx2
import psycopg
from test_live_budget import await_status, mock_responses, policy
from test_live_budget import settings as settings
from test_simulation import ORIGIN, payload, serve
from test_simulation import database as database

from app.integrations.telegram import FakeTelegram, TelegramBot, TelegramSettings

CONFIG = TelegramSettings("fake-webhook-secret-for-local-tests", 42, 42)
AUTH = {"X-Telegram-Bot-Api-Secret-Token": CONFIG.secret}
FIELDS = {
    "full_name": "Ada <Owner>",
    "company": "/enable & Partners",
    "linkedin": "https://it.linkedin.com/in/ada-owner?tracking=test",
}
LIVE = {**payload(), "locale": "it", "mode": "live"}


def owner_update(number, command, *, user=CONFIG.owner, chat=CONFIG.chat):
    return {
        "update_id": number,
        "message": {
            "message_id": number,
            "date": int(datetime.now(UTC).timestamp()),
            "chat": {"type": "private", "id": chat},
            "from": {"id": user},
            "text": command,
        },
    }


def decision(number, data, *, user=CONFIG.owner):
    update = owner_update(number, "")
    update["callback_query"] = {
        "id": str(number),
        "data": data,
        "from": {"id": user},
        "message": update.pop("message"),
    }
    return update


def install_bot(monkeypatch, bot):
    @asynccontextmanager
    async def local_bot():
        yield CONFIG, bot

    monkeypatch.setattr("app.main.telegram_from_env", local_bot)


def test_approval_owner_commands_and_live_policy(database, settings, monkeypatch):
    outbound = []
    provider_calls = []
    edits = 0

    async def transport(request):
        nonlocal edits
        assert request.url.host == "api.telegram.org"
        method = request.url.path.split("/")[-1]
        data = json.loads(request.content)
        outbound.append((method, data))
        if method == "editMessageText":
            edits += 1
            if edits == 1:
                return httpx2.Response(502, json={"ok": False})
        return httpx2.Response(200, json={"ok": True, "result": True})

    bot = TelegramBot(
        httpx2.AsyncClient(transport=httpx2.MockTransport(transport)), "fixture:token"
    )
    install_bot(monkeypatch, bot)
    mock_responses(monkeypatch, policy(), provider_calls)
    with (
        serve() as url,
        httpx2.Client(base_url=url, headers={"Origin": ORIGIN}) as visitor,
        httpx2.Client(base_url=url, headers={"Origin": ORIGIN}) as other,
        httpx2.Client(base_url=url) as owner,
    ):

        def webhook(update, headers=AUTH):
            return owner.post("/webhooks/telegram", json=update, headers=headers)

        def command(number, name, contains):
            assert webhook(owner_update(number, name)).status_code == 200
            assert contains in outbound[-1][1]["text"]
            return outbound[-1][1]["text"]

        assert visitor.get("/access/status").status_code == 401
        assert visitor.post("/session").status_code == 204
        assert other.post("/session").status_code == 204
        assert (
            visitor.post(
                "/access/requests",
                json=FIELDS,
                headers={"Origin": "https://other.invalid"},
            ).status_code
            == 403
        )
        assert (
            visitor.post(
                "/access/requests",
                json={
                    **FIELDS,
                    "linkedin": "https://linkedin.com.attacker.invalid/in/ada",
                },
            ).status_code
            == 422
        )
        created = visitor.post("/access/requests", json=FIELDS)
        assert created.status_code == 201
        assert created.json()["notification"] == "sent"
        assert visitor.post("/access/requests", json=FIELDS).status_code == 409
        assert visitor.get("/access/status").json()["state"] == "pending"
        assert other.get("/access/status").json()["state"] == "none"
        method, notification = outbound.pop()
        assert method == "sendMessage" and notification["chat_id"] == CONFIG.chat
        assert "<code>Ada &lt;Owner&gt;</code>" in notification["text"]
        assert "<code>/enable &amp; Partners</code>" in notification["text"]
        assert "https://www.linkedin.com/in/ada-owner" in notification["text"]
        assert "5 runs, USD 0.25" in notification["text"]
        approve, reject = notification["reply_markup"]["inline_keyboard"][0]
        assert [approve["text"], reject["text"]] == ["Approve", "Reject"]
        assert webhook(decision(1, approve["callback_data"]), {}).status_code == 403
        assert (
            webhook(decision(1, approve["callback_data"], user=12)).status_code == 403
        )
        assert webhook(owner_update(2, "/enable", chat=12)).status_code == 403
        assert not outbound
        command(3, "/requests", "Ada &lt;Owner&gt;")
        assert webhook(decision(4, approve["callback_data"] + "bad")).status_code == 200
        assert visitor.get("/access/status").json()["state"] == "pending"

        approve_update = decision(5, approve["callback_data"])
        # Decision committed even though the message edit failed.
        assert webhook(approve_update).status_code == 502
        approval = visitor.get("/access/status").json()
        assert approval["state"] == "approved"
        assert approval["grant"]["remaining_executions"] == 5
        assert "available_usd" not in approval["grant"]
        assert "budget_usd" not in approval["proposed"]
        assert approval["workflow_denials"]["customer_support"] == "live_disabled"
        assert webhook(approve_update).status_code == 200
        assert webhook(decision(6, reject["callback_data"])).status_code == 200
        assert "\nDecision: Approved\n" in outbound[-1][1]["text"]
        assert outbound[-1][1]["reply_markup"] == {"inline_keyboard": []}
        assert visitor.post("/runs", json=LIVE).json()["reason"] == "live_disabled"
        assert not provider_calls

        command(7, "/enable", "Live enabled")
        assert other.post("/runs", json=LIVE).json()["reason"] == "grant_unavailable"
        denials = visitor.get("/access/status").json()["workflow_denials"]
        assert denials["customer_support"] is None
        run = visitor.post("/runs", json=LIVE)
        assert run.status_code == 202
        await_status(visitor, run.json()["id"], "completed")
        assert provider_calls
        assert other.get(f"/runs/{run.json()['id']}").status_code == 404
        assert webhook(approve_update).status_code == 200
        remaining = visitor.get("/access/status").json()["grant"]
        assert remaining["remaining_executions"] == 4
        assert remaining["expires_at"] == approval["grant"]["expires_at"]
        with psycopg.connect(database) as conn:
            assert conn.execute(
                "SELECT count(*) FROM access_grants WHERE session_id = ("
                "SELECT session_id FROM access_requests WHERE id = %s)",
                (approve["callback_data"].split(":")[1],),
            ).fetchone() == (1,)

        with psycopg.connect(database) as conn:
            conn.execute("UPDATE app_settings SET monthly_budget_usd = 0")
        assert visitor.post("/runs", json=LIVE).json()["reason"] == "live_access_limit"
        with psycopg.connect(database) as conn:
            conn.execute("UPDATE app_settings SET monthly_budget_usd = 5")
        command(8, "/status", "Live switch: enabled")
        command(9, "/usage", "Outstanding run reservations: 0")
        grants = command(10, "/access", "4 runs")
        grant_id = grants.split("/revoke <code>")[1].split("</code>")[0]
        command(11, "/disable", "Live disabled")
        # A redelivery of the earlier enable must not undo the disable.
        assert webhook(owner_update(7, "/enable")).status_code == 200
        assert visitor.post("/runs", json=LIVE).json()["reason"] == "live_disabled"
        command(12, "/enable", "Live enabled")
        command(13, f"/revoke {grant_id}", "Access revoked")
        assert visitor.get("/access/status").json()["state"] == "revoked"
        assert visitor.post("/runs", json=LIVE).json()["reason"] == "grant_unavailable"
        command(14, "/disable", "Live disabled")


def test_failed_notification_retry_and_rejection(database, settings, monkeypatch):
    fake = FakeTelegram(failures={"sendMessage"})
    install_bot(monkeypatch, fake)
    monkeypatch.setattr("app.main.ProtectedOpenAI.from_env", lambda _: None)
    with (
        serve() as url,
        httpx2.Client(base_url=url, headers={"Origin": ORIGIN}) as visitor,
    ):
        assert visitor.post("/session").status_code == 204
        created = visitor.post("/access/requests", json=FIELDS)
        assert created.status_code == 201
        assert created.json()["state"] == "pending"
        assert created.json()["notification"] == "unconfirmed"
        assert created.json()["retry_at"] and not created.json()["retry_ready"]
        assert visitor.post("/access/requests/retry").status_code == 409
        reject = fake.calls[-1][1]["reply_markup"]["inline_keyboard"][0][1]
        request_id = reject["callback_data"].split(":")[1]
        with psycopg.connect(database) as conn:
            conn.execute(
                "UPDATE access_requests SET notified_at = now() - interval '2 minutes' "
                "WHERE id = %s",
                (request_id,),
            )
        fake.failures.clear()
        retried = visitor.post("/access/requests/retry")
        assert retried.json()["notification"] == "sent"
        assert visitor.post("/access/requests/retry").status_code == 409
        assert (
            visitor.post(
                "/webhooks/telegram",
                headers=AUTH,
                json=decision(20, reject["callback_data"]),
            ).status_code
            == 200
        )
        assert visitor.get("/access/status").json()["state"] == "rejected"
        assert visitor.post("/access/requests", json=FIELDS).status_code == 429
        assert (
            visitor.post(
                "/webhooks/telegram", headers=AUTH, json=owner_update(21, "/enable")
            ).status_code
            == 200
        )
        assert "Live enablement refused" in fake.calls[-1][1]["text"]
        assert visitor.get("/health").json()["live_enabled"] is False
        run = visitor.post("/runs", json=payload())
        assert run.status_code == 202
        await_status(visitor, run.json()["id"], "completed")
