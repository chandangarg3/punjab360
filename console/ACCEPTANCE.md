# Console acceptance · 18 December 2026

Local fictional checks only. Run the [console checks](README.md#local-checks), Python unittest discovery in the desk directory and its Node test_edge.mjs. 54 Python and 20 Node tests passed. The edge checks, browser journeys and standalone gallery test passed separately. Chrome ran at widths between 320 and 1,280 px with a virtual authenticator, intercepted requests and a disposable Worker database. The signed handoff reached a simulated Python release. No production cards or credentials were used.

| Check | Observed result |
| --- | --- |
| 1–2 · Access | Missing or invalid tokens and a different identity were refused. |
| 3 · Incomplete checklist | Preview and approval stayed locked. |
| 4–5 · Changed text or hash | Edits invalidated sign-off. Mismatched or unsigned records were refused. |
| 6 · Sensitive card | Required a primary link, read confirmation, full checklist and typed PUBLISH. |
| 7 · 48 hours | Expired cards left the queue without release. |
| 8 · Push | The test recipient decrypted only the generic signal. A failed delivery retried. |
| 9 · PAUSE | Desk and supplement checks kept automatic media out. |
| 10–11 · Image | Synthetic GPS and EXIF removed. Invalid fields and missing required consent blocked. Both preview languages and the desk received the approved image. Private consent flags stayed out of the export. |
| 12 · Log | CSV included denied, enrolled, login, created, saved, held, image, queued and request events without story text. Separate tests exercised expiry, rechecks and push. Local validation and edge-only denials do not create a Worker event. |
| 13 · Failed recheck | Withdrawal from lead and fallback, receipt processing and generic push passed in separate tests. A real end-to-end removal and phone alert remain unverified. |
| 14 · Hostile text | Script markup remained text in the browser. |
| 15 · Lost response | Retrying a committed save reconciled one operation. Unsaved text still depends on the open tab. |

Also checked a rejected synced credential and second installation, sessions, revocation, signed settings in India time, private leads, correction, pullback and a simulated timer before the first browser request.

## Still untested

- Physical phone enrolment, app installation, camera formats, service worker lifecycle, real background push, delivery latency, lock-screen privacy and lost-phone recovery.
- Actual Access policy, hosted D1, free quota headroom, real cron timing, GitHub event and token permissions, notification forwarding, clean-up after interrupted transfers and cloud propagation.
- Reader-facing correction notices, image credits, withdrawal from cached copies and parity after a real release. Keep publication and photo activation off until the public templates and staging checks are approved.
- Legal applicability, new source permissions and Punjabi wording. See the [review checklist](REVIEW-CHECKLIST.md) and [private setup](SETUP_FOR_CHIEF_EDITOR.md).
