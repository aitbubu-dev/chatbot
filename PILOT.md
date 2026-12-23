# MigrantKG pilot (v0.5-pilot)

## Offline first
Activate the existing virtual environment. From the hr-chatbot project:
    python -m unittest tests.test_pilot -v
    python -m pytest -q
    python -m app.demo

The demo uses an isolated temporary SQLite database and simulated WhatsApp
delivery events. It never sends real WhatsApp messages. Use a: question,
h: /pending, h: /ticket HR-0001, h: /reply HR-0001 Answer, or q to quit.
The example applicant and HR numbers are fictitious test labels and never
contacted. Existing app/chatbot.py is untouched; the new live backend uses
app/router.py, which only answers exact normalized approved question variants
and enabled menu items. Keyword-only/fuzzy matches go to HR in this pilot.
KY or RU explicitly selects language.

## Meta Cloud API pilot (after passing tests)
1. Create a business app with the WhatsApp product at developers.facebook.com.
   Start with Meta's test sender and register your authorized test recipient
   numbers (one applicant and one manager).
2. Locally edit .env, never share it. Fill the WA_* variables from .env.example.
   Set WA_MODE=live only after configuration. Use a Graph API version supported
   by your app and configure an appropriate access token. Obtain App Secret
   from app settings and generate a random WA_VERIFY_TOKEN.
3. Run exactly one process:
    python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
   Use a public HTTPS endpoint through a trusted HTTPS reverse proxy or
   temporary secure tunnel. Do not expose the development server directly
   to the internet. Callback URL: https://YOUR-HOST/webhook; verify token is
   the WA_VERIFY_TOKEN value. Subscribe to the messages webhook field and
   ensure the app is subscribed to the correct WhatsApp Business Account.
4. Manager messages Number 1 with /help first. Applicant sends a menu number
   and an unknown question. HR uses /pending, /ticket HR-0001, and
   /reply HR-0001 exact text. Test all statuses including failure.
5. To notify HR outside the 24h window, create and obtain approval for an
   appropriate one-body-parameter utility template (parameter is ticket ID;
   example concept: "New MigrantKG request {{1}}. Reply /pending to review.").
   Set WA_HR_TEMPLATE to the exact approved name and WA_HR_TEMPLATE_LANG to
   its approved locale. Manager must message the bot and use /ticket for
   question details. Until configured, alerts remain blocked until manager
   messages the bot again. The applicant's custom answer is never sent
   outside their own window; it stays queued until an inbound message opens
   the window (e.g., resume / продолжить / улантуу). No applicant template is
   implemented yet. Budget for current applicable WhatsApp and hosting fees.

## Safety and limitations
- Do not put real personal information in demos, Git, or logs. Restrict database
  filesystem permissions, review consent/data retention and access, and do
  not ask for passwords, SMS codes, or identity document uploads.
- API accepted is not the same as delivered. Only signed delivered/read status
  resolves an answered ticket. Unknown transport outcomes are not retried
  automatically. /retry works only for confirmed failed human answers.
- For the initial pilot, review failed/unknown alerts and other outbox records
  locally and monitor the process; /ticket shows the manager alert and answer
  states. There is no admin dashboard. Outbox and inbox records need retention
  and monitoring before production. The SQLite schema is additive.
- Test actual FAQ variants and responses for accuracy and coverage with the
  company. New operational messages in handover.py are draft bilingual text
  and must be approved as well before going live. Production onboarding,
  HTTPS hosting, backup/restore, template approval, health monitoring,
  privacy review and live end-to-end tests are not performed by the installer.
- Use a protected persistent local filesystem for SQLite; single process only.
  No Docker migration or VPS provisioning is performed yet.
