# Deploying NextGen LeadFlow CRM safely

## Architecture and demo boundaries

The GitHub Pages showcase hosts only web/. It is a complete sandbox but does **not** connect to the backend. Its sample names, companies, scores and won opportunities are fictional; they are not proof of sales results or lead-generation effectiveness.

The Python backend uses persistent SQLite files; it only accepts authenticated administrator requests or a valid HMAC-signed intake webhook. The optional AI drafting mode is server-side only and **not** active by default.

## Run the API

Requires Python 3.10 or later:

    export LEADFLOW_ADMIN_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(40))')"
    export LEADFLOW_INGEST_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(40))')"
    export LEADFLOW_DB="./data/leadflow.sqlite3"
    python3 server.py --host 127.0.0.1 --port 8995

Use separate secrets for admin and ingest; do not store them in public web/ files or commit them to GitHub. Ensure SQLite and its containing directory are private and backed up. The app defaults to local bind intentionally.

## HMAC webhook contract

Create JSON with a unique external_id, for example:

    {"external_id":"form-0001","name":"Avery Example","email":"avery@example.test","service":"CRM integration","budget":1500,"timeline":"Within 30 days","source":"contact-form"}

To sign, take raw HTTP bytes. Compute HMAC-SHA256(key, ASCII(timestamp) + b"." + raw_body). Supply:

- X-LeadFlow-Timestamp: current Unix seconds (10 digits)
- X-LeadFlow-Signature: lowercase hex digest (64 digits)
- Content-Type: application/json

The server rejects payloads older/newer than five minutes, invalid signatures, invalid emails, unknown services/timelines and large bodies. Duplicate external_id values return the existing ID rather than creating a new lead. **This is idempotency, not perfect replay prevention**; rotate the key and consider persistent nonce protection and ingress restrictions for high-risk deployments. Do not assume webhook delivery is available simply because code exists.

## Optional provider-assisted follow-up

After permission and privacy review, set OPENAI_API_KEY and OPENAI_MODEL via private server environment. Submit use_ai=true on a protected POST /api/followups/preview request. The backend makes a single constrained Responses API call with store=false and short output; errors fall back to an ordinary template. The customer name, company, service and timeline are sent to the provider on this path. **No message is sent to the recipient.** Verify the model name with current provider availability before enabling; use spend limits and redact unnecessary details.

## Production requirements (NOT implemented)

- Reverse proxy TLS; identity and granular access control
- CORS rules where needed, rate limiting, firewall and request logging with PII redaction
- Webhook retries, transient fault handling, unique event IDs, replay prevention
- Real consented provider integrations: HubSpot, GoHighLevel, email, calendar, etc.
- Real mail delivery queue, deduplication, unsubscribe/consent, bounce reporting
- Organization/user segregation, tenant isolation and privacy/deletion controls
- Secrets rotation, backups, restore tests, audit logs and event monitoring
- Integration-specific regression tests and acceptance criteria
- LLM evaluation, hallucination controls and token/cost observability if enabling model drafting

The app is a **portfolio reference and proof of implementation skill** and should not be represented as a fully deployed customer production CRM.
