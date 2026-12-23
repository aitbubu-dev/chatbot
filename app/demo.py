"""Offline simulation using the same routing/outbox and a temporary SQLite DB."""
import time
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory
from app import database
from app.config import Settings
from app.handover import initialize, receive, record_status
from app.whatsapp import send_one

A = "996555000001"
H = "996555000002"
S = Settings(manager=H)

def drain():
    while result := send_one(S,simulated=True):
        msg, wa_id = result
        if msg["template"]:
            body = f"[SIMULATED APPROVED TEMPLATE for HR-{msg['ticket_id']:04d}]"
        else:
            body = msg["body"]
        print(f"\nBOT -> {'HR MANAGER' if msg['recipient']==H else 'APPLICANT'}\n{body}")
        if wa_id:
            record_status(wa_id,"delivered")

def message(sender, text):
    print(f"\n{'HR MANAGER' if sender==H else 'APPLICANT'} -> BOT\n{text}")
    receive(uuid.uuid4().hex,sender,text,int(time.time()),H)
    drain()

def main():
    old_path = database.DB_PATH
    with TemporaryDirectory() as d:
        try:
            database.DB_PATH = Path(d)/"demo.db"
            initialize()
            print("\n=== OFFLINE DEMO: NO REAL MESSAGES OR CHARGES ===")
            message(H,"/help")
            message(A,"KY")
            message(A,"1")
            message(A,"Менин жеке арызым боюнча маалыматты текшерип бересизби?")
            rows = database.get_pending_tickets()
            if not rows:
                print("Use interactive mode: no ticket was created in the example.")
            else:
                i=rows[0]["id"]
                message(H,f"/pending")
                message(H,f"/ticket HR-{i:04d}")
                message(H,f"/reply HR-{i:04d} Бул демонстрациялык жооп. HR адиси жеке кайрылууңузду текшерет.")
                print("\nFINAL TICKET STATUS:",database.get_ticket(f"HR-{i:04d}")["status"])
            print("\nTry your own messages: a: question | h: /pending | q: quit")
            while True:
                try:
                    cmd = input("> ")
                except (EOFError,KeyboardInterrupt):
                    break
                if cmd.lower()=="q":
                    break
                prefix,sep,body = cmd.partition(":")
                if sep and prefix.lower() in {"a","h"}:
                    message(A if prefix.lower()=="a" else H,body.strip())
                else:
                    print("Use a: or h: or q")
        finally:
            database.DB_PATH=old_path

if __name__=="__main__":
    main()
