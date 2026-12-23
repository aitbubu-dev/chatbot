import sqlite3
from pathlib import Path
from datetime import datetime, timezone


# Locate the project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Database file location
DB_PATH = BASE_DIR / "data" / "hr_chatbot.db"


def get_connection():
    """Create a connection to the SQLite database."""

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row

    return connection


def initialize_database():
    """Create the support tickets table."""

    connection = get_connection()

    try:
        with connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS support_tickets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,

                    applicant_phone TEXT NOT NULL,

                    language TEXT NOT NULL
                        CHECK (language IN ('ky', 'ru')),

                    question TEXT NOT NULL,

                    status TEXT NOT NULL DEFAULT 'pending'
                        CHECK (
                            status IN (
                                'pending',
                                'answered',
                                'resolved'
                            )
                        ),

                    hr_reply TEXT,

                    created_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,

                    resolved_at TEXT
                )
            """)

    finally:
        connection.close()

    print("Database initialized successfully.")


def create_ticket(
    applicant_phone: str,
    language: str,
    question: str
) -> str:
    """Create a new support ticket."""

    if language not in ("ky", "ru"):
        raise ValueError("Unsupported language")

    if not applicant_phone.strip():
        raise ValueError("Phone number is required")

    if not question.strip():
        raise ValueError("Question is required")

    created_at = datetime.now(timezone.utc).isoformat()

    connection = get_connection()

    try:
        with connection:
            cursor = connection.execute("""
                INSERT INTO support_tickets (
                    applicant_phone,
                    language,
                    question,
                    status,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                applicant_phone,
                language,
                question,
                "pending",
                created_at
            ))

            ticket_id = cursor.lastrowid

        return f"HR-{ticket_id:04d}"

    finally:
        connection.close()

def get_ticket(ticket_reference: str):
    """Retrieve a support ticket by its reference."""

    reference = ticket_reference.strip().upper()

    if not reference.startswith("HR-"):
        return None

    number = reference[3:]

    if not number.isascii() or not number.isdigit():
        return None

    if len(number) > 19:
        return None

    ticket_id = int(number)

    if not 0 < ticket_id <= 9223372036854775807:
        return None

    connection = get_connection()

    try:
        ticket = connection.execute("""
            SELECT *
            FROM support_tickets
            WHERE id = ?
        """, (ticket_id,)).fetchone()

        if ticket is None:
            return None

        return dict(ticket)

    finally:
        connection.close()

def get_pending_tickets():
    """Retrieve all unanswered support tickets."""

    connection = get_connection()

    try:
        tickets = connection.execute("""
            SELECT *
            FROM support_tickets
            WHERE status = ?
            ORDER BY id ASC
        """, ("pending",)).fetchall()

        return [dict(ticket) for ticket in tickets]

    finally:
        connection.close()


if __name__ == "__main__":
    initialize_database()