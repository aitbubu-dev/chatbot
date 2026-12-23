import hashlib
import hmac
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from app import database as db
from app.config import Settings
from app.handover import initialize, receive, record_status, transaction
from app.whatsapp import send_one, next_message
from app.main import check_signature
from app.router import route, load

A = "996555000001"
H = "996555000002"
S = Settings(manager=H)

class PilotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.old = db.DB_PATH
        db.DB_PATH = Path(self.tmp.name) / "test.db"
        initialize()

    def tearDown(self):
        db.DB_PATH = self.old
        self.tmp.cleanup()

    def inbound(self, mid, who, text, timestamp=None):
        return receive(mid,who,text,int(time.time()) if timestamp is None else timestamp,H)

    def drain(self, deliver=True):
        messages=[]
        while result := send_one(S,simulated=True):
            msg, wa_id=result
            messages.append((msg,wa_id))
            if deliver:
                record_status(wa_id,"delivered")
        return messages

    def ticket(self):
        self.inbound("hr-open",H,"/help")
        self.inbound("unknown",A,"TEST_UNRECOGNIZED_29e9c2")
        return db.get_ticket("HR-0001")

    def test_database_crud(self):
        self.assertEqual(db.create_ticket(A,"ky","Суроо"),"HR-0001")
        self.assertEqual(db.create_ticket(A,"ru","Вопрос"),"HR-0002")
        self.assertEqual(len(db.get_pending_tickets()),2)
        self.assertIsNone(db.get_ticket("HR-9999"))
        self.assertIsNone(db.get_ticket("INVALID"))
        with self.assertRaises(ValueError):
            db.create_ticket(A,"en","test")

    def test_menu_approved(self):
        menu=load("menu.json")
        faqs={f["id"]:f for f in load("faqs.json") if f.get("enabled")}
        checked=0
        for option in menu["options"]:
            if option["faq_id"] not in faqs:
                continue
            for lang in ("ky","ru"):
                self.assertEqual(route(str(option["number"]),lang),
                    ("faq",lang,faqs[option["faq_id"]]["answers"][lang]))
                checked+=1
        self.assertGreater(checked,0)

    def test_exact_and_unknown(self):
        for faq in load("faqs.json"):
            if not faq.get("enabled"):
                continue
            for lang, questions in faq["questions"].items():
                for q in questions:
                    kind, chosen, ans=route(q,lang)
                    if kind=="faq":
                        self.assertIn(ans,[f["answers"].get(chosen) for f in load("faqs.json") if f.get("enabled")])
        self.assertEqual(route("TEST_UNRECOGNIZED_29e9c2","ru")[0],"handover")

    def test_dedup_authorization_and_delivery(self):
        self.assertEqual(self.ticket()["status"],"pending")
        self.assertFalse(self.inbound("unknown",A,"TEST_UNRECOGNIZED_29e9c2"))
        self.assertEqual(len(db.get_pending_tickets()),1)
        self.inbound("bad",A,"/reply HR-0001 HACK")
        self.assertEqual(db.get_ticket("HR-0001")["status"],"pending")
        msgs=self.drain()
        self.assertTrue(any(m["kind"]=="hr_alert" for m,_ in msgs))
        self.inbound("good",H,"/reply HR-0001 Точный ответ.")
        self.assertEqual(db.get_ticket("HR-0001")["status"],"answered")
        msgs=self.drain(deliver=False)
        outgoing=next((m,w) for m,w in msgs if m["kind"]=="hr_reply")
        self.assertEqual(outgoing[0]["body"],"Точный ответ.")
        self.assertEqual(db.get_ticket("HR-0001")["status"],"answered")
        record_status(outgoing[1],"delivered")
        record_status(outgoing[1],"sent")
        self.assertEqual(db.get_ticket("HR-0001")["status"],"resolved")

    def test_closed_window(self):
        self.ticket()
        self.drain()
        with transaction() as c:
            c.execute("UPDATE contacts SET last_inbound=? WHERE phone=?",(int(time.time())-90000,A))
        self.inbound("reply",H,"/reply HR-0001 Saved answer")
        self.assertFalse(any(m["kind"]=="hr_reply" for m,_ in self.drain()))
        self.assertEqual(db.get_ticket("HR-0001")["status"],"answered")
        self.inbound("resume",A,"resume")
        self.assertTrue(any(m["kind"]=="hr_reply" for m,_ in self.drain()))
        self.assertEqual(db.get_ticket("HR-0001")["status"],"resolved")

    def test_manager_template_and_no_template(self):
        self.inbound("unknown",A,"TEST_UNRECOGNIZED_29e9c2")
        self.assertFalse(any(m["kind"]=="hr_alert" for m,_ in self.drain()))
        row=next_message(Settings(manager=H,hr_template="approved_example"))
        self.assertEqual(row["kind"],"hr_alert")
        self.assertTrue(row["template"])

    def test_failed_not_resolved(self):
        self.ticket()
        self.drain()
        self.inbound("reply",H,"/reply HR-0001 Saved answer")
        msg,wamid=next((m,w) for m,w in self.drain(False) if m["kind"]=="hr_reply")
        record_status(wamid,"failed")
        self.assertEqual(db.get_ticket("HR-0001")["status"],"answered")
        self.inbound("retry",H,"/retry HR-0001")
        self.assertTrue(any(m["kind"]=="hr_reply" for m,_ in self.drain()))
        self.assertEqual(db.get_ticket("HR-0001")["status"],"resolved")

    def test_webhook_signature(self):
        raw=b'{"object":"whatsapp_business_account"}'
        signature="sha256="+hmac.new(b"fake-secret",raw,hashlib.sha256).hexdigest()
        self.assertTrue(check_signature(raw,signature,"fake-secret"))
        self.assertFalse(check_signature(raw+b"x",signature,"fake-secret"))

if __name__=="__main__":
    unittest.main()
