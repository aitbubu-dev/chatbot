"""WhatsApp Cloud API transport, window-aware persistent outbox."""
import re
import time
import uuid
import httpx
from app.handover import transaction, window_open, record_status_in, ref


def next_message(settings):
    with transaction() as c:
        rows = c.execute("SELECT * FROM outbound_messages WHERE state IN ('queued','blocked') ORDER BY id").fetchall()
        for row in rows:
            msg = dict(row)
            opened = window_open(c, msg["recipient"])
            template = not opened and msg["kind"] == "hr_alert" and bool(settings.hr_template)
            if not opened and not template:
                # Only ticket-specific alerts and answers should wait for a new inbound message.
                state = "blocked" if msg["kind"] in {"hr_reply","hr_alert"} else "expired"
                if msg["state"] != state:
                    c.execute("UPDATE outbound_messages SET state=? WHERE id=?", (state, msg["id"]))
                continue
            c.execute("UPDATE outbound_messages SET state='sending',error=NULL WHERE id=?", (msg["id"],))
            msg["template"] = template
            return msg
    return None


def settle(msg, state, wa_id=None, error=None):
    with transaction() as c:
        c.execute("UPDATE outbound_messages SET state=?,wa_id=?,error=? WHERE id=?",
                  (state,wa_id,error,msg["id"]))
        if wa_id:
            receipt = c.execute("SELECT state FROM delivery_receipts WHERE wa_id=?", (wa_id,)).fetchone()
            if receipt:
                record_status_in(c, wa_id, receipt[0])


def build_payload(settings, msg):
    payload = {"messaging_product":"whatsapp", "recipient_type":"individual", "to":msg["recipient"]}
    if msg["template"]:
        # The approved utility template has one body parameter: the ticket ID.
        payload.update(type="template", template={
            "name":settings.hr_template,
            "language":{"code":settings.hr_template_lang},
            "components":[{"type":"body","parameters":[{"type":"text","text":ref(msg["ticket_id"])}]}]
        })
    else:
        body = msg["body"]
        # Never truncate a human-written reply. Other messages may include a long question.
        if len(body) > 4096:
            if msg["kind"] == "hr_reply":
                raise ValueError("Human reply too long")
            body = body[:4000] + "\n[Message shortened; see ticket in local secure records.]"
        payload.update(type="text", text={"preview_url":False,"body":body})
    return payload


def send_one(settings, simulated=False):
    msg = next_message(settings)
    if not msg:
        return None
    if simulated:
        wa_id = "demo-" + uuid.uuid4().hex
        settle(msg, "accepted", wa_id)
        return msg, wa_id
    # Transport is disabled unless deliberately configured.
    if settings.mode != "live":
        settle(msg, "failed", error="Live sending disabled")
        return msg, None
    try:
        endpoint = f"https://graph.facebook.com/{settings.graph_version}/{settings.phone_number_id}/messages"
        response = httpx.post(
            endpoint, json=build_payload(settings,msg),
            headers={"Authorization":f"Bearer {settings.token}"},
            timeout=15.0,
        )
        if 400 <= response.status_code < 500:
            settle(msg, "failed", error=f"HTTP {response.status_code}")
            return msg, None
        if not response.is_success:
            settle(msg, "unknown", error=f"HTTP {response.status_code}; delivery uncertain")
            return msg, None
        wa_id = response.json()["messages"][0]["id"]
        if not isinstance(wa_id,str) or not wa_id:
            raise ValueError("Missing message ID")
        settle(msg, "accepted", wa_id)
        return msg, wa_id
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        # Never blindly retry a potentially accepted message.
        settle(msg, "unknown", error="Transport/response outcome uncertain")
        return msg, None


def recover_interrupted():
    with transaction() as c:
        c.execute("UPDATE outbound_messages SET state='unknown',error='Interrupted while sending; review manually' WHERE state='sending'")
