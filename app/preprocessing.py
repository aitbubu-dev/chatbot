
import re
import unicodedata


def normalize_text(text: str) -> str:
    """
    Clean and normalize an applicant's message.
    """

    # Normalize Unicode characters
    text = unicodedata.normalize("NFKC", text)

    # Convert uppercase letters to lowercase
    text = text.casefold()

    # Remove punctuation and special characters
    text = re.sub(r"[^\w\s]", " ", text)

    # Remove unnecessary spaces
    text = re.sub(r"\s+", " ", text)

    # Remove spaces at the beginning and end
    text = text.strip()

    return text
