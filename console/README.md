# The Punjab Index · Private console

Start with the [acceptance results](ACCEPTANCE.md), [Chief Editor setup](SETUP_FOR_CHIEF_EDITOR.md) and [decisions awaiting review](REVIEW-CHECKLIST.md). Live activation remains off.

This separate Worker provides Chief Editor sign-in, newsroom status, a bilingual review queue and a private activity log. Keep it outside the public asset inventory. The committed configuration has no public routes, D1 account binding or identity settings. It denies requests without the private configuration. Never use the public site's Worker configuration to run the console.

## Local checks

Use `npm run check` in this directory. The bundle command explicitly selects `./wrangler.jsonc`. The parent repository has a different Worker configuration for the public site. Check the build output names `punjab-index-console` and includes `worker.js`. Do not run an unqualified deployment command. Adding this folder to a private branch does not activate the console.

From this directory with Node 22.13+, Python 3.11+ and Chrome installed, run the following. Set `PYTHON` if the interpreter is called `python3`.

```sh
npm ci --ignore-scripts --no-fund --no-audit
npm run check
```

Set `CHROME_PATH` to the Chrome executable if needed. The bundle command is a local dry run. It copies the shared mark and fonts, plus the PAUSE boolean from the matching build. The fixture uses in-memory identities, a disposable database and intercepted HTTP. Miniflare runs the built Worker and D1 migration. Chrome uses a virtual platform authenticator. Test screenshots stay in the ignored `.test` folder. They show fictional events. The browser harness blocks service workers to keep every request intercepted. Real installation and background behaviour need a separate device check.

## Access model

- One private Access identity. The Worker validates a signed application JWT on every request, including shell assets. Only an explicit asset list is served. Private API requests require same-origin JSON, a custom header and a short-lived, single-use challenge.
- First enrolment requires a private username, password and one-use activation code within the final 15 minutes of the configured window. The phone derives 32 bytes with PBKDF2-HMAC-SHA256, 600,000 iterations and the unique salt. The Worker verifies the result with a peppered HMAC. Treat the derived value as a password. Never log request headers, bodies or query values.
- A single database slot binds the Access subject, a user-verified platform credential ineligible for backup and the registered browser’s signing key. The installation private key is non-exportable and stored in IndexedDB. A separate signed WebAuthn assertion opens the session. A copied session cookie alone cannot authorise a read. This checks one registered installation. It cannot prove hardware identity on a compromised client.
- Remembered sign-in ends after seven idle days or 30 days total, subject to Access expiry. The session rotates at sign-in. Sign-out keeps the phone registered. Setting the private device row’s `revoked` timestamp blocks the existing session and fresh sign-ins. Never wipe the slot to bypass a failed login. Recovery requires a controlled reset and a new enrolment window.
- The activity log is append-only through the application. Access denials at Cloudflare’s edge never reach this log. Repeated failed requests are rate limited. Status reads separate official scan attempts, last successful checks, scheduled failures and bulletin checks. The PAUSE indicator is a build snapshot.

## C2 · Reviewing a story

Open the dated evidence and compare both editions. Source hints cover comparable quantities, possible name variants and ten-word matches in short feed excerpts. They cannot establish independence or completeness. Dismiss a hint or edit the draft. A changed draft needs a new save and checklist. Hold requires a reason and keeps the 48-hour expiry. Reject removes the revision from the queue. Private notes and hold reasons stay in D1. Retrying the same save checks its operation ID first. A conflicting edit requires reloading the card. Unsaved text exists only in the current tab.

Approve the exact bilingual preview with the enrolled device. Tier C also requires the primary link, confirmation that it was read and typing `PUBLISH`. A signed approval expires within 15 minutes. The existing desk verifies the current card, device record, evidence, approval and release inventory. Only the public fields enter the static bulletin. The independent live supplement still carries eligible official updates only. “Queued” confirms handoff. A released issue title confirms a push. Delivery and homepage placement require separate checks. Email, ordinary issue edits and checkboxes cannot approve on this branch.

## Private configuration for a later approved setup

C5 adds the private inbox, expiry reminders, search, CSV export and signed settings. Apply `0004_alerts.sql` last. The Worker timer checks for receipts every 15 minutes only with `POLLING=enabled`. Keep it off until Access, the current phone, free CPU, cron and D1 limits are verified. Push is optional and separately enabled on the device. Set `PUSH_KEY`, `VAPID_PRIVATE`, `VAPID_PUBLIC` and `VAPID_SUBJECT` privately. The inbox works without push credentials. A push contains a generic event and opens the protected root only. Verify settings after the desk acknowledges them. Editorial review remains required when PAUSE is off.

C4 supports optional phone photos only. Apply `0003_photos.sql`. A local canvas downsizes to 1,600 pixels and the console strips JPEG metadata. Staging is capped at 300 KiB per image, 128 images for 48 hours. A single device must approve the exact image hash and rights fields. After approval, bounded chunks pass through the existing private bot card. Treat private issue subscriptions and email notifications as sensitive. The desk checks the chunks again before static export, removes transferred chunks after acknowledgement and retries expired transfers. Private consent fields never enter the public inventory. Keep uploads disabled in production pending rights, presentation, permissions and device checks.

C3 adds a private Leads and Published index. The desk creates paged bot issues after successful runs. It sends short leads, publication references and check status. The console signs requests against the selected revision with a fresh device verification. New stories and replacements enter Tier C review. A correction requires an explanation in each language. Pull back suppresses the story while the replacement is reviewed. Remove suppresses future imports under the same identifier. A request remains pending until the desk processes it. Check actual public display separately. Apply `0002a_requests.sql` after the review migration. Keep reader-facing changes behind the presentation review.

Only the Chief Editor sets the Access allowlist and Worker secrets. Never paste values in chat, source, PRs or logs.

| Setting | Destination |
| --- | --- |
| `DB` | Private D1 binding with `0001_console.sql` then `0002_review.sql` applied from migrations |
| `ORIGIN`, `ACCESS_ISSUER`, `ACCESS_AUD`, `PUBLIC_ORIGIN` | Exact console origin, Access team origin, app audience and public feed origin in Worker settings |
| `EDITOR_EMAIL`, `CONSOLE_USER` | Private Worker secrets for the one permitted identity and login |
| `PASSWORD_SALT`, `PEPPER`, `PASSWORD_MAC` | Worker secrets for a random salt of at least 16 bytes, an independent pepper of at least 32 bytes and the HMAC-SHA256 of the derived bytes keyed by that pepper |
| `ENROLMENT_SHA256`, `ENROL_UNTIL` | Worker secret containing the SHA-256 digest of a random single-use code and an expiry with a time zone |
| `GH_REPOSITORY`, `GH_READ` | Private Worker settings for the release repository and a fine-grained, single-repository Actions read token |
| `GH_ISSUES` | Separate Worker secret for the single private repository with Issues read/write and metadata read only |
| `CONSOLE_SIGNING_KEY` | Worker secret containing an Ed25519 private key in PKCS8 DER format |
| `CONSOLE_PUBLIC_KEY` | Matching public SPKI DER verification key in Actions variables and the public site's build environment. The signing key stays in the private Worker |
| `DEVICE_ISSUE`, `CONSOLE_DEVICE_ISSUE` | Pin the same owner-created private issue number in the Worker and Actions respectively. The initial title must be `[Console device]` with body `Register this device`. The first verified approval binds the device generation |
| `REQUEST_ISSUE`, `CONSOLE_REQUEST_ISSUE` | Another owner-created private issue titled `[Console requests]` with initial body `Ready`. Pin the same number in the Worker and Actions respectively |

To revoke queued approvals, close the device issue first, then revoke the session, device and Access. Use a new issue number for recovery. Preserve verification of historical receipts when planning a key rotation. Do not configure a signing key or enable the handoff before the safety and console reviews.

Binary settings use unpadded base64url. No code or token values are included. Production remains off. Before exposure, verify Access protection, the intended phone’s credential support, actual free-tier CPU and usage, safe recovery and the installed app. Do not relax verification if the phone only supports synced credentials.
