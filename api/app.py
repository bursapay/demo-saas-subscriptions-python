"""
BursaPay SaaS Subscriptions Demo — API Variant (Flask)
======================================================
Uses raw `requests` HTTP calls — no SDK dependency.
Webhook signature is verified manually using HMAC-SHA512 over the raw
request body, matching the BursaPay signature algorithm exactly.

Usage:
    cp .env.example .env   # fill in your keys
    pip install -r requirements.txt
    python app.py          # or: flask run
"""
import hashlib
import hmac as hmac_module
import json
import os
import sys
from datetime import datetime

import requests
from dotenv import load_dotenv

# Load .env before anything else so env vars are available for the startup guard
load_dotenv()

_missing = []
if not os.environ.get("BURSAPAY_SECRET_KEY"):
    _missing.append("BURSAPAY_SECRET_KEY")
if not os.environ.get("BURSAPAY_BASE_URL"):
    _missing.append("BURSAPAY_BASE_URL")

if _missing:
    for var in _missing:
        print(f"[BursaPay] ERROR: Required environment variable '{var}' is not set.")
    sys.exit(1)

SECRET_KEY = os.environ["BURSAPAY_SECRET_KEY"]
BASE_URL = os.environ["BURSAPAY_BASE_URL"].rstrip("/")

HEADERS = {
    "Authorization": f"Bearer {SECRET_KEY}",
    "Content-Type": "application/json",
}

from flask import Flask, redirect, render_template_string, request, url_for

app = Flask(__name__)

# ── Helper: manual HMAC-SHA512 signature verification ────────────────────────


def _verify_webhook_signature(payload: bytes, signature: str, secret: str) -> bool:
    """
    Replicate BursaPay.verify_webhook_signature without the SDK.

    BursaPay signs the raw request body bytes with HMAC-SHA512 using the
    webhook signing secret.  The resulting hex digest is sent as the value of
    the ``X-BursaPay-Signature`` header.

    Parameters
    ----------
    payload   : bytes   Raw request body (do NOT decode first).
    signature : str     Value of the ``X-BursaPay-Signature`` header.
    secret    : str     Webhook signing secret from the BursaPay portal.

    Returns
    -------
    bool    True if the signature is valid.
    """
    if not secret or not signature:
        return False
    expected = hmac_module.new(
        secret.encode("utf-8"),
        payload,
        hashlib.sha512,
    ).hexdigest()
    return hmac_module.compare_digest(expected, signature)


# ── Plan creation at startup ──────────────────────────────────────────────────

STARTER_PLAN_ID = None
PRO_PLAN_ID = None


def _create_plan(name: str, amount: int, interval: str) -> dict | None:
    """
    Create a subscription plan via raw HTTP.
    Returns the parsed response data dict, or None on failure.
    """
    url = f"{BASE_URL}/subscriptions/plans/"
    payload = {"name": name, "amount": amount, "interval": interval}
    try:
        resp = requests.post(url, json=payload, headers=HEADERS)
    except requests.RequestException as exc:
        print(f"[BursaPay] WARNING: Network error creating plan '{name}': {exc}")
        return None

    if not resp.ok:
        print(
            f"[BursaPay] WARNING: Could not create plan '{name}' "
            f"(HTTP {resp.status_code}): {resp.text}"
        )
        return None

    return resp.json().get("data", resp.json())


_starter_data = _create_plan("Starter", 2000, "monthly")
if _starter_data:
    STARTER_PLAN_ID = _starter_data.get("id")
    print(
        f"[BursaPay] Created plan 'Starter' "
        f"(id={STARTER_PLAN_ID}, amount=2000, interval=monthly)"
    )

_pro_data = _create_plan("Pro", 5000, "monthly")
if _pro_data:
    PRO_PLAN_ID = _pro_data.get("id")
    print(
        f"[BursaPay] Created plan 'Pro' "
        f"(id={PRO_PLAN_ID}, amount=5000, interval=monthly)"
    )

# ── HTML templates ────────────────────────────────────────────────────────────

_BASE_HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>BursaPay Demo — SaaS Subscriptions (API)</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: #f5f7fa; color: #1a202c; margin: 0; padding: 2rem;
    }
    .card {
      background: #fff; border-radius: 12px; padding: 2rem;
      max-width: 560px; margin: 2rem auto;
      box-shadow: 0 2px 12px rgba(0,0,0,.08);
    }
    h1 { font-size: 1.5rem; margin-bottom: 1.25rem; }
    label { display: block; font-size: .875rem; font-weight: 600; margin-bottom: .25rem; }
    input {
      width: 100%; padding: .6rem .9rem; border: 1px solid #cbd5e0;
      border-radius: 8px; font-size: 1rem; margin-bottom: 1rem;
    }
    button {
      width: 100%; padding: .75rem; border: none; border-radius: 8px;
      background: #4f46e5; color: #fff; font-size: 1rem; font-weight: 600;
      cursor: pointer;
    }
    button:hover { background: #4338ca; }
    .plan-grid {
      display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; margin-bottom: 1.5rem;
    }
    .plan-card {
      border: 2px solid #e2e8f0; border-radius: 10px; padding: 1.25rem; text-align: center;
    }
    .plan-card:hover { border-color: #4f46e5; }
    .plan-name { font-size: 1.1rem; font-weight: 700; margin-bottom: .5rem; }
    .plan-price { font-size: 1.75rem; font-weight: 800; color: #4f46e5; margin-bottom: .25rem; }
    .plan-interval { font-size: .8rem; color: #718096; margin-bottom: 1rem; }
    .plan-card form { margin: 0; }
    .plan-card input { margin-bottom: .75rem; }
    .plan-card button { padding: .6rem; font-size: .9rem; }
    .badge { display: inline-block; padding: .2rem .6rem; border-radius: 9999px; font-size: .75rem; font-weight: 700; }
    .badge-success { background: #d1fae5; color: #065f46; }
    .badge-error   { background: #fee2e2; color: #991b1b; }
    .badge-pending { background: #fef3c7; color: #92400e; }
    .detail-row {
      display: flex; justify-content: space-between; padding: .5rem 0;
      border-bottom: 1px solid #f0f0f0; font-size: .9rem;
    }
    .detail-row:last-child { border-bottom: none; }
    .back-link {
      display: block; text-align: center; margin-top: 1.25rem;
      color: #4f46e5; text-decoration: none; font-size: .875rem;
    }
    .error-box {
      background: #fff5f5; border: 1px solid #feb2b2; border-radius: 8px;
      padding: 1rem; color: #c53030; margin-bottom: 1rem; font-size: .9rem;
    }
    .info-box {
      background: #ebf8ff; border: 1px solid #90cdf4; border-radius: 8px;
      padding: 1rem; color: #2c5282; margin-bottom: 1rem; font-size: .9rem;
    }
    .variant-badge {
      display: inline-block; background: #fef3c7; color: #92400e;
      border: 1px solid #fcd34d; border-radius: 6px;
      font-size: .75rem; font-weight: 600; padding: .15rem .5rem;
      margin-left: .5rem; vertical-align: middle;
    }
  </style>
</head>
<body>
  {% block content %}{% endblock %}
</body>
</html>
"""

_INDEX_HTML = _BASE_HTML.replace(
    "{% block content %}{% endblock %}",
    """
  <div class="card">
    <h1>
      📦 BursaPay SaaS Subscriptions
      <span class="variant-badge">API variant</span>
    </h1>
    <p style="color:#718096; margin-bottom:1.5rem;">
      Choose a plan to get started. You'll be charged on a monthly basis.
    </p>

    {% if error %}
    <div class="error-box">{{ error }}</div>
    {% endif %}

    <div class="plan-grid">
      {% if starter_plan_id %}
      <div class="plan-card">
        <div class="plan-name">Starter</div>
        <div class="plan-price">₦2,000</div>
        <div class="plan-interval">/ month</div>
        <form action="/checkout" method="POST">
          <input type="hidden" name="plan_id"   value="{{ starter_plan_id }}">
          <input type="hidden" name="plan_name" value="Starter">
          <input type="hidden" name="amount"    value="2000">
          <label for="email_starter">Email</label>
          <input type="email" id="email_starter" name="email"
                 placeholder="you@example.com" required>
          <button type="submit">Subscribe</button>
        </form>
      </div>
      {% else %}
      <div class="plan-card" style="opacity:.5;">
        <div class="plan-name">Starter</div>
        <div class="plan-price">₦2,000</div>
        <div class="plan-interval">/ month</div>
        <div class="error-box" style="font-size:.8rem;">Plan unavailable</div>
      </div>
      {% endif %}

      {% if pro_plan_id %}
      <div class="plan-card">
        <div class="plan-name">Pro</div>
        <div class="plan-price">₦5,000</div>
        <div class="plan-interval">/ month</div>
        <form action="/checkout" method="POST">
          <input type="hidden" name="plan_id"   value="{{ pro_plan_id }}">
          <input type="hidden" name="plan_name" value="Pro">
          <input type="hidden" name="amount"    value="5000">
          <label for="email_pro">Email</label>
          <input type="email" id="email_pro" name="email"
                 placeholder="you@example.com" required>
          <button type="submit">Subscribe</button>
        </form>
      </div>
      {% else %}
      <div class="plan-card" style="opacity:.5;">
        <div class="plan-name">Pro</div>
        <div class="plan-price">₦5,000</div>
        <div class="plan-interval">/ month</div>
        <div class="error-box" style="font-size:.8rem;">Plan unavailable</div>
      </div>
      {% endif %}
    </div>
  </div>
""",
)

_CALLBACK_HTML = _BASE_HTML.replace(
    "{% block content %}{% endblock %}",
    """
  <div class="card">
    <h1>Subscription Status</h1>

    {% if error %}
    <div class="error-box">{{ error }}</div>
    {% endif %}

    {% if payment_status %}
    <div class="detail-row">
      <span>Payment</span>
      <span class="badge {{ 'badge-success' if payment_status == 'success' else 'badge-error' }}">
        {{ payment_status | upper }}
      </span>
    </div>
    {% endif %}

    {% if reference %}
    <div class="detail-row">
      <span>Reference</span>
      <strong>{{ reference }}</strong>
    </div>
    {% endif %}

    {% if subscription_status %}
    <div class="detail-row">
      <span>Subscription</span>
      <span class="badge
        {% if subscription_status == 'active' %}badge-success
        {% elif subscription_status in ('cancelled', 'past_due') %}badge-error
        {% else %}badge-pending{% endif %}">
        {{ subscription_status | upper }}
      </span>
    </div>
    {% endif %}

    {% if subscription_id %}
    <div class="detail-row">
      <span>Subscription ID</span>
      <strong>{{ subscription_id }}</strong>
    </div>
    {% endif %}

    {% if next_charge_at %}
    <div class="detail-row">
      <span>Next charge</span>
      <span>{{ next_charge_at }}</span>
    </div>
    {% endif %}

    <a href="/" class="back-link">← Back to plans</a>
  </div>
""",
)

_ERROR_HTML = _BASE_HTML.replace(
    "{% block content %}{% endblock %}",
    """
  <div class="card">
    <h1>Something went wrong</h1>
    <div class="error-box">{{ error }}</div>
    <a href="/" class="back-link">← Back to plans</a>
  </div>
""",
)

# ── Routes ────────────────────────────────────────────────────────────────────


@app.route("/", methods=["GET"])
def index():
    return render_template_string(
        _INDEX_HTML,
        error=None,
        starter_plan_id=STARTER_PLAN_ID,
        pro_plan_id=PRO_PLAN_ID,
    )


@app.route("/checkout", methods=["POST"])
def checkout():
    email = request.form.get("email", "").strip()
    plan_id = request.form.get("plan_id", "").strip()
    plan_name = request.form.get("plan_name", "Selected Plan").strip()
    amount_raw = request.form.get("amount", "").strip()

    if not email or not plan_id:
        return render_template_string(
            _INDEX_HTML,
            error="Email and plan selection are required.",
            starter_plan_id=STARTER_PLAN_ID,
            pro_plan_id=PRO_PLAN_ID,
        ), 400

    try:
        amount = float(amount_raw)
    except (ValueError, TypeError):
        return render_template_string(
            _INDEX_HTML,
            error="Invalid plan amount.",
            starter_plan_id=STARTER_PLAN_ID,
            pro_plan_id=PRO_PLAN_ID,
        ), 400

    # Build callback URL with plan_id so the callback handler knows which plan to enroll
    callback_url = url_for("callback", plan_id=plan_id, _external=True)

    url = f"{BASE_URL}/payments/initialize/"
    payload = {
        "amount": amount,
        "email": email,
        "callback_url": callback_url,
    }

    try:
        resp = requests.post(url, json=payload, headers=HEADERS)
    except requests.RequestException as exc:
        error_msg = f"Payment initialization failed: {exc}"
        print(f"[BursaPay] ERROR: {error_msg}")
        return render_template_string(
            _INDEX_HTML,
            error=error_msg,
            starter_plan_id=STARTER_PLAN_ID,
            pro_plan_id=PRO_PLAN_ID,
        ), 502

    if not resp.ok:
        print(
            f"[BursaPay] ERROR: Initialization non-2xx "
            f"(HTTP {resp.status_code}): {resp.text}"
        )
        error_msg = f"Payment initialization failed (HTTP {resp.status_code})."
        return render_template_string(
            _INDEX_HTML,
            error=error_msg,
            starter_plan_id=STARTER_PLAN_ID,
            pro_plan_id=PRO_PLAN_ID,
        ), 502

    data = resp.json()
    payment_data = data.get("data", data)
    authorization_url = payment_data.get("authorization_url")

    if not authorization_url:
        return render_template_string(
            _INDEX_HTML,
            error=f"No authorization_url returned. API response: {data}",
            starter_plan_id=STARTER_PLAN_ID,
            pro_plan_id=PRO_PLAN_ID,
        ), 502

    print(
        f"[BursaPay] Payment initialized: ref={payment_data.get('reference')} | "
        f"plan={plan_name} (id={plan_id}) | Redirecting to payment page"
    )

    return redirect(authorization_url)


@app.route("/callback", methods=["GET"])
def callback():
    reference = request.args.get("reference", "").strip()
    plan_id = request.args.get("plan_id", "").strip()

    if not reference:
        return render_template_string(
            _ERROR_HTML,
            error="No reference provided in the callback URL.",
        ), 400

    # Verify the payment via raw HTTP
    url = f"{BASE_URL}/payments/verify/"
    payload = {"reference": reference}

    try:
        resp = requests.post(url, json=payload, headers=HEADERS)
    except requests.RequestException as exc:
        return render_template_string(
            _ERROR_HTML,
            error=f"Payment verification failed: {exc}",
        ), 502

    if not resp.ok:
        print(
            f"[BursaPay] ERROR: Verification non-2xx "
            f"(HTTP {resp.status_code}): {resp.text}"
        )
        return render_template_string(
            _ERROR_HTML,
            error=f"Payment verification failed (HTTP {resp.status_code}).",
        ), 502

    data = resp.json()
    result = data.get("data", data)

    payment_status = result.get("status", "unknown")
    # authorization_code is a top-level field in the verify response (not nested)
    authorization_code = result.get("authorization_code")
    customer = result.get("customer", {}) or {}
    customer_reference = customer.get("reference")

    print(
        f"[BursaPay] Payment verified: ref={reference} | "
        f"status={payment_status} | customer={customer_reference}"
    )

    # Enroll in subscription only if payment succeeded and we have all required data
    subscription_status = None
    subscription_id = None
    next_charge_at = None
    enroll_error = None

    if payment_status == "success" and plan_id and authorization_code and customer_reference:
        enroll_url = f"{BASE_URL}/subscriptions/"
        enroll_payload = {
            "customer_reference": customer_reference,
            "plan_id": int(plan_id),
            "authorization_code": authorization_code,
        }
        try:
            enroll_resp = requests.post(enroll_url, json=enroll_payload, headers=HEADERS)
        except requests.RequestException as exc:
            enroll_error = f"Enrollment request failed: {exc}"
            print(f"[BursaPay] WARNING: {enroll_error}")
            enroll_resp = None

        if enroll_resp is not None:
            if not enroll_resp.ok:
                enroll_error = (
                    f"Subscription enrollment failed "
                    f"(HTTP {enroll_resp.status_code}): {enroll_resp.text}"
                )
                print(f"[BursaPay] WARNING: {enroll_error}")
            else:
                sub_data = enroll_resp.json()
                sub = sub_data.get("data", sub_data)
                subscription_status = sub.get("status")
                subscription_id = sub.get("id")
                next_charge_at = sub.get("next_charge_at")
                print(
                    f"[BursaPay] Subscription enrolled: id={subscription_id} | "
                    f"plan_id={plan_id} | customer={customer_reference} | "
                    f"status={subscription_status}"
                )

    elif payment_status == "success" and not plan_id:
        enroll_error = (
            "Payment succeeded but no plan_id was provided — "
            "subscription enrollment skipped."
        )
    elif payment_status == "success" and not authorization_code:
        enroll_error = (
            "Payment succeeded but no authorization_code returned — "
            "subscription enrollment skipped."
        )

    return render_template_string(
        _CALLBACK_HTML,
        payment_status=payment_status,
        reference=result.get("reference", reference),
        subscription_status=subscription_status,
        subscription_id=subscription_id,
        next_charge_at=next_charge_at,
        error=enroll_error,
    )


@app.route("/webhooks/bursapay/", methods=["POST"])
def webhook():
    payload = request.get_data()  # raw bytes — required for signature verification
    signature = request.headers.get("X-BursaPay-Signature", "")

    if not _verify_webhook_signature(payload, signature, SECRET_KEY):
        print("[BursaPay] Webhook rejected: invalid signature")
        return ("Invalid signature", 401)

    try:
        event = json.loads(payload)
    except (ValueError, TypeError):
        print("[BursaPay] Webhook rejected: could not parse JSON body")
        return ("Bad request", 400)

    event_name = event.get("event", "unknown")
    data = event.get("data", {}) or {}
    subscription_id = data.get("id") or data.get("subscription_id")
    timestamp = datetime.utcnow().isoformat() + "Z"

    print(
        f"[BursaPay] Webhook received: event={event_name} | "
        f"subscription_id={subscription_id} | timestamp={timestamp}"
    )

    if event_name == "subscription.charged":
        amount = data.get("amount")
        print(
            f"[BursaPay] subscription.charged: "
            f"subscription_id={subscription_id}, amount={amount}"
        )

    elif event_name == "subscription.charge_failed":
        reason = data.get("failure_reason") or data.get("reason")
        print(
            f"[BursaPay] subscription.charge_failed: "
            f"subscription_id={subscription_id}, reason={reason}"
        )

    elif event_name == "subscription.cancelled":
        cancelled_at = data.get("cancelled_at") or data.get("updated_at")
        print(
            f"[BursaPay] subscription.cancelled: "
            f"subscription_id={subscription_id}, cancelled_at={cancelled_at}"
        )

    return ("", 200)


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
