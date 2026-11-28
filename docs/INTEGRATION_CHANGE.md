# Integration change authorized by the user

The user stated: "use other integration which is very easy to setup and use telegram is not applicable".
This overrides the custom implementation spec's Telegram-specific choice. The official brief
Section 5 and rubric B4/C4 allow other real external integrations or automation.

## Updated product scope

- F1: English, Urdu and Roman Urdu chat through the Streamlit web app.
- F3: instruction confirmation and correction/cancellation through the web app.
- F5: persistent reminder scheduling, local reminder storage and a generic ntfy browser alert.
- F7: email drafts reviewed through web approvals; approved drafts are stored, never emailed.
- The ledger, compaction, models, research question and evaluation protocol are unchanged.

## Why ntfy

Publishing and subscribing to an unreserved topic require no signup, account credential,
OAuth setup, bot token or extra application. A separate browser inbox receives real HTTP
messages. The application uses the actual external API; unit-test HTTP mocks alone are not
evidence of a working external integration.

## Data and permissions

Only fixed generic alert text leaves the machine. The full reminder, conversation, user ID,
student name, recipient addresses and credentials stay local. Topics have random identifiers
and are stored in the ignored database. Unreserved topics are public to anyone knowing the
address; they are not authenticated private channels. The web app explains this before consent.

The human enables alerts and can turn them off. The worker checks current consent and ownership
before each external send. A reminder captures its allowed destination when created. Topic
rotation on disconnect prevents old queued alerts from being re-enabled accidentally.

The agent must obtain explicit approval before its first real test message, as requested by
the user. The setup script without send flags prepares local configuration only. No account,
topic reservation, paid plan or API token is created.

## Demonstration and evidence

Open the web app, enable alerts, open the separate ntfy inbox, and show a setup message. Create
a reminder through chat, show its persisted due time, and wait for the worker to publish the
generic alert. Show the full reminder in Anchor and the alert in the external inbox. Record the
HTTP acknowledgement and same-message read-back; browser display requires an actual observer.

The proposal must use this revised architecture and feature scope rather than promise Telegram.
Do not claim C4/F5 are complete until the real service and scheduled reminder are demonstrated.

Official sources opened before implementation:
- https://docs.ntfy.sh/publish/
- https://docs.ntfy.sh/subscribe/web/
- https://docs.ntfy.sh/subscribe/api/
