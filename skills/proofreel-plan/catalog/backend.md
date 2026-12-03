# Catalog: backend failures

## How to use this file

1. Skim the index and pick the sections that match the feature (for example Webhooks and Idempotency for a payment feature).
2. Read only those sections; each item is one failure, one signal, one cheap test.
3. Turn the relevant items into test cases or plan steps; skip the rest.

### Index (151 items)

- Timeouts, retries, deadlines: 9
- Idempotency, duplicates, ordering: 10
- Queues, jobs, cron: 10
- Webhooks (incoming and outgoing): 10
- Caches and thundering herds: 7
- Databases and queries: 11
- Migrations, backfills, deploys: 15
- Rate limits, quotas, cost: 7
- Auth, tokens, sessions: 9
- Payments and billing: 10
- Email and notifications: 6
- File uploads, object storage, CDN: 9
- LLM and speech APIs: 19
- Third-party APIs and partial failures: 6
- Observability, backups, secrets, residency: 13

★ marks items coding agents most often miss. "(verify)" means the claim rests on general knowledge, not a source that was read.

## Timeouts, retries, deadlines

- ★ **BE-TMO-1** Remote call has no timeout, so one slow dependency pins every thread or connection until the service stops answering. *Signal:* Thread or connection count climbs; p99 climbs; health checks fail. *Test:* Add a 30 s latency toxic with toxiproxy; assert the call fails inside the configured timeout. *Source:* https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter
- ★ **BE-TMO-2** Timeout is below the dependency's normal tail latency, so healthy calls fail and retries add load. *Signal:* Steady-state timeout rate above 1%; retry traffic grows. *Test:* Replay recorded latencies against the timeout; it should sit above p99.9. *Source:* https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter
- **BE-TMO-3** Timer includes connection setup (DNS, TLS), so new hosts and cold processes fail their first calls. *Signal:* Errors only on fresh instances or right after a deploy. *Test:* Start a process with an empty pool and call under a tight timeout. *Source:* https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter
- ★ **BE-TMO-4** Retries at every layer multiply: 3 retries over 5 layers gives 243x load on the bottom service. *Signal:* Backend request rate far above client rate during an incident. *Test:* Fail the bottom service in a test; count calls it gets per user request. *Source:* https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter
- ★ **BE-TMO-5** Retry without capped exponential backoff and jitter makes clients retry in step and re-spike the dependency. *Signal:* Traffic spikes at fixed intervals after an outage. *Test:* Fake dependency that fails 10 s; plot retry times of 100 clients. *Source:* https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter
- **BE-TMO-6** Permanent errors (400, 404, validation) are retried, which wastes capacity. *Signal:* Retry counter high on 4xx. *Test:* Return 400 from a fake; assert exactly one attempt. *Source:* https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter
- **BE-TMO-7** No retry budget: retries continue at full rate while the dependency is overloaded. *Signal:* Retries above about 10% of requests for minutes. *Test:* Return 503 for every call; assert retries stop at the budget. *Source:* https://sre.google/sre-book/addressing-cascading-failures/
- ★ **BE-TMO-8** Deadline is not passed to downstream calls, so servers finish work the caller already abandoned. *Signal:* CPU high, few successes; work logged for cancelled requests. *Test:* Cancel the client after 1 s on a 10 s handler; assert the handler stops. *Source:* https://sre.google/sre-book/addressing-cascading-failures/
- **BE-TMO-9** Fail-slow dependency (hangs, not refuses) holds threads until a long deadline. *Signal:* Bimodal latency: fast successes plus very slow calls. *Test:* Make the fake hang; assert fast failure or fallback. *Source:* https://sre.google/sre-book/addressing-cascading-failures/

## Idempotency, duplicates, ordering

- ★ **BE-IDEM-1** Create or charge endpoint is retried after a timeout and makes two records or two charges. *Signal:* Duplicate rows with the same user and payload seconds apart. *Test:* Send the same POST twice, once after a dropped response; assert one result. *Source:* https://docs.stripe.com/api/idempotent_requests
- **BE-IDEM-2** Same idempotency key with different parameters is accepted instead of rejected. *Signal:* Wrong stored result returned for a different request. *Test:* Replay a key with a changed body; expect an error. *Source:* https://docs.stripe.com/api/idempotent_requests
- ★ **BE-IDEM-3** Result is stored only after success, so two parallel requests with one key both run. *Signal:* Two side effects with the same key. *Test:* Fire two concurrent requests with one key; assert one execution. *Source:* https://docs.stripe.com/api/idempotent_requests
- **BE-IDEM-4** Idempotency keys expire (Stripe API v1 may prune after 24 h) and a late retry runs again. *Signal:* Duplicate after a long client outage or queue delay. *Test:* Retry after the TTL; define and assert the expected result. *Source:* https://docs.stripe.com/api/idempotent_requests
- **BE-IDEM-5** Idempotency key is built from personal data such as an email address, then stored and logged. *Signal:* PII in key columns and logs. *Test:* Grep logs and tables for keys; use random UUIDs. *Source:* https://docs.stripe.com/api/idempotent_requests
- ★ **BE-IDEM-6** Consumer applies side effects twice when a message is delivered twice (at-least-once). *Signal:* Duplicate emails, double credits. *Test:* Deliver each message twice; assert state equals single delivery. *Source:* https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues-at-least-once-delivery.html
- **BE-IDEM-7** Dedupe uses event timestamp, which has one-second resolution and ties. *Signal:* Events skipped or applied twice. *Test:* Send two events with equal timestamps; use event IDs. *Source:* https://docs.stripe.com/webhooks
- **BE-IDEM-8** Dedupe check and side effect are not in one transaction; a crash between them marks the event done without effect. *Signal:* Events logged as processed with no result. *Test:* Kill the worker between check and apply; redeliver. *Source:* (verify)
- ★ **BE-IDEM-9** Out-of-order messages: an update arrives before its create, or an old update overwrites a newer one. *Signal:* Stale values win; "not found" for a just-created parent. *Test:* Shuffle a recorded event stream; compare the final state to the ordered run. *Source:* https://docs.stripe.com/webhooks
- **BE-IDEM-10** "Check then insert" with no unique constraint lets parallel requests make duplicates. *Signal:* Duplicate rows under load. *Test:* Run 50 parallel inserts; the database must reject all but one. *Source:* (verify)

## Queues, jobs, cron

- ★ **BE-JOB-1** Cron job runs on every instance or overlaps its previous run, so work is done twice or fights itself. *Signal:* Duplicate outputs; two runs in the log at once. *Test:* Start two schedulers; make the job slower than its interval; assert one run at a time. *Source:* (verify)
- ★ **BE-JOB-2** Poison message fails forever, blocks the queue head, or retries without limit. *Signal:* Same message ID in logs repeatedly; queue depth flat but busy. *Test:* Enqueue a message that always throws; assert it lands in a dead-letter queue after N tries. *Source:* https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues-at-least-once-delivery.html
- **BE-JOB-3** Dead-letter queue has no alert and no replay tool, so failed work sits unseen. *Signal:* DLQ depth above zero with no page. *Test:* Send one poison message; assert an alert fires. *Source:* https://sre.google/sre-book/monitoring-distributed-systems/
- **BE-JOB-4** Visibility timeout is shorter than job time, so a second worker takes the same message mid-run. *Signal:* Same job running twice; duplicate side effects. *Test:* Sleep a job past the timeout; assert the result is still single. *Source:* https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues-at-least-once-delivery.html
- **BE-JOB-5** Job holds a database transaction or lock while it calls a slow external API. *Signal:* Idle-in-transaction sessions; lock waits. *Test:* Make the external fake slow; check pg_stat_activity. *Source:* https://www.postgresql.org/docs/current/explicit-locking.html
- **BE-JOB-6** Jobs lack a per-job timeout, so one stuck job removes a worker permanently. *Signal:* Worker count drops over time with no errors. *Test:* Add a job that never returns; assert it is killed. *Source:* (verify)
- **BE-JOB-7** Periodic jobs all fire at minute or midnight boundaries and spike load. *Signal:* Load spikes at :00 each hour. *Test:* List schedules; check for per-host jitter. *Source:* https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter
- ★ **BE-JOB-8** Job enqueued before the database transaction commits; the worker runs and finds no row. *Signal:* Intermittent "record not found" in workers. *Test:* Add delay before commit; assert job waits (use after-commit or outbox). *Source:* (verify)
- **BE-JOB-9** Producer outruns consumers and the queue grows without a bound, then memory or disk fills. *Signal:* Queue depth and age rise steadily. *Test:* Pause consumers; push 10x; check backpressure or shedding. *Source:* https://sre.google/sre-book/addressing-cascading-failures/
- **BE-JOB-10** Graceful shutdown missing: deploy kills workers mid-job and the job is lost or half-done. *Signal:* Failures clustered at deploy time. *Test:* Send SIGTERM during a job; assert it finishes or requeues. *Source:* https://12factor.net/

## Webhooks (incoming and outgoing)

- ★ **BE-HOOK-1** Handler does slow work before returning 2xx, so the sender times out and retries. *Signal:* Sender shows "timed out"; duplicate deliveries. *Test:* Add a 30 s sleep in the handler; assert a fast 2xx with work queued. *Source:* https://docs.stripe.com/webhooks
- ★ **BE-HOOK-2** Signature check uses a parsed or re-serialized body instead of the raw bytes. *Signal:* Valid events rejected with signature errors. *Test:* Send a signed fixture through your framework; assert it verifies. *Source:* https://docs.stripe.com/webhooks
- **BE-HOOK-3** Signature checked without timestamp tolerance, or tolerance set to 0, so replays pass. *Signal:* Old events accepted. *Test:* Replay a 10-minute-old signed event; expect rejection. *Source:* https://docs.stripe.com/webhooks
- ★ **BE-HOOK-4** Retries deliver the same event many times (Stripe retries up to 3 days) and the handler is not idempotent. *Signal:* Duplicate effects after outages. *Test:* Post one event 3 times; assert one effect. *Source:* https://docs.stripe.com/webhooks
- **BE-HOOK-5** Events assumed to arrive in order; the handler needs a parent that has not arrived. *Signal:* "Subscription not found" on invoice event. *Test:* Deliver invoice.paid before created; fetch the object from the API instead. *Source:* https://docs.stripe.com/webhooks
- **BE-HOOK-6** Webhook secret rotation breaks verification because only one secret is accepted. *Signal:* Signature failures after rotation. *Test:* Verify with old and new secrets during a grace period. *Source:* https://docs.stripe.com/webhooks
- **BE-HOOK-7** Webhook route sits behind CSRF or auth middleware and silently returns 403. *Signal:* Sender dashboard shows 4xx. *Test:* POST a signed fixture without cookies; expect 2xx. *Source:* https://docs.stripe.com/webhooks
- **BE-HOOK-8** A spike (renewals at month start) overloads the endpoint when handled synchronously. *Signal:* Timeouts at the start of the month. *Test:* Send 1,000 events at once; assert the queue absorbs them. *Source:* https://docs.stripe.com/webhooks
- **BE-HOOK-9** Outgoing webhooks: the receiver is down for days and your retry window or TTL drops events. *Signal:* Missing events; no replay path. *Test:* Fail the receiver 1 h; assert redelivery and a manual replay option. *Source:* https://github.blog/news-insights/company-news/oct21-post-incident-analysis/
- **BE-HOOK-10** Outgoing webhooks send to private or internal URLs (SSRF) set by a user. *Signal:* Requests to 169.254.169.254 or localhost in logs. *Test:* Register a webhook to a metadata IP; expect rejection. *Source:* (verify)

## Caches and thundering herds

- ★ **BE-CACHE-1** Hot key expires and thousands of requests rebuild it at once (cache stampede). *Signal:* Database load spike at TTL boundaries. *Test:* Expire a hot key under load; assert one rebuild (lock, coalesce, or early refresh). *Source:* https://slack.engineering/slacks-incident-on-2-22-22/
- ★ **BE-CACHE-2** Cache restart or cold cluster sends all misses to the database, which falls over. *Signal:* Hit rate drops to 0 after deploy or node loss. *Test:* Flush the cache under load; watch database CPU. *Source:* https://sre.google/sre-book/addressing-cascading-failures/
- **BE-CACHE-3** Cache is treated as a hard dependency; the system cannot run on a miss. *Signal:* Cache outage becomes full outage. *Test:* Kill the cache in a test; assert degraded service. *Source:* https://sre.google/sre-book/addressing-cascading-failures/
- **BE-CACHE-4** Cached value is not keyed by user, locale, plan, or version, so one user sees another's data. *Signal:* Wrong data shown; privacy report. *Test:* Request as two users in a row; compare. *Source:* (verify)
- **BE-CACHE-5** Missing key means "not found" is cached forever (or never), so new rows stay invisible or misses hit the DB each time. *Signal:* Stale 404s or constant misses for absent keys. *Test:* Create the row after a miss; assert it appears. *Source:* (verify)
- **BE-CACHE-6** Invalidation races: a write deletes the key, then a slow reader refills it with the old value. *Signal:* Stale data persists until TTL. *Test:* Interleave read-miss and write with delays. *Source:* (verify)
- **BE-CACHE-7** Cache miss query lacks the shard key and fans out to every shard. *Signal:* Database load rises faster than misses. *Test:* Run the miss query's plan; check it uses the shard key. *Source:* https://slack.engineering/slacks-incident-on-2-22-22/

## Databases and queries

- ★ **BE-DB-1** Connection pool exhausted: requests wait for a connection while the database is idle. *Signal:* Pool wait time and timeouts rise; DB CPU low. *Test:* Set pool size to 2; run 20 parallel requests; assert fast failure and recovery. *Source:* (verify)
- **BE-DB-2** Pool size times instance count exceeds the database max_connections. *Signal:* "too many connections" after scale-out. *Test:* Multiply pool by max instances; compare. *Source:* (verify)
- ★ **BE-DB-3** N+1 queries: one query per row in a list endpoint. *Signal:* Query count per request grows with page size. *Test:* Assert query count in a test with 1 and 100 rows. *Source:* (verify)
- ★ **BE-DB-4** Long transaction holds locks and blocks vacuum, writers and DDL. *Signal:* Idle in transaction; lock waits; table bloat. *Test:* Open a transaction and sleep; then run a write and a migration. *Source:* https://www.postgresql.org/docs/current/explicit-locking.html
- **BE-DB-5** Updates lock rows in different orders and deadlock. *Signal:* Deadlock errors in logs. *Test:* Run two transactions updating A,B and B,A; assert retry or lock order. *Source:* https://www.postgresql.org/docs/current/explicit-locking.html
- **BE-DB-6** No retry on deadlock or serialization failure. *Signal:* User sees 500 on rare conflicts. *Test:* Force a deadlock; assert automatic retry. *Source:* https://www.postgresql.org/docs/current/explicit-locking.html
- **BE-DB-7** Read-modify-write without a lock or atomic update loses updates (counters, balances). *Signal:* Totals wrong under load. *Test:* Run 100 parallel increments; compare to 100. *Source:* (verify)
- **BE-DB-8** Missing index on a foreign key or filter column; fine at 1k rows, slow at 10M. *Signal:* Seq scans; slow query log. *Test:* Seed 5M rows and run EXPLAIN on hot queries. *Source:* (verify)
- **BE-DB-9** Unbounded query (no LIMIT, or OFFSET paging on a big table) times out or reads too much. *Signal:* Slow list endpoints; memory spikes. *Test:* Call list with a huge table; use keyset paging. *Source:* (verify)
- **BE-DB-10** Read replica lag returns stale data right after a write. *Signal:* User cannot see what they just saved. *Test:* Add replica delay; write then read. *Source:* https://github.blog/news-insights/company-news/oct21-post-incident-analysis/
- **BE-DB-11** Failover promotes a replica that missed writes, or both sides take writes (split brain). *Signal:* Data differs between sites; lost writes. *Test:* Partition the primary in a test cluster; check promotion rules. *Source:* https://github.blog/news-insights/company-news/oct21-post-incident-analysis/

## Migrations, backfills, deploys

- ★ **BE-MIG-1** Schema change takes ACCESS EXCLUSIVE lock; queued behind a long query, it blocks all reads and writes. *Signal:* Sudden lock waits on the table during deploy. *Test:* Hold a long transaction, run the migration with lock_timeout set; assert it fails safely. *Source:* https://www.postgresql.org/docs/current/explicit-locking.html
- ★ **BE-MIG-2** Adding an index without CONCURRENTLY blocks writes. *Signal:* Writes stall during migration. *Test:* Run the migration with writes in flight. *Source:* https://github.com/ankane/strong_migrations
- **BE-MIG-3** Column with a volatile default rewrites the whole table. *Signal:* Long migration; disk growth. *Test:* Run on a 10M-row copy; time it. *Source:* https://www.postgresql.org/docs/current/ddl-alter.html
- **BE-MIG-4** Setting NOT NULL or adding a foreign key or check scans the table under lock. *Signal:* Long lock on large tables. *Test:* Use a not-valid constraint, then validate later. *Source:* https://github.com/ankane/strong_migrations
- ★ **BE-MIG-5** Renaming or dropping a column breaks the old code that still runs during a rolling deploy. *Signal:* Errors only during deploy. *Test:* Run old app against the new schema. *Source:* https://github.com/ankane/strong_migrations
- ★ **BE-MIG-6** Backfill runs as one huge transaction or UPDATE and locks rows, bloats the table and lags replicas. *Signal:* Replica lag; long locks. *Test:* Run in batches with sleeps; watch lag. *Source:* https://github.com/ankane/strong_migrations
- **BE-MIG-7** Backfill is not resumable or not idempotent; a crash restarts from zero or double-applies. *Signal:* Partial data after an abort. *Test:* Kill the backfill midway; rerun. *Source:* (verify)
- **BE-MIG-8** Migration cannot be rolled back, and no one tested the rollback. *Signal:* Stuck after a bad deploy. *Test:* Run down-then-up on a copy. *Source:* (verify)
- ★ **BE-MIG-9** Old and new app versions run together (rolling deploy) and disagree on schema, message format or API. *Signal:* Errors during deploy; unknown-field crashes. *Test:* Run version N and N+1 against the same DB and queue. *Source:* https://12factor.net/
- **BE-MIG-10** Client and server version skew: old mobile or desktop builds call new API shapes forever. *Signal:* Errors from old app versions. *Test:* Replay old-client requests against the new server. *Source:* (verify)
- **BE-MIG-11** Feature flag state differs between instances or between flag service and cache (flag drift). *Signal:* Same user sees different behavior per request. *Test:* Flip a flag and call 10 instances. *Source:* (verify)
- **BE-MIG-12** Expand and contract not followed: code and schema removed in one release. *Signal:* Rollback impossible. *Test:* Check that each release works with both schema states. *Source:* https://github.com/ankane/strong_migrations
- **BE-MIG-13** Deploy lacks readiness checks; traffic goes to instances that are still starting or caching cold. *Signal:* 5xx at each deploy. *Test:* Deploy under load; count errors. *Source:* https://sre.google/sre-book/addressing-cascading-failures/
- **BE-MIG-14** Config changes (env vars, internal files) go out globally at once with no staging or kill switch. *Signal:* One bad file breaks every node. *Test:* Push a malformed config in staging; assert validation and a kill switch. *Source:* https://blog.cloudflare.com/18-november-2025-outage/
- **BE-MIG-15** Migration or cleanup script takes IDs of the wrong type and deletes live data. *Signal:* Mass deletion. *Test:* Run against staging with real-shaped IDs; use soft delete. *Source:* https://www.atlassian.com/blog/atlassian-engineering/post-incident-review-april-2022-outage

## Rate limits, quotas, cost

- ★ **BE-LIM-1** Quota check and decrement are two steps, so parallel requests all pass and overspend. *Signal:* Usage above the limit. *Test:* Fire 50 parallel requests at limit minus 1; assert one passes. *Source:* (verify)
- ★ **BE-LIM-2** Limit keys on a spoofable header (X-Forwarded-For) from outside the proxy. *Signal:* Attacker rotates header and bypasses limit. *Test:* Send a forged header from outside; assert it is ignored. *Source:* (verify)
- **BE-LIM-3** Rate limit has no Retry-After and clients hammer. *Signal:* Retry rate stays high after 429. *Test:* Check 429 response headers. *Source:* https://platform.claude.com/docs/en/api/rate-limits
- **BE-LIM-4** Usage counters reset by timezone or server clock, so users get double or zero allowance on the boundary. *Signal:* Daily quota resets at odd hours. *Test:* Run quota check across midnight in two zones. *Source:* (verify)
- **BE-LIM-5** Cost per request unbounded: no cap on tokens, file size, page count, or fan-out per user. *Signal:* Bill spikes from one account. *Test:* Send the largest allowed input; compute cost. *Source:* (verify)
- **BE-LIM-6** Per-user and global spend caps are missing; a bug or loop runs up the bill. *Signal:* Provider cost graph climbs overnight. *Test:* Simulate a loop; assert a cap stops it. *Source:* https://platform.claude.com/docs/en/api/rate-limits
- **BE-LIM-7** Background retries or loops multiply cost when an upstream fails (each retry is paid). *Signal:* Cost per success rises during incidents. *Test:* Fail 50% of calls in a fake; sum paid calls. *Source:* https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter

## Auth, tokens, sessions

- ★ **BE-AUTH-1** Refresh token race: two tabs or devices refresh at once; rotation invalidates one and logs the user out. *Signal:* Random sign-outs; "invalid_grant" errors. *Test:* Fire two refreshes with the same token; assert grace window or single-flight. *Source:* (verify)
- **BE-AUTH-2** Access token expires mid-request or mid-upload and the client does not retry once with a new token. *Signal:* 401 bursts near token expiry. *Test:* Set 5 s token life; run a long upload. *Source:* (verify)
- ★ **BE-AUTH-3** Authorization checked in the UI but not on the server (IDOR, broken access control). *Signal:* Another user's ID returns data. *Test:* Request user B's resource as user A; expect 403 or 404. *Source:* (verify)
- **BE-AUTH-4** Sessions across many devices: logout or password change leaves other sessions alive. *Signal:* Old sessions still work. *Test:* Sign in on two clients; change password on one. *Source:* (verify)
- **BE-AUTH-5** Clock skew makes valid tokens look expired or not yet valid. *Signal:* Auth fails on some hosts. *Test:* Skew a host clock 2 min; allow small leeway. *Source:* https://docs.stripe.com/webhooks
- **BE-AUTH-6** Token or API key is in URLs, logs or client bundle. *Signal:* Secrets in access logs. *Test:* Grep logs and bundles for key patterns. *Source:* (verify)
- **BE-AUTH-7** Password reset or magic-link tokens are reusable, long-lived or not bound to the account. *Signal:* Old link still works. *Test:* Use a link twice and after expiry. *Source:* (verify)
- **BE-AUTH-8** JWT validation skips algorithm, audience or expiry checks. *Signal:* Forged tokens accepted. *Test:* Send alg=none and wrong-aud tokens. *Source:* (verify)
- **BE-AUTH-9** No brute-force or credential-stuffing limits on login and reset. *Signal:* Many failed logins from one IP or on one account. *Test:* Send 100 bad logins; expect throttle. *Source:* (verify)

## Payments and billing

- ★ **BE-PAY-1** Fulfillment depends on the browser success redirect, not the webhook, so it fails if the user closes the tab. *Signal:* Paid but no access. *Test:* Pay and close the tab before redirect; assert access. *Source:* https://docs.stripe.com/webhooks
- **BE-PAY-2** Failed renewals (expired card, bank decline) have no retry, grace period or notice. *Signal:* Churn spikes; access cut instantly. *Test:* Use a test card that declines on renewal. *Source:* (verify)
- ★ **BE-PAY-3** Refund or chargeback does not revoke access or reverse credits. *Signal:* Refunded users keep paid features. *Test:* Refund in test mode; assert state. *Source:* (verify)
- **BE-PAY-4** Money stored as floats, or currency exponent assumed 2 (JPY has 0, KWD has 3). *Signal:* Off-by-cent totals; 100x errors. *Test:* Charge 1 JPY and 1 KWD; compare amounts. *Source:* (verify)
- **BE-PAY-5** Tax, VAT and rounding differ by region and by line versus total. *Signal:* Invoice totals differ by a cent. *Test:* Test an EU address and a US state with tax. *Source:* (verify)
- **BE-PAY-6** Plan change mid-cycle (upgrade, downgrade, pause) has wrong proration or double charge. *Signal:* Support tickets about amounts. *Test:* Change plan on day 15 of a 30-day cycle. *Source:* (verify)
- ★ **BE-PAY-7** Payment is created twice on double click or retry. *Signal:* Two charges for one order. *Test:* Click pay twice quickly; use idempotency keys. *Source:* https://docs.stripe.com/api/idempotent_requests
- **BE-PAY-8** Webhook for a subscription changes arrives before the local record exists. *Signal:* Missing customer link. *Test:* Deliver the event before the customer-create returns. *Source:* https://docs.stripe.com/webhooks
- **BE-PAY-9** 3-D Secure or bank redirect leaves the payment pending for a long time. *Signal:* Orders stuck "pending". *Test:* Use a test card requiring authentication; abandon it. *Source:* (verify)
- **BE-PAY-10** Test and live mode keys, price IDs or webhook secrets mixed up between environments. *Signal:* Live charge in test, or the reverse. *Test:* Check config per environment on deploy. *Source:* https://docs.stripe.com/webhooks

## Email and notifications

- ★ **BE-MAIL-1** Mail lands in spam because SPF, DKIM or DMARC is missing or misaligned. *Signal:* Low open rate; "authentication failed" in headers. *Test:* Send to a mailbox tester; read the auth results. *Source:* (verify)
- **BE-MAIL-2** Bounces and complaints are not processed; the system keeps mailing dead addresses. *Signal:* Provider reputation warnings. *Test:* Send to a bounce simulator; assert the address is suppressed. *Source:* (verify)
- **BE-MAIL-3** Email sending is inside the request and blocks it, or fails the request when the provider is down. *Signal:* Slow signup; 500 on provider outage. *Test:* Fail the mail fake; assert the request still succeeds and mail is queued. *Source:* (verify)
- ★ **BE-MAIL-4** Provider daily cap or rate limit is hit (signup spike), so verification mail is dropped. *Signal:* Verification emails missing at peak. *Test:* Send 2x the daily cap in a fake. *Source:* (verify)
- **BE-MAIL-5** Same email is sent twice on job retry. *Signal:* User gets duplicates. *Test:* Retry the job; assert one send. *Source:* https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues-at-least-once-delivery.html
- **BE-MAIL-6** Notification prefs and unsubscribe are not honored or not legally required headers (List-Unsubscribe). *Signal:* Complaints. *Test:* Unsubscribe; send again. *Source:* (verify)

## File uploads, object storage, CDN

- ★ **BE-FILE-1** Upload size limit differs across layers (proxy, framework, app), so large files fail with a vague error. *Signal:* 413 or reset connections. *Test:* Upload 1 byte over each limit. *Source:* https://platform.claude.com/docs/en/api/errors
- **BE-FILE-2** File type trusted by extension or Content-Type; content is different. *Signal:* Scripts or HTML served as images. *Test:* Upload a renamed file; assert magic-byte check. *Source:* (verify)
- **BE-FILE-3** No malware scan or sandbox for user files that others download. *Signal:* Reports of infected files. *Test:* Upload the EICAR test file. *Source:* (verify)
- **BE-FILE-4** Resumable upload not available; a drop at 99% restarts from zero. *Signal:* Failed large uploads on mobile. *Test:* Cut the connection at 99%; resume. *Source:* (verify)
- **BE-FILE-5** Orphaned objects: the upload succeeded but the database row failed (or the reverse). *Signal:* Storage cost grows; broken links. *Test:* Fail the DB write after upload; assert cleanup. *Source:* (verify)
- ★ **BE-FILE-6** Presigned URLs live too long, or are guessable or shared. *Signal:* Files accessed after access was removed. *Test:* Use an expired URL; assert 403. *Source:* (verify)
- **BE-FILE-7** Eventual consistency or replication lag: object read right after write returns old or missing data. *Signal:* Intermittent 404 after upload. *Test:* Read immediately after write in a loop. *Source:* (verify)
- ★ **BE-FILE-8** CDN keeps serving an old file or a private response after change (cache key or invalidation gap). *Signal:* Stale assets; another user's response. *Test:* Change a file; request through the CDN; check Cache-Control and Vary. *Source:* (verify)
- **BE-FILE-9** Zip bombs, huge images or PDFs with thousands of pages exhaust CPU. *Signal:* CPU and memory spikes in the converter. *Test:* Upload a decompression bomb fixture. *Source:* (verify)

## LLM and speech APIs

- ★ **BE-LLM-1** 429 rate limit handled by instant retry; Retry-After header ignored. *Signal:* Retry storms; repeated 429. *Test:* Return 429 with retry-after from a fake; assert wait. *Source:* https://platform.claude.com/docs/en/api/rate-limits
- ★ **BE-LLM-2** Monthly spend cap reached returns an error that looks like a rate limit but has no Retry-After; retries never help. *Signal:* 429 or 400 with a spend-limit message. *Test:* Return that error from a fake; assert no retry and an alert. *Source:* https://platform.claude.com/docs/en/api/rate-limits
- **BE-LLM-3** Sudden traffic increase triggers a ramp-limit 429 even under the per-minute limits. *Signal:* 429 after a bulk job starts. *Test:* Start a job at full rate; ramp slowly instead. *Source:* https://platform.claude.com/docs/en/api/rate-limits
- ★ **BE-LLM-4** 5xx and 529 overload errors are not retried with backoff, or retried without limit. *Signal:* User sees raw error; cost climbs. *Test:* Fake returns 529 3 times then success. *Source:* https://platform.claude.com/docs/en/api/errors
- **BE-LLM-5** Streaming: an error event can arrive after HTTP 200, and SDKs do not retry it. *Signal:* Truncated answers shown as complete. *Test:* Inject an error event mid-stream; assert the UI shows failure. *Source:* https://platform.claude.com/docs/en/api/errors
- ★ **BE-LLM-6** Stream disconnects mid-answer (mobile, proxy, sleep) and partial text is saved as final. *Signal:* Cut-off messages in history. *Test:* Kill the connection after 40 tokens. *Source:* https://platform.claude.com/docs/en/api/errors
- **BE-LLM-7** Proxy or load balancer buffers or times out long streams. *Signal:* Answers appear all at once or cut at 60 s. *Test:* Stream through the production proxy for 3 minutes. *Source:* https://platform.claude.com/docs/en/api/errors
- **BE-LLM-8** Long non-streaming requests hit time limits (504 timeout_error). *Signal:* Timeouts on large outputs. *Test:* Request a big output without streaming. *Source:* https://platform.claude.com/docs/en/api/errors
- **BE-LLM-9** Request too large (413) from long history, images or files. *Signal:* 413 for long chats. *Test:* Send a request over the size limit; assert trimming. *Source:* https://platform.claude.com/docs/en/api/errors
- ★ **BE-LLM-10** Model returns malformed or non-schema JSON, or text around the JSON. *Signal:* Parse errors. *Test:* Feed truncated, fenced and extra-key JSON to the parser. *Source:* (verify)
- **BE-LLM-11** Output cut at max_tokens and treated as complete. *Signal:* Mid-sentence endings; stop_reason is max_tokens. *Test:* Set max_tokens to 20; assert the app detects it. *Source:* (verify)
- **BE-LLM-12** Model refuses or returns safety text and the app shows it as the answer or loops. *Signal:* "I can't help" stored as data. *Test:* Fake a refusal; assert a clear path. *Source:* (verify)
- **BE-LLM-13** Model is deprecated or renamed, and calls fail on a date. *Signal:* 404 or errors after sunset date. *Test:* Track the model list; test with a retired model name. *Source:* (verify)
- **BE-LLM-14** Prompt changes or model upgrades change output format silently. *Signal:* Parser failures after upgrade. *Test:* Run saved examples on the new model. *Source:* (verify)
- **BE-LLM-15** Cost runaway from agent loops, huge context, or retries; no per-user token cap. *Signal:* Token spend per user spikes. *Test:* Loop a fake agent; assert a step and token cap. *Source:* https://platform.claude.com/docs/en/api/rate-limits
- **BE-LLM-16** User text injected into prompts overrides instructions (prompt injection) and triggers tools. *Signal:* Tool calls the user did not ask for. *Test:* Put "ignore previous instructions" in a document; check tool use. *Source:* (verify)
- **BE-LLM-17** Speech APIs: audio chunk size, sample rate or format is wrong, so transcripts are empty or garbled. *Signal:* Empty transcript; low confidence. *Test:* Send 8 kHz, stereo and silent audio. *Source:* (verify)
- **BE-LLM-18** Speech streaming socket drops or idles out, and the final transcript is lost. *Signal:* Missing last words. *Test:* Drop the socket before the final event. *Source:* (verify)
- **BE-LLM-19** Speech or LLM provider is down; no fallback or a clear message. *Signal:* All voice features fail. *Test:* Block the provider host; check the UX. *Source:* https://sre.google/sre-book/addressing-cascading-failures/

## Third-party APIs and partial failures

- ★ **BE-EXT-1** A multi-step operation (charge, write, email) fails halfway and leaves inconsistent state. *Signal:* Orders paid but not recorded. *Test:* Fail each step in turn with fault injection. *Source:* (verify)
- **BE-EXT-2** Third-party API changes its response, version or fields without notice. *Signal:* Parse errors after provider release. *Test:* Pin version; add contract tests with recorded fixtures. *Source:* https://docs.stripe.com/webhooks
- **BE-EXT-3** Third-party calls are made inside a database transaction. *Signal:* Locks held during outage. *Test:* Make the API slow; check transaction age. *Source:* https://www.postgresql.org/docs/current/explicit-locking.html
- **BE-EXT-4** Partner outage with no status check; your health page says green. *Signal:* Users report errors; dashboards green. *Test:* Fail the partner; assert a degraded state. *Source:* https://github.blog/news-insights/company-news/oct21-post-incident-analysis/
- **BE-EXT-5** Webhook or poll misses an event, and nothing reconciles state. *Signal:* Local state drifts from the provider. *Test:* Drop one event; assert a periodic reconcile fixes it. *Source:* https://github.blog/news-insights/company-news/oct21-post-incident-analysis/
- **BE-EXT-6** Credentials for a third party expire (OAuth refresh, API key rotation) with no alert. *Signal:* Sudden 401s from a connector. *Test:* Revoke the token in a fake. *Source:* (verify)

## Observability, backups, secrets, residency

- ★ **BE-OPS-1** Backups exist but restore was never tested, and full rebuild takes far longer than planned. *Signal:* Recovery time unknown. *Test:* Restore a backup to a fresh cluster and time it. *Source:* https://github.blog/news-insights/company-news/oct21-post-incident-analysis/
- ★ **BE-OPS-2** PII or secrets written to logs, traces, error reports or analytics. *Signal:* Emails, tokens, prompts in log search. *Test:* Run a flow with fake PII; grep all sinks. *Source:* (verify)
- **BE-OPS-3** Alerts are on causes (CPU) not symptoms (errors, latency), or too noisy to read. *Signal:* Pages ignored; incidents found by users. *Test:* Break a feature in staging; see if the right alert fires. *Source:* https://sre.google/sre-book/monitoring-distributed-systems/
- **BE-OPS-4** No request ID or trace ID passes through services, queues and third parties. *Signal:* Cannot follow one request. *Test:* Send one request; find it in every log. *Source:* (verify)
- **BE-OPS-5** Secrets rotation was never practiced; rotating breaks consumers or needs downtime. *Signal:* Outage during rotation. *Test:* Rotate a key in staging; keep old and new valid for a window. *Source:* https://docs.stripe.com/webhooks
- **BE-OPS-6** Secrets in code, env dumps or crash reports. *Signal:* Secret scanner hits. *Test:* Run a secret scanner on the repo and images. *Source:* https://12factor.net/
- ★ **BE-OPS-7** Data residency: user data or backups are stored, or sent to a provider, in a region the contract forbids. *Signal:* Region fields in the cloud console. *Test:* List stores, caches, logs and vendors by region. *Source:* (verify)
- **BE-OPS-8** A global kill switch is absent for risky features. *Signal:* Cannot stop a bad rollout quickly. *Test:* Flip the switch in staging; time the effect. *Source:* https://blog.cloudflare.com/18-november-2025-outage/
- **BE-OPS-9** Internally generated config or data files are not validated like user input (size, count, schema). *Signal:* Crash on oversized or duplicate-filled file. *Test:* Feed a doubled file to the loader. *Source:* https://blog.cloudflare.com/18-november-2025-outage/
- **BE-OPS-10** Crash or error reporting itself uses so many resources that it worsens the outage. *Signal:* CPU spent on dumps during incident. *Test:* Force a crash loop; measure the reporter. *Source:* https://blog.cloudflare.com/18-november-2025-outage/
- **BE-OPS-11** Cost spikes from logs, traces, egress or storage with no budget alert. *Signal:* Cloud bill jumps. *Test:* Set a budget alert; check per-service cost tags. *Source:* (verify)
- **BE-OPS-12** Cascading failure persists after the trigger is gone; recovery needs reduced load and slow ramp. *Signal:* Errors continue after the fix. *Test:* Fail a dependency, restore it, and watch the ramp. *Source:* https://slack.engineering/slacks-incident-on-2-22-22/
- **BE-OPS-13** Clock skew between hosts breaks ordering, TTLs, token checks and "last write wins". *Signal:* Events sort wrongly; early expiry. *Test:* Skew one host by 5 minutes. *Source:* https://docs.stripe.com/webhooks
