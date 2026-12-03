# Catalog: cross-platform concerns

## How to use this file

1. Skim the index and pick the sections that match the feature (for example Time and Text for a reminder feature).
2. Read only those sections; each item is one failure, one signal, one cheap test.
3. Turn the relevant items into test cases or plan steps; skip the rest.

### Index (120 items)

- State machines and concurrency: 10
- Time, dates, time zones: 7
- Text, Unicode, names: 14
- Numbers, money, units: 5
- Internationalization and localization: 6
- Accessibility basics: 10
- Privacy and consent: 6
- Security basics: 10
- Data lifecycle and deletion: 5
- Offline, sync, flaky networks: 7
- Error messages: 7
- Feature flags and config: 6
- Analytics and telemetry: 6
- Abuse, spam and limits: 6
- Onboarding and empty states: 8
- Upgrades and data migration: 7

★ marks items coding agents most often miss. "(verify)" means the claim rests on general knowledge, not a source that was read.

## State machines and concurrency

- ★ **ALL-STATE-1** Double submit: a second click, tap or key press starts the action again before the first ends. *Signal:* Duplicate records or charges. *Test:* Click twice within 50 ms; assert one result and a disabled control. *Source:* (verify)
- ★ **ALL-STATE-2** State has an impossible combination (loading and error, done and cancelled) because flags are separate booleans. *Signal:* UI shows two states at once. *Test:* Draw the states; try every event in every state. *Source:* (verify)
- **ALL-STATE-3** Event arrives in a state that does not expect it (cancel after done, retry during retry) and nothing handles it. *Signal:* Crash or silent no-op. *Test:* Fire each event in each state from a table test. *Source:* (verify)
- ★ **ALL-STATE-4** Late response from an old request overwrites newer state (last request wins instead of last intent). *Signal:* Screen shows old search or old document. *Test:* Delay the first response; send a second request. *Source:* (verify)
- **ALL-STATE-5** Stuck in a transient state (saving, connecting) with no timeout or exit. *Signal:* Spinner forever. *Test:* Never answer the request; assert a timeout and retry path. *Source:* (verify)
- **ALL-STATE-6** Two tabs, windows or devices edit the same item; the last write silently wins. *Signal:* Lost edits. *Test:* Edit in two clients; save both. *Source:* (verify)
- **ALL-STATE-7** Back, refresh, deep link or restore lands in the middle of a flow. *Signal:* Blank page or wrong step. *Test:* Reload at every step; open each step by URL. *Source:* (verify)
- **ALL-STATE-8** Cancel does not cancel: work continues, charges, or leaves partial results. *Signal:* Result appears after cancel. *Test:* Cancel at each step; check side effects. *Source:* (verify)
- **ALL-STATE-9** App is killed or the process crashes mid-operation, and the next start does not recover. *Signal:* Half-written data; stuck "in progress". *Test:* Kill the process at each step; restart. *Source:* (verify)
- **ALL-STATE-10** Retry after failure repeats side effects that already happened. *Signal:* Duplicates after "Try again". *Test:* Fail after the side effect; press retry. *Source:* (verify)

## Time, dates, time zones

- ★ **ALL-TIME-1** Stores local time without zone, or compares local times across zones. *Signal:* Events shift by hours when the user travels. *Test:* Run with TZ at UTC-12 and UTC+14. *Source:* (verify)
- ★ **ALL-TIME-2** Daylight saving: a local time that does not exist (spring) or happens twice (autumn); a "day" is not 24 hours. *Signal:* Reminders missed or doubled twice a year. *Test:* Schedule at 02:30 on DST dates. *Source:* (verify)
- **ALL-TIME-3** Adds 24 hours or 30 days where a calendar day or month was meant. *Signal:* Off by one hour or by month length. *Test:* Add one month to Jan 31; add one day over DST. *Source:* (verify)
- **ALL-TIME-4** Fixed UTC offset used instead of a zone name (offsets change by date and rules). *Signal:* Wrong time for past or future dates. *Test:* Check a date before and after a rule change. *Source:* (verify)
- **ALL-TIME-5** Clock on the device is wrong or changed by the user; the app trusts it. *Signal:* Expired trial extended; tokens invalid. *Test:* Set the device clock a year back and forward. *Source:* (verify)
- ★ **ALL-TIME-6** Day boundary uses server time, so a user in another zone resets daily limits at the wrong hour. *Signal:* "Daily" quota resets mid-afternoon. *Test:* Use users in UTC-8 and UTC+9. *Source:* (verify)
- **ALL-TIME-7** Date-only values (birthday, due date) are stored as instants and shift a day by zone. *Signal:* Birthday one day off. *Test:* Save a date in UTC+14; read in UTC-12. *Source:* (verify)

## Text, Unicode, names

- ★ **ALL-TEXT-1** Length counted in bytes or code units, so emoji or accented text is cut or rejected early. *Signal:* Broken characters; "too long" for short text. *Test:* Test with "e + combining accent", family emoji, and CJK. *Source:* https://www.unicode.org/reports/tr15/
- ★ **ALL-TEXT-2** Strings that look equal differ in code points (composed or decomposed), so search, uniqueness and equality fail. *Signal:* Duplicate usernames; search miss. *Test:* Compare "é" as U+00E9 and as e + U+0301; normalize (NFC) at the boundary. *Source:* https://www.unicode.org/reports/tr15/
- **ALL-TEXT-3** Truncating text in the middle of a character or grapheme cluster. *Signal:* Replacement characters or broken emoji. *Test:* Truncate a string of ZWJ emoji at each index. *Source:* (verify)
- **ALL-TEXT-4** Names assumed to have first and last parts, fixed length, no digits, no single-name people. *Signal:* Sign-up rejects real users. *Test:* Enter a one-word name, a long name, and a name with an apostrophe. *Source:* https://www.kalzumeus.com/2010/06/17/falsehoods-programmers-believe-about-names/
- ★ **ALL-TEXT-5** Names or text are changed by trim, case-folding or ASCII-only validation. *Signal:* "O'Brien" or "Zoë" altered. *Test:* Round-trip a list of hard names. *Source:* https://www.kalzumeus.com/2010/06/17/falsehoods-programmers-believe-about-names/
- **ALL-TEXT-6** Case conversion is locale-blind (Turkish dotless i; German sharp s). *Signal:* Wrong matches. *Test:* Uppercase "i" under tr-TR; compare "ß". *Source:* (verify)
- **ALL-TEXT-7** Right-to-left or mixed-direction text breaks layout and punctuation. *Signal:* Text flows wrong; mirrored order. *Test:* Paste Arabic or Hebrew in each field. *Source:* (verify)
- **ALL-TEXT-8** Invisible and control characters (zero-width space, bidi override, NUL) pass validation. *Signal:* Spoofed names; hidden text. *Test:* Insert U+200B, U+202E and NUL. *Source:* (verify)
- **ALL-TEXT-9** Confusable characters (Latin versus Cyrillic) allow lookalike accounts or domains. *Signal:* Impersonation reports. *Test:* Register "paypal" with a Cyrillic "a". *Source:* (verify)
- **ALL-TEXT-10** Text encoding is not UTF-8 end to end (CSV export, email, filenames, database collation). *Signal:* Mojibake. *Test:* Round-trip emoji through each hop. *Source:* (verify)
- **ALL-TEXT-11** Email address validated with a strict regex or assumed to be case-insensitive everywhere. *Signal:* Valid addresses rejected (plus signs, long TLDs). *Test:* Test "a+b@x.museum" and international domains. *Source:* (verify)
- **ALL-TEXT-12** Addresses and phone numbers forced into one country's format. *Signal:* Users cannot enter a real address. *Test:* Test addresses with no postal code and phones with country codes. *Source:* (verify)
- **ALL-TEXT-13** Sorting and search ignore locale rules (accents, "ch", numeric order). *Signal:* List order looks wrong. *Test:* Sort mixed accent names under two locales. *Source:* (verify)
- **ALL-TEXT-14** User text is placed in HTML, JSON, URLs, shell or SQL without escaping for that context. *Signal:* Broken page or injection. *Test:* Enter <script>, quotes, %, and newlines. *Source:* (verify)

## Numbers, money, units

- ★ **ALL-NUM-1** Money handled as floating point; sums drift by a cent. *Signal:* Totals off by 0.01. *Test:* Add 0.1 ten times; use integer minor units or decimals. *Source:* (verify)
- **ALL-NUM-2** Rounding mode and place differ by line versus total or by currency. *Signal:* Receipt and invoice differ. *Test:* Compare per-line and total rounding for 3 items. *Source:* (verify)
- **ALL-NUM-3** Integer overflow, 32-bit IDs or counters, or JavaScript numbers above 2^53. *Signal:* Wrong or negative IDs. *Test:* Send an ID of 2^53 + 1. *Source:* (verify)
- **ALL-NUM-4** Division by zero, empty set average, NaN and Infinity reach the UI or JSON. *Signal:* "NaN%" or JSON errors. *Test:* Compute stats on zero rows. *Source:* (verify)
- **ALL-NUM-5** Negative, zero, huge and decimal inputs not tried (quantity -1, 0.5, 1e9). *Signal:* Negative totals; free orders. *Test:* Boundary-test each numeric field. *Source:* (verify)

## Internationalization and localization

- ★ **ALL-I18N-1** Text hard-coded in code; new strings are missing in other locales. *Signal:* English text in a translated UI. *Test:* Run the app in a pseudo-locale and find untranslated text. *Source:* (verify)
- **ALL-I18N-2** Text expands (German, Finnish are 30% longer; some scripts need more height), so labels clip. *Signal:* Truncated buttons. *Test:* Use pseudo-locale with 40% longer strings. *Source:* (verify)
- **ALL-I18N-3** Plurals and gender built by string concat; some languages have 3 to 6 plural forms. *Signal:* "1 files"; wrong grammar. *Test:* Use ICU plural rules; test 0, 1, 2, 5, 21. *Source:* (verify)
- **ALL-I18N-4** Sentences assembled from fragments cannot be translated (word order). *Signal:* Broken translations. *Test:* Search for concatenated strings. *Source:* (verify)
- **ALL-I18N-5** Date, time, number, currency and address formats not locale-aware. *Signal:* Wrong order or separators. *Test:* Switch to ja-JP, de-DE, ar-EG. *Source:* (verify)
- **ALL-I18N-6** Language is guessed from IP or device region, not user choice; mismatch is not fixable. *Signal:* User stuck in the wrong language. *Test:* Set region and language differently. *Source:* (verify)

## Accessibility basics

- ★ **ALL-A11Y-1** Controls cannot be reached or used with a keyboard only; focus is trapped or lost. *Signal:* Tab skips or sticks. *Test:* Use the whole flow with Tab, Shift+Tab, Enter, Esc. *Source:* https://www.w3.org/TR/WCAG22/
- ★ **ALL-A11Y-2** Focus indicator invisible or hidden behind sticky headers and banners (WCAG 2.2: 2.4.7, 2.4.11). *Signal:* Cannot see where focus is. *Test:* Tab through the page; check each stop. *Source:* https://www.w3.org/TR/WCAG22/
- **ALL-A11Y-3** Controls and images have no accessible name; icon buttons read as "button". *Signal:* Screen reader says "unlabeled". *Test:* Run with a screen reader on each screen. *Source:* (verify)
- **ALL-A11Y-4** Contrast below 4.5:1 for text or 3:1 for UI parts and large text (1.4.3, 1.4.11). *Signal:* Hard to read; fails audits. *Test:* Run a contrast checker on all states, including disabled and dark mode. *Source:* https://www.w3.org/TR/WCAG22/
- ★ **ALL-A11Y-5** Touch targets too small or too close (2.5.8 Target Size Minimum is AA in WCAG 2.2). *Signal:* Missed taps. *Test:* Measure targets against 24 CSS pixels. *Source:* (verify)
- **ALL-A11Y-6** Drag-only interaction without a single-pointer alternative (2.5.7). *Signal:* Users who cannot drag are blocked. *Test:* Operate every drag action with clicks. *Source:* https://www.w3.org/TR/WCAG22/
- **ALL-A11Y-7** Text does not scale: fixed pixel sizes, clipped at 200% zoom or large system text. *Signal:* Overlaps and cut-off. *Test:* Set system text to the largest; zoom to 200%. *Source:* (verify)
- **ALL-A11Y-8** Reduced-motion and auto-play settings are ignored; flashing content. *Signal:* Dizziness reports. *Test:* Turn on reduce motion; check animations. *Source:* (verify)
- **ALL-A11Y-9** Errors and status updates not announced (no live region or role). *Signal:* Screen reader user hears nothing. *Test:* Trigger an error with a screen reader on. *Source:* (verify)
- **ALL-A11Y-10** Login needs a cognitive test or blocks paste in password fields (3.3.8). *Signal:* Cannot use password managers. *Test:* Paste into password and code fields. *Source:* https://www.w3.org/TR/WCAG22/

## Privacy and consent

- ★ **ALL-PRIV-1** Data is collected or sent to a vendor before consent or without a stated purpose. *Signal:* Network calls before the consent screen. *Test:* Watch traffic on first launch. *Source:* (verify)
- **ALL-PRIV-2** Consent cannot be withdrawn as easily as it was given; withdrawal is not applied. *Signal:* Tracking continues after opt-out. *Test:* Opt out; check traffic and stored flags. *Source:* (verify)
- ★ **ALL-PRIV-3** Permissions (camera, mic, location, notifications) requested at launch with no context; "denied" is not handled. *Signal:* Feature dead after one tap on Don't Allow. *Test:* Deny each permission; use the feature. *Source:* (verify)
- **ALL-PRIV-4** Permission revoked while the app runs, or granted for approximate location only. *Signal:* Crash or silent failure. *Test:* Revoke in system settings during use. *Source:* (verify)
- **ALL-PRIV-5** Personal data collected that the feature does not need (data minimization). *Signal:* Fields nobody uses. *Test:* List each field against a use. *Source:* (verify)
- **ALL-PRIV-6** Data sent to third parties (analytics, LLM, speech) is not listed or minimized, and includes free text. *Signal:* Free text in vendor logs. *Test:* Search outbound payloads for names and emails. *Source:* (verify)

## Security basics

- ★ **ALL-SEC-1** Broken access control: user changes an ID in the URL or body and sees another's data. *Signal:* 403/200 mismatch; cross-tenant reads. *Test:* Call each endpoint as user A with user B's IDs. *Source:* (verify)
- ★ **ALL-SEC-2** Input trusted: injection through SQL, command, template, path, header. *Signal:* Errors on quotes; odd output. *Test:* Run a standard injection payload list on each input. *Source:* (verify)
- **ALL-SEC-3** Cross-site scripting through user-generated content or unsafe HTML rendering. *Signal:* Script runs in another user's session. *Test:* Store <img onerror> in each text field; view as another user. *Source:* (verify)
- **ALL-SEC-4** CSRF on state-changing requests, or CSRF protection that blocks legitimate webhooks. *Signal:* Cross-site form posts work. *Test:* Post from another origin. *Source:* https://docs.stripe.com/webhooks
- **ALL-SEC-5** Server-side request forgery: server fetches user-supplied URLs. *Signal:* Calls to internal IPs and metadata endpoints. *Test:* Submit http://169.254.169.254 and localhost. *Source:* (verify)
- **ALL-SEC-6** Security misconfiguration: debug mode, default credentials, open storage buckets, verbose errors. *Signal:* Stack traces in responses. *Test:* Scan staging; read error responses. *Source:* (verify)
- **ALL-SEC-7** Vulnerable or malicious dependencies and unpinned build steps (supply chain). *Signal:* Audit tool warnings. *Test:* Run a dependency audit in CI. *Source:* (verify)
- **ALL-SEC-8** Secrets stored in the client app, bundle or repo. *Signal:* Keys found by unpacking the app. *Test:* Unpack a build and grep. *Source:* https://12factor.net/
- **ALL-SEC-9** Sensitive data not encrypted in transit or at rest; weak TLS or no certificate pinning where needed. *Signal:* Plain HTTP calls. *Test:* Capture traffic; check the data store. *Source:* (verify)
- **ALL-SEC-10** Missing security logging and alerting; attacks go unseen. *Signal:* No trace of failed access. *Test:* Attempt an attack; find it in logs. *Source:* (verify)

## Data lifecycle and deletion

- ★ **ALL-DATA-1** Delete removes the main row but leaves copies in search indexes, caches, backups, analytics and vendors. *Signal:* Deleted data still shows up. *Test:* Delete a record; query each store. *Source:* (verify)
- **ALL-DATA-2** Hard delete by script with no soft-delete and no restore path. *Signal:* Unrecoverable mass deletion. *Test:* Run the delete in staging; restore. *Source:* https://www.atlassian.com/blog/atlassian-engineering/post-incident-review-april-2022-outage
- **ALL-DATA-3** Account deletion leaves shared or owned content in teams with dangling references. *Signal:* Broken pages; null owners. *Test:* Delete a user who owns shared items. *Source:* (verify)
- **ALL-DATA-4** No retention limits; data lives forever, and old data is a risk and cost. *Signal:* Tables only grow. *Test:* List each store's retention rule. *Source:* (verify)
- **ALL-DATA-5** Deletion is done twice or half-way when interrupted. *Signal:* Partial deletes. *Test:* Kill the delete job mid-run; re-run. *Source:* (verify)

## Offline, sync, flaky networks

- ★ **ALL-SYNC-1** Writes made offline are lost, duplicated or overwritten on reconnect. *Signal:* Edits vanish after sync. *Test:* Edit offline on two devices; reconnect both. *Source:* (verify)
- **ALL-SYNC-2** No conflict policy (last write wins, merge, ask the user), or the policy is silent about data loss. *Signal:* Data lost without notice. *Test:* Conflicting edit test. *Source:* (verify)
- **ALL-SYNC-3** Client retries a queued action many times with no limit, or sends it in the wrong order. *Signal:* Duplicates or errors after reconnect. *Test:* Queue 20 actions; go online. *Source:* (verify)
- **ALL-SYNC-4** The app treats "offline" as a binary; slow, captive-portal and half-open connections are not tested. *Signal:* Hang with Wi-Fi bars and no data. *Test:* Throttle to 2G, add 30% packet loss, use a captive portal. *Source:* (verify)
- **ALL-SYNC-5** Cached data shown as live with no age marker. *Signal:* Old prices or status. *Test:* Go offline; check the screen for an age cue. *Source:* (verify)
- **ALL-SYNC-6** Clock differences between devices break sync ordering. *Signal:* Old edits win. *Test:* Skew one device 10 minutes. *Source:* (verify)
- **ALL-SYNC-7** Tombstones (deleted items) are purged before all devices sync, so deleted items return. *Signal:* Deleted items reappear. *Test:* Keep one device offline for a month. *Source:* (verify)

## Error messages

- ★ **ALL-ERR-1** Raw exception, status code or stack trace shown to users. *Signal:* "500", "undefined", JSON on screen. *Test:* Trigger each failure class. *Source:* (verify)
- **ALL-ERR-2** Message says what failed but not what to do next; no retry, support, or fix path. *Signal:* Dead end. *Test:* Review each error for a next action. *Source:* (verify)
- **ALL-ERR-3** Same message for different causes (network, auth, validation, server), so the user cannot act. *Signal:* "Something went wrong". *Test:* Map each cause to one message. *Source:* (verify)
- **ALL-ERR-4** Validation errors appear only after submit, are far from the field, or clear the user's input. *Signal:* Lost typed data. *Test:* Submit a bad form; check field focus and values. *Source:* (verify)
- **ALL-ERR-5** Errors are only color or only in a toast that vanishes. *Signal:* Missed message. *Test:* Trigger with a screen reader and slow reading. *Source:* https://www.w3.org/TR/WCAG22/
- **ALL-ERR-6** Error text leaks internals (SQL, paths, vendor names, account existence). *Signal:* Info disclosure. *Test:* Read all error bodies. *Source:* (verify)
- **ALL-ERR-7** Error is swallowed: a failed background action shows nothing, and the user thinks it worked. *Signal:* Silent failure. *Test:* Fail each background call; look for feedback. *Source:* (verify)

## Feature flags and config

- ★ **ALL-FLAG-1** Flag combinations are untested; two flags together break a flow. *Signal:* Odd behavior for a small cohort. *Test:* Test on/off for each flag touching the flow. *Source:* (verify)
- **ALL-FLAG-2** Flag evaluated at different points in one flow, so the user sees half old and half new. *Signal:* Mixed UI. *Test:* Flip the flag mid-session. *Source:* (verify)
- **ALL-FLAG-3** Old flags never removed; dead code paths rot. *Signal:* Flag list grows. *Test:* List flags older than 90 days. *Source:* (verify)
- **ALL-FLAG-4** Default value when the flag service is down is wrong or fail-closed on a critical path. *Signal:* Outage when the flag service fails. *Test:* Block the flag service; load the app. *Source:* https://blog.cloudflare.com/18-november-2025-outage/
- **ALL-FLAG-5** Flag rollout is not sticky per user, so the user flips between variants. *Signal:* Inconsistent experience. *Test:* Reload 10 times as one user. *Source:* (verify)
- **ALL-FLAG-6** Kill switch exists but was never tested, or needs a deploy. *Signal:* Cannot disable a feature quickly. *Test:* Flip it in staging; time it. *Source:* https://blog.cloudflare.com/18-november-2025-outage/

## Analytics and telemetry

- ★ **ALL-STAT-1** Event names or properties change and break dashboards; no schema or owner. *Signal:* Funnels drop to zero. *Test:* Compare event schema to the registry in CI. *Source:* (verify)
- **ALL-STAT-2** Events fire twice (re-render, retry) or not at all (blocked, offline, app closed). *Signal:* Counts off by factors. *Test:* Perform an action once; count events. *Source:* (verify)
- **ALL-STAT-3** Analytics includes PII or free text. *Signal:* Emails in event properties. *Test:* Inspect the payload. *Source:* (verify)
- **ALL-STAT-4** Analytics ignores opt-out, or fires before consent. *Signal:* Events sent after opt-out. *Test:* Opt out; watch traffic. *Source:* (verify)
- **ALL-STAT-5** Clock and time zone of client events are trusted for ordering and daily counts. *Signal:* Impossible sequences. *Test:* Skew the client clock. *Source:* (verify)
- **ALL-STAT-6** Metric measures a click, not the outcome (success, error, abandon). *Signal:* Feature looks healthy while failing. *Test:* Add a success/failure event for the key flow. *Source:* https://sre.google/sre-book/monitoring-distributed-systems/

## Abuse, spam and limits

- ★ **ALL-ABUSE-1** No limits on sign-up, invites, messages, or exports; automated abuse is cheap. *Signal:* Spike of new accounts or messages. *Test:* Script 1,000 sign-ups from one IP. *Source:* (verify)
- **ALL-ABUSE-2** User content is not size-limited or scanned (text, images, links), allowing spam and illegal content. *Signal:* Report queue, hosting bills. *Test:* Post the maximum content size repeatedly. *Source:* (verify)
- **ALL-ABUSE-3** Expensive operations (search, export, AI calls) can be called repeatedly by one user. *Signal:* One user uses most capacity. *Test:* Call the expensive endpoint in a loop; assert a per-user limit. *Source:* https://sre.google/sre-book/addressing-cascading-failures/
- **ALL-ABUSE-4** Limit errors give no clear message or reset time. *Signal:* User retries again and again. *Test:* Hit each limit; read the message. *Source:* https://platform.claude.com/docs/en/api/rate-limits
- **ALL-ABUSE-5** No report or block path for user-to-user features. *Signal:* Harassment complaints. *Test:* Check for report and block flows. *Source:* (verify)
- **ALL-ABUSE-6** Support and admin tools allow bulk actions with no confirmation or audit log. *Signal:* Mass change by mistake. *Test:* Run a bulk action in staging; check the audit log. *Source:* https://www.atlassian.com/blog/atlassian-engineering/post-incident-review-april-2022-outage

## Onboarding and empty states

- ★ **ALL-ONB-1** First run is tested only with a seeded account; a brand-new user has no data and sees a blank or broken screen. *Signal:* Empty or error screens. *Test:* Create a fresh account and walk every screen. *Source:* (verify)
- **ALL-ONB-2** Empty, loading, partial, error and "too much data" states are not designed for each list. *Signal:* Layout breaks on 0, 1, many. *Test:* Test 0, 1, 2, and 10,000 items. *Source:* (verify)
- **ALL-ONB-3** Permissions and sign-in prompts block the app before it shows value. *Signal:* Drop-off at the first screen. *Test:* Time to first useful result. *Source:* (verify)
- **ALL-ONB-4** Onboarding cannot be skipped, resumed or replayed; quitting midway leaves a broken state. *Signal:* Stuck new users. *Test:* Quit at each step; relaunch. *Source:* (verify)
- **ALL-ONB-5** Existing users see the new-user flow, or new users see "what's new". *Signal:* Wrong welcome. *Test:* Test new, returning and upgraded accounts. *Source:* (verify)
- **ALL-ONB-6** Sign-up fails on a duplicate email or social account linked to another login. *Signal:* Locked out. *Test:* Sign up with email, then with OAuth of the same address. *Source:* (verify)
- **ALL-ONB-7** Default settings are wrong for privacy, notifications or language. *Signal:* Surprise notifications. *Test:* List defaults with a reviewer. *Source:* (verify)
- **ALL-ONB-8** Free trial, plan limits and paywall states are not shown, or hit unexpectedly. *Signal:* Sudden block. *Test:* Hit each limit as a new user. *Source:* (verify)

## Upgrades and data migration

- ★ **ALL-UPG-1** New app version cannot read data saved by the old version (local database, preferences, caches). *Signal:* Crash on launch after update. *Test:* Install old build, add data, upgrade. *Source:* (verify)
- **ALL-UPG-2** Skipping versions (v1 to v5) breaks because migrations assume the previous version. *Signal:* Failures for lapsed users. *Test:* Upgrade from each old version to latest. *Source:* (verify)
- **ALL-UPG-3** Migration runs on the main thread or takes minutes, and the OS kills the app. *Signal:* Launch loop. *Test:* Run migration on 1M rows. *Source:* (verify)
- **ALL-UPG-4** Migration partly fails and leaves mixed old and new data; no retry or rollback. *Signal:* Corrupt state. *Test:* Kill during migration; relaunch. *Source:* (verify)
- **ALL-UPG-5** Downgrade (rollback to old app) cannot read newer data. *Signal:* Crash after a rollback. *Test:* Open new-version data in the old build. *Source:* (verify)
- **ALL-UPG-6** Forced upgrade has no message, or old clients get silent API errors. *Signal:* Old apps break on API removal. *Test:* Return an "upgrade required" response and test the UX. *Source:* (verify)
- **ALL-UPG-7** Stored settings and feature state are reset by an update. *Signal:* Users lose preferences. *Test:* Compare settings before and after. *Source:* (verify)
