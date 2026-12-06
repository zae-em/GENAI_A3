# Connect the owner's email and Google Calendar

Anchor can send an approved email from the connected Google account and publish a
confirmed event to its default calendar. Google actions start disabled. The shared
public demo blocks writes. The repository includes a tested Apps Script bridge;
live delivery and event evidence require the owner's authorization and real receipts.

## Set up the standalone Apps Script bridge

One team member who owns the sending account does these steps on their own
laptop. Use a **new, separate project called Anchor Bridge**. The ABSA app and
the student review website are unrelated. This route uses Google's built-in
mail and calendar services within the account's Apps Script quotas. It does
not require the Google Cloud billing console. Stop at any payment prompt.
[Google's consumer and Workspace quotas](https://developers.google.com/apps-script/guides/services/quotas)

1. First agree to creating the private signing key, deploying a new script, and
   granting it permission to send mail and manage your calendar. On the local
   Anchor checkout run:

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.setup_apps_script prepare --approved
   ```

2. Open [Google Apps Script](https://script.google.com/) as the sending account.
   Choose **New project**. Paste the repository's
   [Code.gs](../app/integrations/apps_script_bridge/Code.gs) into the editor.
   In **Project Settings**, enable **Show "appsscript.json" manifest file in editor**.
   Return to the editor and replace its manifest with the repository's
   [appsscript.json](../app/integrations/apps_script_bridge/appsscript.json). Save.
3. In **Project Settings → Script Properties**, add `ANCHOR_BRIDGE_KEY` with
   the `key` from your private `private/google/bridge.json`. Add `ANCHOR_USER`
   with the same file's `user_id`. Keep the key in these two private places.
   The key can authorize external actions and must stay out of screenshots and Git.
4. Choose **Deploy → New deployment → Web app**. Select **Execute as me** and
   **Who has access: Anyone**. The backend has no browser session, so it needs
   this access setting. The script verifies a signed request before it can act.
   Review Google's authorization screen. This script uses mail sending and a
   calendar permission that grants broader access than the single-create workflow.
   If your account administrator blocks this deployment mode, leave integration
   disabled and use the local email/calendar file exports. Existing exports are
   described in the user interface. [Google web app deployment and permissions](https://developers.google.com/apps-script/guides/web)
5. Copy the deployed URL ending in `/exec` into the `url` field in your private
   `bridge.json`. Run the read-only connection check:

   ```powershell
   .\.venv\Scripts\python.exe -m scripts.setup_apps_script verify --approved
   ```

   The check verifies a signed reply, the workspace ID and the script's granted
   permissions. It sends no email and creates no event. A successful check saves
   its time in the private file.
6. After it succeeds, set `ANCHOR_GOOGLE_TRANSPORT=apps_script` and
   `ANCHOR_EXTERNAL_ACTIONS_ENABLED=true` in the **local** `.env`. Restart the
   private local API and web app. Leave external actions disabled on any shared
   public instance.
7. For real evidence, first obtain approval for the exact email destination,
   subject and body or the exact calendar title and time. Confirm the reviewed
   action in Anchor. Save a redacted action receipt. Google MailApp returns no
   message ID or recipient delivery report; Anchor records its request reference
   and successful return. Calendar returns its event ID. [Mail service](https://developers.google.com/apps-script/reference/mail/mail-app) · [Calendar service](https://developers.google.com/apps-script/reference/calendar/calendar)

If you need to disable it, turn `ANCHOR_EXTERNAL_ACTIONS_ENABLED` off, restart
the local app and archive the Apps Script deployment in **Manage deployments**.
Keep the script's stored action receipts while the deployment is active.
They let repeated or interrupted requests retain their original outcome.
The script stores a request fingerprint and outcome for each attempt. It stores
neither the body of an email nor the proposed calendar description. Script
property storage is finite; a full store prevents new claims from starting.

## Existing desktop OAuth installation

The owner stopped this alternative at Google's payment screen. Keep that setup
stopped. The following instructions document the existing adapter for teammates
who already have an approved no-billing desktop client.

1. For an already approved desktop client with Gmail and Calendar enabled, keep
   its existing JSON private at `private/google/client.json`. Select
   `ANCHOR_GOOGLE_TRANSPORT=oauth` in the local environment.
2. From this repository's terminal, after approving token creation, run:

```powershell
.\.venv\Scripts\python.exe -m scripts.connect_google --approved --enable-local-external-actions
```

3. Google opens in your browser. Sign in yourself and review the permissions:
   send Gmail messages and manage events on calendars you own. The helper uses
   a local callback with state validation and PKCE. Tokens are saved privately
   in `private/google/tokens.json`; no message or event is sent by setup.
4. Restart the local app. Use a **local profile**, because the public fictional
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

Test the bridges offline using fictional addresses, an emulated Apps Script
runtime and HTTP fixtures:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_apps_script.py tests/test_external_actions.py
```

Node.js must be available to run the `.gs` interoperability fixtures. The Python
adapter follows Google's content redirect once with an empty GET and checks the
request-specific signature on the reply. [Content Service redirects](https://developers.google.com/apps-script/guides/content#redirects) · [Apps Script HMAC functions](https://developers.google.com/apps-script/reference/utilities/utilities)

## References opened for the implementation

- [Google desktop OAuth, PKCE and loopback](https://developers.google.com/identity/protocols/oauth2/native-app)
- [Gmail MIME/base64url sending](https://developers.google.com/workspace/gmail/api/guides/sending)
- [Calendar event insertion and client-supplied IDs](https://developers.google.com/workspace/calendar/api/v3/reference/events/insert)

Automated integration tests use isolated HTTP fixtures; they do not claim a real
account connection, delivery or event. Live verification requires explicit owner
approval of the account, destination and exact test content.
