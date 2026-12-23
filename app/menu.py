import json
from pathlib import Path


# Locate the project directory
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


# Load menu data
with open(DATA_DIR / "menu.json", encoding="utf-8") as file:
    MENU = json.load(file)


# Create a dictionary for fast menu lookup
MENU_INDEX = {
    option["number"]: option["faq_id"]
    for option in MENU["options"]
}


def get_menu(language="ky"):
    """Return the main menu in the selected language."""

    lines = [
        MENU["title"][language],
        "",
        MENU["instruction"][language],
        ""
    ]

    for option in MENU["options"]:
        lines.append(
            f'{option["number"]}. {option[language]}'
        )

    lines.append("")
    lines.append(MENU["footer"][language])

    return "\n".join(lines)


def get_menu_faq_id(user_input):
    """Find the FAQ ID associated with a menu number."""

    user_input = user_input.strip()

    return MENU_INDEX.get(user_input)


def is_menu_request(user_input):
    """Check whether the user requests the main menu."""

    commands = {
        "0",
        "menu",
        "меню",
        "башкы меню",
        "главное меню"
    }

    return user_input.strip().lower() in commands
