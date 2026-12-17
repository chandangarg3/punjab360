# The Punjab Index · Private console

C1 covers Chief Editor access, a read-only overview and the private activity log. This is a separate Worker. Keep this directory outside the public asset inventory. The committed configuration has no public routes, D1 account binding or identity settings. It denies requests without the private configuration. Never use the public site's Worker configuration to run the console.

## Local checks

From this directory with Node 22.13+ and Chrome installed, run the following.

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
- The activity log is append-only through the application. Access denials at Cloudflare’s edge never reach this log. Repeated failed requests are rate limited. Status reads separate official scan attempts, last successful checks, scheduled failures and bulletin checks. The PAUSE indicator is a build snapshot. No queue access or publication controls are enabled in C1.

## Private configuration for a later approved setup

Only the Chief Editor sets the Access allowlist and Worker secrets. Never paste values in chat, source, PRs or logs.

| Setting | Destination |
| --- | --- |
| `DB` | Private D1 binding with `migrations/0001_console.sql` applied |
| `ORIGIN`, `ACCESS_ISSUER`, `ACCESS_AUD`, `PUBLIC_ORIGIN` | Exact console origin, Access team origin, app audience and public feed origin in Worker settings |
| `EDITOR_EMAIL`, `CONSOLE_USER` | Private Worker secrets for the one permitted identity and login |
| `PASSWORD_SALT`, `PEPPER`, `PASSWORD_MAC` | Worker secrets for a random salt of at least 16 bytes, an independent pepper of at least 32 bytes and the HMAC-SHA256 of the derived bytes keyed by that pepper |
| `ENROLMENT_SHA256`, `ENROL_UNTIL` | Worker secret containing the SHA-256 digest of a random single-use code and an expiry with a time zone |
| `GH_REPOSITORY`, `GH_READ` | Private Worker settings for the release repository and a fine-grained, single-repository Actions read token |

Binary settings use unpadded base64url. No code or token values are included. Production remains off. Before exposure, verify Access protection, the intended phone’s credential support, actual free-tier CPU and usage, safe recovery and the installed app. Do not relax verification if the phone only supports synced credentials.
