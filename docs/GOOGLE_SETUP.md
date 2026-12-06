# Connect Gmail and Google Calendar once

The code is implemented. A real account connection and a separately approved
external test are needed before claiming live integration success. Google is
disabled by default. The protected shared demo always blocks Google writes.

## Owner setup

1. Sign in yourself at the [Google Cloud Console](https://console.cloud.google.com/).
   Use an existing project or create a project only after owner approval. Do not
   enable billing or purchase a service for this setup.
2. In **APIs & Services**, enable **Gmail API** and **Google Calendar API**.
3. Configure **Google Auth Platform / OAuth consent** for your test application.
   If the app is in testing, add the Google account you will connect as a test user.
4. Create an OAuth client of type **Desktop app**. Download its JSON file and
   save it as `private/google/client.json`. Keep it out of chat, GitHub and ZIPs.
5. From this repository's terminal, after approving token creation, run:

```powershell
.\.venv\Scripts\python.exe -m scripts.connect_google --approved --enable-local-external-actions
```

6. Google opens in your browser. Sign in yourself and review the permissions:
   send Gmail messages and manage events on calendars you own. The helper uses
   a local callback with state validation and PKCE. Tokens are saved privately
   in `private/google/tokens.json`; no message or event is sent by setup.
7. Restart the local app. Use a **local profile**, because the public fictional
   profile deliberately disables Google writes. Choose the workspace matching
   `ANCHOR_GOOGLE_USER_ID` (default `demo`).

## Actual use

**Email:** create a draft, inspect recipients/body, approve it, then separately
choose **Send this approved draft through Gmail** and **Confirm and send email**.
Code verifies ownership, the displayed-content hash and current ledger rules
before sending. Gmail acceptance is recorded separately from recipient delivery.

**Calendar:** prepare the title, notes and start/end in the Calendar page. Check
them, then choose **Confirm and publish to my Google Calendar**. No guests are
invited. The event ID and provider receipt are stored.

An uncertain external attempt is never blindly retried. If the connection fails
after a send, inspect Gmail/Calendar before creating another attempt. The logs
distinguish succeeded, failed and unknown outcomes. Database-admin access remains
outside the app's permission boundary.

## References opened for the implementation

- [Google desktop OAuth, PKCE and loopback](https://developers.google.com/identity/protocols/oauth2/native-app)
- [Gmail MIME/base64url sending](https://developers.google.com/workspace/gmail/api/guides/sending)
- [Calendar event insertion and client-supplied IDs](https://developers.google.com/workspace/calendar/api/v3/reference/events/insert)

Automated integration tests use isolated HTTP fixtures; they do not claim a real
account connection, delivery or event. Live verification requires explicit owner
approval of the account, destination and exact test content.
