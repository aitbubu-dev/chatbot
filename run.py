from app.chatbot import get_response
from app.menu import get_menu


print("=" * 50)
print("MigrantKG Chatbot v0.3")
print("Hybrid bilingual FAQ chatbot")
print("Non-generative AI")
print("=" * 50)

print("1. Кыргызча")
print("2. Русский")

# Language selection
while True:

    choice = input(
        "Тилди тандаңыз / Выберите язык: "
    ).strip()

    if choice in ("1", "2"):
        break

    print("1 же 2 тандаңыз / Выберите 1 или 2.")

language = "ru" if choice == "2" else "ky"

print("\nType 'exit' to close the chatbot.\n")

# Display the main menu
print(get_menu(language))
print()

# Main conversation loop
while True:

    message = input("Applicant: ")

    if message.strip().lower() == "exit":
        print("Chatbot stopped.")
        break

    if not message.strip():
        continue

    response = get_response(message, language)

    print(f"\nMigrantKG: {response}\n")
