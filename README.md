# Bilingual FAQ Chatbot

A reusable, non-generative chatbot template developed
for AI and IT training participants.

## Features

- Kyrgyz and Russian language support
- Natural Language Processing (NLP)
- Fuzzy matching with RapidFuzz
- FAQ-based responses
- Interactive menu
- Human-in-the-loop support
- SQLite database
- FastAPI backend
- WhatsApp Cloud API integration
- Demo and live modes

## Technologies

Python, FastAPI, SQLite, RapidFuzz, Git,
GitHub, Ubuntu and WhatsApp Cloud API.

## Installation

    git clone https://github.com/aitbubu-dev/chatbot.git
    cd chatbot
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env

## Run the chatbot

    python run.py

## Run automated tests

    python -m pytest -q

## Customize your chatbot

Modify the JSON files inside the data directory:

- faqs.json
- menu.json
- greetings.json
- company_settings.json
- handover_settings.json
- system_responses.json

## Project ideas

- University library chatbot
- University admissions chatbot
- Finance department chatbot
- Pharmacy chatbot
- Educational chatbot
- Customer support chatbot

## Security

Never publish your real API tokens, passwords,
private databases or personal information.

Use your own credentials in the local .env file.

## Author

Aitbubu Abdyibraeva
AI Instructor
Arabaev Kyrgyz State University
