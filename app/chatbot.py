
import json
from pathlib import Path
from rapidfuzz import fuzz

from app.preprocessing import normalize_text

from app.menu import (
    get_menu,
    get_menu_faq_id,
    is_menu_request
)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


def load_json(filename):
    """Load JSON data."""

    with open(DATA_DIR / filename, encoding="utf-8") as file:
        return json.load(file)


GREETINGS = load_json("greetings.json")
RESPONSES = load_json("system_responses.json")
FAQS = load_json("faqs.json")

FAQ_INDEX = {
    faq["id"]: faq
    for faq in FAQS
    if faq.get("enabled", False)
}


def detect_greeting(message):
    """Recognize greetings and spelling mistakes."""

    message = normalize_text(message)

    if not message:
        return None, 0

    best_language = None
    best_score = 0

    for language, greetings in GREETINGS.items():

        for greeting in greetings:

            score = fuzz.ratio(
                message,
                normalize_text(greeting)
            )

            if score > best_score:
                best_score = score
                best_language = language

    return best_language, best_score


def contains_phrase(message, phrase):
    """Match a complete word or phrase."""

    phrase = normalize_text(phrase)

    return f" {phrase} " in f" {message} "


def find_faq(message):
    """Find the most relevant FAQ."""

    message = normalize_text(message)

    if not message:
        return None, None, 0

    matches = []

    for faq in FAQS:

        if not faq.get("enabled", False):
            continue

        faq_score = 0
        faq_language = None

        for language, questions in faq["questions"].items():

            # Compare alternative question formulations
            for question in questions:

                score = fuzz.ratio(
                    message,
                    normalize_text(question)
                )

                if score > faq_score:
                    faq_score = score
                    faq_language = language

            # Check important keywords and phrases
            for keyword in faq["keywords"].get(language, []):

                if contains_phrase(message, keyword):

                    if faq_score < 90:
                        faq_score = 90
                        faq_language = language

        matches.append(
            (faq_score, faq_language, faq)
        )

    if not matches:
        return None, None, 0

    matches.sort(
        key=lambda item: item[0],
        reverse=True
    )

    best_score, best_language, best_faq = matches[0]

    # Avoid answering ambiguous questions
    if len(matches) > 1:

        second_score = matches[1][0]

        if best_score - second_score < 5:
            return None, None, best_score

    return best_faq, best_language, best_score


def get_response(message, language="ky"):
    """Return a predefined chatbot response."""

    if language not in ("ky", "ru"):
        language = "ky"

    normalized = normalize_text(message)

    # Step 1: Main menu commands
    if is_menu_request(message):
        return get_menu(language)

    # Step 2: Menu number selection
    faq_id = get_menu_faq_id(message)

    if faq_id is not None:

        faq = FAQ_INDEX.get(faq_id)

        if faq is not None:
            return faq["answers"][language]

        return (
            RESPONSES["SYS-003"][language]
            + "\n\n"
            + get_menu(language)
        )

    # Step 3: Invalid menu numbers
    if message.strip().isdigit():

        return (
            RESPONSES["SYS-003"][language]
            + "\n\n"
            + get_menu(language)
        )

    # Step 4: Expressions of gratitude
    if normalized in ["рахмат", "чоң рахмат"]:
        return RESPONSES["SYS-002"]["ky"]

    if normalized in ["спасибо", "большое спасибо"]:
        return RESPONSES["SYS-002"]["ru"]

    # Step 5: NLP-based FAQ recognition
    faq, detected_language, score = find_faq(message)

    if faq is not None and score >= 85:
        return faq["answers"][detected_language]

    # Step 6: Greeting recognition
    greeting_language, greeting_score = detect_greeting(message)

    if greeting_score >= 90:

        return (
            RESPONSES["GRE-001"][greeting_language]
            + "\n\n"
            + get_menu(greeting_language)
        )

    # Step 7: Fallback response and menu
    return (
        RESPONSES["SYS-003"][language]
        + "\n\n"
        + get_menu(language)
    )

