"""Authenticated webhook. Run exactly one live Uvicorn worker."""
import asyncio
import hashlib
import hmac
import json
import re
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import PlainTextResponse
from app.config import Settings
from app.handover import initialize, receive, record_status
from app.whatsapp import send_one, recover_interrupted


@asynccontextmanager
async def lifespan(app):
    app.state.settings = Settings.from_env()
    if app.state.settings.mode == "live":
        initialize()
        recover_interrupted()

        async def worker():
            while True:
                try:
                    result = await asyncio.to_thread(send_one, app.state.settings)
                    await asyncio.sleep(0.15 if result else 1)
                except Exception:
                    # Do not put applicant data or credentials in logs.
                    print("Outbox worker error; review locally.", flush=True)
                    await asyncio.sleep(5)

        task = asyncio.create_task(worker())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
    else:
        yield


app = FastAPI(title="MigrantKG", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health():
    return {"status":"ok", "mode":app.state.settings.mode}


@app.get("/webhook")
def verify(request: Request):
    s = app.state.settings
    if s.mode != "live":
        raise HTTPException(403)
    q = request.query_params
    if q.get("hub.mode") == "subscribe" and hmac.compare_digest(q.get("hub.verify_token",""), s.verify_token):
        return PlainTextResponse(q.get("hub.challenge",""))
    raise HTTPException(403)


def check_signature(raw, signature, secret):
    expected = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return bool(secret and signature and hmac.compare_digest(expected, signature))


def process_payload(payload, settings):
    if payload.get("object") != "whatsapp_business_account":
        return
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            if change.get("field") != "messages":
                continue
            value = change.get("value", {})
            if str(value.get("metadata", {}).get("phone_number_id")) != settings.phone_number_id:
                continue
            for m in value.get("messages", []):
                sender = str(m.get("from",""))
                if not re.fullmatch(r"[1-9][0-9]{6,14}",sender) or not m.get("id"):
                    continue
                text = m.get("text",{}).get("body") if m.get("type") == "text" else None
                receive(m["id"], sender, text, int(m["timestamp"]), settings.manager)
            for status in value.get("statuses", []):
                record_status(status.get("id"),status.get("status"))


@app.post("/webhook")
async def webhook(request: Request):
    s = app.state.settings
    if s.mode != "live":
        raise HTTPException(403)
    raw = await request.body()
    if len(raw) > 2_000_000:
        raise HTTPException(413)
    if not check_signature(raw,request.headers.get("X-Hub-Signature-256"),s.app_secret):
        raise HTTPException(403)
    try:
        payload = json.loads(raw)
    except (ValueError,TypeError):
        raise HTTPException(400)
    await asyncio.to_thread(process_payload,payload,s)
    return {"ok":True}
