# SaaS Subscriptions (Python/Flask)

Flask application demonstrating subscription plan creation, customer enrollment via
`authorization_code`, and webhook handling for subscription lifecycle events. This demo covers
the full recurring billing workflow: creating plans, enrolling customers after their first payment,
and reacting to charge events via webhooks.

---

## Prerequisites

- Python 3.10+
- pip

---

## Setup

```bash
# 1. Copy environment variables
cp .env.example .env

# 2. Fill in your secret key
#    Open .env and set BURSAPAY_SECRET_KEY to your test key from the BursaPay dashboard

# 3. Install dependencies (SDK variant)
cd sdk
pip install -r requirements.txt

# — or — install dependencies (API variant)
cd api
pip install -r requirements.txt

# 4. Run the app
python app.py
```

---

## API Endpoints Exercised

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/v1/subscriptions/plans/` | Create subscription plans (Starter, Pro) on startup |
| `POST` | `/api/v1/payments/initialize/` | Initialize first payment to obtain `authorization_code` |
| `POST` | `/api/v1/subscriptions/` | Enroll customer in a plan using their `authorization_code` |
| `POST` | `/webhooks/bursapay/` | Receive `subscription.charged`, `subscription.charge_failed`, `subscription.cancelled` |

---

## Demo Routes

| Route | Description |
|-------|-------------|
| `GET /` | Plan selection page listing Starter and Pro plans |
| `POST /subscribe` | Initializes payment for plan enrollment |
| `GET /callback` | Captures `authorization_code` and creates the subscription |
| `POST /webhooks/bursapay/` | Webhook receiver for subscription lifecycle events |

---

## Language / Framework

`python` · `flask` · `subscriptions` · `webhooks`

---

## Testing Locally

Make sure the BursaPay Django dev server is running on port 8000 before starting the demo.

```bash
# Set environment variables
export BURSAPAY_BASE_URL=https://api.bursapay.com/api/v1
export BURSAPAY_SECRET_KEY=sk_test_your_key_here

# Run the app
python app.py
```

Then open **http://localhost:5000** in your browser.

1. Select a subscription plan and complete the initial payment.
2. After the callback, the demo enrolls the customer in the selected plan.
3. To test webhook delivery, send a test event to the webhook endpoint:

```bash
# Example: simulate a subscription.charged event using curl
curl -X POST http://localhost:5000/webhooks/bursapay/ \
  -H "Content-Type: application/json" \
  -H "X-BursaPay-Signature: t=<timestamp>,v1=<hmac>" \
  -d '{"event": "subscription.charged", "data": {"subscription_id": "SUB-xxx"}}'
```

Check stdout for logged webhook events (event name, subscription ID, timestamp).
