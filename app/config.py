"""Live credentials are loaded locally; simulation does not require them."""
import os
import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    mode: str = "demo"
    manager: str = "996555000002"
    phone_number_id: str = ""
    token: str = ""
    app_secret: str = ""
    verify_token: str = ""
    graph_version: str = ""
    hr_template: str = ""
    hr_template_lang: str = "ru"

    @classmethod
    def from_env(cls):
        s = cls(
            mode=os.getenv("WA_MODE", "demo").strip().lower(),
            manager=os.getenv("WA_HR_PHONE", "").strip().lstrip("+"),
            phone_number_id=os.getenv("WA_PHONE_NUMBER_ID", "").strip(),
            token=os.getenv("WA_ACCESS_TOKEN", "").strip(),
            app_secret=os.getenv("WA_APP_SECRET", "").strip(),
            verify_token=os.getenv("WA_VERIFY_TOKEN", "").strip(),
            graph_version=os.getenv("WA_GRAPH_VERSION", "").strip(),
            hr_template=os.getenv("WA_HR_TEMPLATE", "").strip(),
            hr_template_lang=os.getenv("WA_HR_TEMPLATE_LANG", "ru").strip(),
        )
        if s.mode not in {"demo", "live"}:
            raise RuntimeError("WA_MODE must be demo or live")
        if s.mode == "live":
            if not re.fullmatch(r"[1-9][0-9]{6,14}", s.manager):
                raise RuntimeError("Set WA_HR_PHONE to the authorized HR number")
            if not s.phone_number_id.isdigit() or not all(
                (s.token, s.app_secret, s.verify_token)
            ) or not re.fullmatch(r"v[0-9]+\.[0-9]+", s.graph_version):
                raise RuntimeError("Missing or invalid WhatsApp live credentials")
        return s
