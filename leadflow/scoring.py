"""Transparent lead-scoring heuristics. Not predictive AI, no hidden outcomes."""
from decimal import Decimal, InvalidOperation

SERVICES = ("AI automation", "CRM integration", "Website development", "Custom software", "Other")
TIMELINES = ("Immediately", "Within 30 days", "1–3 months", "Exploring")
STAGES = ("new", "qualified", "contacted", "proposal", "won", "lost")

def parse_budget(raw):
    try:
        value = Decimal(str(raw if raw is not None else 0))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("budget must be a non-negative amount")
    if not value.is_finite() or value < 0 or value > 10_000_000:
        raise ValueError("budget must be between 0 and 10000000")
    return int(value.quantize(Decimal("1")))

def score_lead(lead):
    """Return a repeatable demo score and traceable reasons; not probability of closing."""
    score = 20
    reasons = ["Base inquiry: +20"]
    budget = parse_budget(lead.get("budget", 0))
    if budget >= 5000:
        score += 30; reasons.append("Stated budget ≥ $5,000: +30")
    elif budget >= 1000:
        score += 20; reasons.append("Stated budget ≥ $1,000: +20")
    elif budget >= 300:
        score += 10; reasons.append("Stated budget ≥ $300: +10")
    timeline = lead.get("timeline", "Exploring")
    if timeline not in TIMELINES:
        raise ValueError("Invalid timeline")
    if timeline == "Immediately":
        score += 25; reasons.append("Immediate timeline: +25")
    elif timeline == "Within 30 days":
        score += 20; reasons.append("Within 30 days: +20")
    elif timeline == "1–3 months":
        score += 10; reasons.append("One to three months: +10")
    service = lead.get("service", "Other")
    if service not in SERVICES:
        raise ValueError("Invalid service")
    if service != "Other":
        score += 15; reasons.append("Service type selected: +15")
    contact = str(lead.get("email", "")).strip()
    if "@" in contact:
        score += 10; reasons.append("Email supplied: +10")
    score = min(score, 100)
    segment = "High intent" if score >= 75 else "Warm" if score >= 50 else "Nurture"
    return {"score":score,"segment":segment,"reasons":reasons,"model":"rules-v1","predictive":False}

def followup_draft(lead):
    """Preview ONLY; never calls email, SMS, or CRM APIs."""
    name = str(lead["name"]).strip().split(" ")[0][:60]
    service = str(lead["service"])
    company = str(lead.get("company") or "your business")
    stage = str(lead["stage"])
    if stage == "won":
        subject = "Thank you — next steps"
        body = f"Hi {name},\n\nThank you for choosing to work with us on {service.lower()}. Let's agree on the next steps together.\n\nBest,\nThe Team"
    elif stage == "lost":
        subject = "Thanks for considering us"
        body = f"Hi {name},\n\nThanks for discussing your {service.lower()} needs. If priorities change, we'd be glad to reconnect.\n\nBest,\nThe Team"
    elif stage == "proposal":
        subject = f"Checking in on your {service.lower()} proposal"
        body = f"Hi {name},\n\nI wanted to check whether you had any questions about the proposed {service.lower()} work for {company}.\n\nHappy to clarify the scope or timeline.\n\nBest,\nThe Team"
    else:
        subject = f"Following up on {service.lower()}"
        body = f"Hi {name},\n\nThanks for your interest in {service.lower()} for {company}. Could we arrange a brief conversation to understand your goals and priorities?\n\nBest,\nThe Team"
    return {"to":lead["email"],"subject":subject,"body":body,"delivery":"draft_only",
            "sent":False,"personalization":"template","lead_id":lead["id"]}
