# NextGen LeadFlow CRM

**A high-fidelity, client-ready portfolio demo for CRM automation, lead qualification and review-first follow-up workflows.**

[**Open the interactive demo**](https://rajachanna.github.io/NextGen-LeadFlow-CRM/) · [NextGen Tech Solutions](https://www.nextgentechdev.com)

![LeadFlow dashboard screenshot](docs/desktop.png)

> **Truthful demo disclosure:** The hosted dashboard is a fictional workspace with sample leads and runs exclusively in your browser. It uses localStorage, not a shared customer database. The scoring system is a **transparent heuristic**, NOT a machine-learning prediction. Follow-up messages are **drafts only; no emails are sent**. Live HubSpot, GoHighLevel, Gmail, Twilio, CRM and external AI integrations are NOT connected to the hosted demo.

## What can you try?

- Premium desktop/mobile responsive workspace with sample-only KPIs, activity funnel, qualification donut and priority inbox.
- Live-feeling CRM Kanban board with six pipeline stages.
- Lead inbox with filtering, search, per-lead details, budget and timeline.
- Add an example lead and automatically calculate an explainable intent score, including individual reasons.
- Move a lead from New through Qualified, Contacted, Proposal, Won or Lost.
- Review and copy a personalized human-review follow-up email *without dispatching it*.
- Export fictional/browser-only leads to JSON or reset the sandbox.

## Backend capabilities

The **separate Python API** operates on an actual SQLite database when run locally or securely deployed. It is not connected to the GitHub Pages browser demo:

- Create and list leads, fetch one lead, update stage, read stage history and metrics.
- Deterministic score calculation from explicitly provided budget, timeline, service and email.
- Transactional SQLite persistence and idempotent signed intake webhook with external event IDs.
- HMAC-SHA256 request verification with five-minute timestamp tolerance.
- Bearer-key protected administrator API, request size limits and no arbitrary static file serving.
- Server-side **optional OpenAI Responses API** that can assist in drafting an email after credentials and permission are supplied, with safe template fallback.
- No automated outbound delivery, cold outreach, revenue tracking or hidden external actions.

**The premium demo is for sales/portfolio presentations; the API is a secure-by-default reference implementation, not production multi-tenant CRM software.**

## Start locally

Python 3.10+ required; the core backend uses **only standard-library Python**.

    git clone https://github.com/rajachanna/NextGen-LeadFlow-CRM.git
    cd NextGen-LeadFlow-CRM
    python3 -m unittest discover -s tests -v
    node --check web/app.js

    export LEADFLOW_ADMIN_KEY="replace-with-your-own-long-random-admin-secret"
    export LEADFLOW_INGEST_KEY="replace-with-a-separate-long-random-webhook-secret"
    python3 server.py --host 127.0.0.1 --port 8995

Open http://127.0.0.1:8995.

These secrets are examples, never use them in production. Admin methods return HTTP 503 until a 24+ character admin key is configured.

## REST endpoints

| Method | Endpoint | Access | Behavior |
|---|---|---|---|
| GET | /api/health | Public | Service readiness and explicit integration status |
| GET | /api/leads | Admin bearer token | List database leads |
| GET | /api/leads/{id} | Admin bearer token | One lead and scoring reasons |
| POST | /api/leads | Admin bearer token | Validate, create and score lead |
| PATCH | /api/leads/{id}/stage | Admin bearer token | Move stage, write event |
| GET | /api/metrics | Admin bearer token | Real DB counts, not invented revenue |
| GET | /api/events | Admin bearer token | Audit-friendly event history |
| POST | /api/followups/preview | Admin bearer token | Draft a follow-up for human review |
| POST | /api/ingest | Signed webhook | Idempotent lead-form ingestion |

Example of a local manual lead:

    curl -X POST http://127.0.0.1:8995/api/leads \
      -H "Authorization: Bearer $LEADFLOW_ADMIN_KEY" \
      -H "Content-Type: application/json" \
      -d '{"name":"Example Contact","email":"example@example.test","company":"Sample LLC","service":"AI automation","budget":2000,"timeline":"Within 30 days","source":"website"}'

See [integration/deployment guide](docs/DEPLOYMENT.md) for webhook signatures, optional model parameters and production constraints.

## Structure

    web/                 Interactive public portfolio demo, browser-only
      index.html          Accessible workspace and modals
      styles.css          Responsive design system
      app.js              Sample leads, qualification, Kanban, copy/email drafts
    leadflow/
      scoring.py          Explainable lead scoring and safe template drafting
      store.py            Persistent SQLite CRM records and event trail
      api.py              Authenticated local REST and signed webhook
      ai.py               Optional server-side OpenAI Responses drafting
    tests/
      test_core.py        Unit, integration and signed-webhook tests
    docs/
      DEPLOYMENT.md       Operational and security boundaries
    .github/workflows/
      ci.yml              Backend and frontend syntax checks
      pages.yml           Publish web/ static demo to GitHub Pages

## Security and business readiness

The backend binds only to 127.0.0.1 by default. Do not publish the reference Python HTTP server directly without HTTPS reverse proxy, strong identity and authorization, ingress throttling, monitoring, retention/deletion, backup and restore, signed payload replay controls and a privacy/consent review. Signed webhooks provide authentication and timestamp checks, plus external event idempotency; they do not guarantee network-level abuse prevention.

The public site does not expose a backend bearer key, webhook key or AI provider secret, and does not upload browser demo contacts to any server. Optional OpenAI drafting needs **OPENAI_API_KEY** and **OPENAI_MODEL** on the backend only; business and customer data sent to the provider must be authorized and compliant with your privacy requirements.

## Business offer

An example client-specific engagement: **"I connect your website inquiries to a CRM, qualify leads transparently, flag high-priority requests and draft follow-ups for your sales team to approve."** Price depends on real tools, access, integration complexity and testing. The sample dashboard does not demonstrate a past client's results.

© 2026 NextGen Tech Solutions — MIT License.

---

### Contact & Collaboration

**Telegram:** [@Mukhtiarali_99](https://t.me/Mukhtiarali_99)
