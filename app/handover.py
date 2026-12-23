"""Persistent routing and outbox. One transaction per inbound event."""
import time
from contextlib import contextmanager
from datetime import datetime, timezone

from app import database as db
from app.router import route, load

SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts (
    phone TEXT PRIMARY KEY, language TEXT NOT NULL DEFAULT 'ky',
    last_inbound INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS inbound_messages (
    message_id TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS outbound_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipient TEXT NOT NULL, kind TEXT NOT NULL, body TEXT NOT NULL,
    ticket_id INTEGER, state TEXT NOT NULL DEFAULT 'queued',
    wa_id TEXT UNIQUE, error TEXT, created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS outbound_state ON outbound_messages(state, id);
CREATE TABLE IF NOT EXISTS delivery_receipts (
    wa_id TEXT PRIMARY KEY, state TEXT NOT NULL
);
"""


@contextmanager
def transaction():
    c = db.get_connection()
    try:
        with c:
            c.execute("BEGIN IMMEDIATE")
            yield c
    finally:
        c.close()


def initialize():
    db.initialize_database()
    with transaction() as c:
        c.executescript(SCHEMA)


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def ref(i):
    return f"HR-{i:04d}"


def queue(c, recipient, body, kind="text", ticket_id=None):
    return c.execute(
        "INSERT INTO outbound_messages(recipient,kind,body,ticket_id,created_at) VALUES (?,?,?,?,?)",
        (recipient, kind, body, ticket_id, int(time.time()))
    ).lastrowid


def window_open(c, phone):
    row = c.execute("SELECT last_inbound FROM contacts WHERE phone=?", (phone,)).fetchone()
    return bool(row and 0 <= time.time() - row[0] < 24 * 3600 - 60)


def parse_ref(value):
    if not value.upper().startswith("HR-"):
        return None
    digits = value[3:]
    if not digits.isascii() or not digits.isdigit() or len(digits) > 19:
        return None
    i = int(digits)
    return i if 0 < i <= 9223372036854775807 else None


def manager_command(c, manager, text):
    parts = text.strip().split(maxsplit=2)
    cmd = parts[0].lower() if parts else ""
    def reply(body):
        queue(c, manager, body)
    if cmd == "/help":
        reply("/pending — open tickets\n/ticket HR-0001 — details\n/reply HR-0001 Answer text — save/send answer\n/retry HR-0001 — retry a confirmed failed answer")
        return
    if cmd == "/pending":
        rows = c.execute("SELECT id,status FROM support_tickets WHERE status!='resolved' ORDER BY id LIMIT 30").fetchall()
        reply("Open tickets:\n" + "\n".join(f"{ref(r['id'])} — {r['status']}" for r in rows) if rows else "No open tickets.")
        return
    if cmd not in {"/ticket", "/reply", "/retry"} or len(parts) < 2:
        reply("Use /help for HR commands.")
        return
    i = parse_ref(parts[1])
    t = c.execute("SELECT * FROM support_tickets WHERE id=?", (i,)).fetchone()
    if not t:
        reply("Ticket not found.")
        return
    last = c.execute("SELECT * FROM outbound_messages WHERE ticket_id=? AND kind='hr_reply' ORDER BY id DESC LIMIT 1", (i,)).fetchone()
    if cmd == "/ticket":
        alert = c.execute("SELECT state FROM outbound_messages WHERE ticket_id=? AND kind='hr_alert' ORDER BY id DESC LIMIT 1", (i,)).fetchone()
        reply(f"{ref(i)} | {t['status']}\nLanguage: {t['language']}\nHR alert: {alert[0] if alert else 'not queued'}\nReply delivery: {last['state'] if last else 'not queued'}\nQuestion: {t['question']}")
        return
    if t["status"] == "resolved":
        reply(f"{ref(i)} is already resolved.")
        return
    if cmd == "/retry":
        if not last or last["state"] != "failed":
            reply("Retry allowed only for a confirmed failed answer. Unknown outcomes require manual review.")
            return
        answer = last["body"]
    else:
        if len(parts) != 3 or not parts[2].strip() or len(parts[2]) > 4096:
            reply("Use /reply HR-0001 followed by a nonempty answer (max 4096 characters).")
            return
        if last:
            reply("An answer already exists. Use /ticket to inspect it; /retry only for confirmed failure.")
            return
        answer = parts[2]
    c.execute("UPDATE support_tickets SET hr_reply=?,status='answered' WHERE id=?", (answer, i))
    queue(c, t["applicant_phone"], answer, "hr_reply", i)
    if window_open(c, t["applicant_phone"]):
        reply(f"{ref(i)}: answer saved and queued. Await delivery confirmation.")
    else:
        reply(f"{ref(i)}: answer saved. Applicant's 24-hour window is closed. It will be sent when the applicant messages again.")


def receive(message_id, sender, text, timestamp, manager):
    """Called only from authenticated webhook or local simulation."""
    if not message_id or not sender:
        return False
    timestamp = min(int(timestamp), int(time.time()))
    with transaction() as c:
        if not c.execute("INSERT OR IGNORE INTO inbound_messages VALUES (?)", (message_id,)).rowcount:
            return False
        c.execute("""INSERT INTO contacts(phone,last_inbound) VALUES (?,?)
            ON CONFLICT(phone) DO UPDATE SET last_inbound=max(last_inbound,excluded.last_inbound)""", (sender, timestamp))
        language = c.execute("SELECT language FROM contacts WHERE phone=?", (sender,)).fetchone()[0]
        if sender == manager:
            manager_command(c, manager, text or "")
            return True
        if text is None:
            queue(c, sender, load("system_responses.json")["SYS-004"][language])
            return True
        if text.strip().startswith("/"):
            queue(c, sender, load("system_responses.json")["SYS-003"][language])
            return True
        # Explicit resume avoids opening a duplicate ticket just to reopen a window.
        if text.strip().lower() in {"resume", "продолжить", "улантуу"}:
            queue(c, sender, "Кайрылууңуз текшерилет. / Ваше обращение будет проверено.")
            return True
        kind, language, answer = route(text, language)
        c.execute("UPDATE contacts SET language=? WHERE phone=?", (language, sender))
        if kind != "handover":
            queue(c, sender, answer)
            return True
        if not text.strip():
            queue(c, sender, load("system_responses.json")["SYS-004"][language])
            return True
        i = c.execute("""INSERT INTO support_tickets(applicant_phone,language,question,status,created_at)
            VALUES (?,?,?,'pending',?)""", (sender, language, text, now_iso())).lastrowid
        # This confirms registration, NOT that the HR manager has received it.
        queue(c, sender, f"Кайрылууңуз катталды: {ref(i)}. HR адисинин так жообун күтүңүз.\n"
              f"Ваше обращение зарегистрировано: {ref(i)}. Ожидайте точного ответа HR-специалиста.")
        queue(c, manager, f"Новая заявка {ref(i)} ({language})\n{text}\n/reply {ref(i)} Ваш ответ", "hr_alert", i)
        return True


def record_status_in(c, wa_id, state):
    if state not in {"sent", "delivered", "read", "failed"} or not wa_id:
        return
    state = "delivered" if state == "read" else state
    r = c.execute("SELECT * FROM outbound_messages WHERE wa_id=?", (wa_id,)).fetchone()
    old = c.execute("SELECT state FROM delivery_receipts WHERE wa_id=?", (wa_id,)).fetchone()
    # Never regress a confirmed delivery. A confirmed failure may be superseded by delivery.
    if old and (old[0] == "delivered" or (old[0] == "failed" and state == "sent")):
        state = old[0]
    c.execute("INSERT INTO delivery_receipts VALUES (?,?) ON CONFLICT(wa_id) DO UPDATE SET state=excluded.state", (wa_id,state))
    if not r:
        return
    new = "accepted" if state == "sent" else state
    if r["state"] == new:
        return
    c.execute("UPDATE outbound_messages SET state=? WHERE id=?", (new,r["id"]))
    if new == "delivered" and r["kind"] == "hr_reply":
        c.execute("UPDATE support_tickets SET status='resolved',resolved_at=? WHERE id=?", (now_iso(),r["ticket_id"]))
        alert = c.execute("SELECT recipient FROM outbound_messages WHERE ticket_id=? AND kind='hr_alert' ORDER BY id LIMIT 1", (r["ticket_id"],)).fetchone()
        if alert and window_open(c, alert["recipient"]):
            queue(c, alert["recipient"], f"{ref(r['ticket_id'])}: answer delivered. Ticket resolved.")
    elif new == "delivered" and r["kind"] == "hr_alert":
        t = c.execute("SELECT applicant_phone,status FROM support_tickets WHERE id=?", (r["ticket_id"],)).fetchone()
        if t and t["status"] == "pending" and window_open(c, t["applicant_phone"]):
            queue(c, t["applicant_phone"], f"Кайрылууңуз HR адисине жеткирилди: {ref(r['ticket_id'])}.\nОбращение доставлено HR-специалисту: {ref(r['ticket_id'])}.")


def record_status(wa_id, state):
    with transaction() as c:
        record_status_in(c, wa_id, state)
