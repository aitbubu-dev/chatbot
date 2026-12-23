"""Conservative, deterministic router; never invent an FAQ answer."""
import json
from pathlib import Path
from app.menu import get_menu, get_menu_faq_id, is_menu_request
from app.preprocessing import normalize_text

DATA = Path(__file__).resolve().parent.parent / "data"


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def route(text, language="ky"):
    language = language if language in {"ky", "ru"} else "ky"
    normalized = normalize_text(text)
    responses = load("system_responses.json")
    if normalized in {"ky", "кыргызча", "кыргыз тили"}:
        return "menu", "ky", get_menu("ky")
    if normalized in {"ru", "русский", "на русском"}:
        return "menu", "ru", get_menu("ru")
    if is_menu_request(text):
        return "menu", language, get_menu(language)
    faqs = [f for f in load("faqs.json") if f.get("enabled", False)]
    faq_id = get_menu_faq_id(text)
    if faq_id is not None:
        matches = [f for f in faqs if f["id"] == faq_id]
        if len(matches) == 1:
            return "faq", language, matches[0]["answers"][language]
    if text.strip().isdigit():
        return "menu", language, responses["SYS-003"][language] + "\n\n" + get_menu(language)
    if normalized in {"рахмат", "чоң рахмат"}:
        return "thanks", "ky", responses["SYS-002"]["ky"]
    if normalized in {"спасибо", "большое спасибо"}:
        return "thanks", "ru", responses["SYS-002"]["ru"]
    # Exact normalized approved formulations only: keyword-only and fuzzy
    # matches are not reliable enough for an HR production pilot.
    matches = [(f, lang) for f in faqs for lang, questions in f["questions"].items()
               if lang in {"ky", "ru"} and normalized and
               any(normalize_text(q) == normalized for q in questions)]
    if matches and len({f["id"] for f, _ in matches}) == 1:
        f, lang = next(((f, lang) for f, lang in matches if lang == language), matches[0])
        return "faq", lang, f["answers"][lang]
    if not matches:
        for lang, greetings in load("greetings.json").items():
            if lang in {"ky", "ru"} and normalized and any(
                normalize_text(g) == normalized for g in greetings
            ):
                return "greeting", lang, responses["GRE-001"][lang] + "\n\n" + get_menu(lang) + "\n\nКыргызча: KY | Русский: RU"
    if any(ch in normalized for ch in "ңөү"):
        language = "ky"
    return "handover", language, None
