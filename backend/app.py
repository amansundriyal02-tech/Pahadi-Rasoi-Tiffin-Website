import hmac
import hashlib
import os
from decimal import Decimal
from flask import Flask, jsonify, request
from flask_cors import CORS
import razorpay

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

# Restrict browser requests to the deployed storefront. Set this in Render.
allowed_origin = os.environ.get("FRONTEND_ORIGIN", "https://amansundriyal02-tech.github.io")
CORS(app, resources={r"/api/*": {"origins": [allowed_origin]}})

KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "").strip()
KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "").strip()
WEBHOOK_SECRET = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "").strip()

# Prices are intentionally server-controlled. Update these values only after
# the kitchen confirms its menu/subscription rates.
PLAN_PRICES_INR = {
    "breakfast1": 60,
    "breakfast7": 350,
    "breakfast15": 600,
    "breakfast30": 1100,
    "lunch7": 490,
    "lunch15": 900,
    "lunch30": 1800,
    "dinner7": 490,
    "dinner15": 900,
    "dinner30": 1800,
}

def razorpay_client():
    if not KEY_ID or not KEY_SECRET:
        raise RuntimeError("Razorpay credentials are not configured on the server.")
    return razorpay.Client(auth=(KEY_ID, KEY_SECRET))

@app.get("/")
def home():
    return jsonify({"service": "Pahadi Rasoi payment API", "status": "running"})

@app.get("/api/health")
def health():
    configured = bool(KEY_ID and KEY_SECRET)
    return jsonify({
        "status": "ok",
        "razorpay_configured": configured,
        "mode": "live" if KEY_ID.startswith("rzp_live_") else "test"
    })

@app.post("/api/create-order")
def create_order():
    data = request.get_json(silent=True) or {}
    plan_id = str(data.get("plan_id", "")).strip()
    if plan_id not in PLAN_PRICES_INR:
        return jsonify({"error": "Unknown subscription plan. Please refresh and try again."}), 400

    amount_paise = int(Decimal(str(PLAN_PRICES_INR[plan_id])) * 100)
    try:
        client = razorpay_client()
        order = client.order.create({
            "amount": amount_paise,
            "currency": "INR",
            "receipt": "pr-" + plan_id,
            "notes": {"project": "Pahadi Rasoi", "plan_id": plan_id}
        })
        return jsonify({
            "order_id": order["id"],
            "amount": order["amount"],
            "currency": order["currency"],
            "key_id": KEY_ID
        })
    except Exception:
        app.logger.exception("Razorpay order creation failed")
        return jsonify({"error": "Unable to start payment right now. Please try again."}), 502

@app.post("/api/verify-payment")
def verify_payment():
    data = request.get_json(silent=True) or {}
    order_id = str(data.get("razorpay_order_id", "")).strip()
    payment_id = str(data.get("razorpay_payment_id", "")).strip()
    signature = str(data.get("razorpay_signature", "")).strip()
    if not all((order_id, payment_id, signature)):
        return jsonify({"verified": False, "error": "Missing payment verification fields."}), 400
    try:
        razorpay_client().utility.verify_payment_signature({
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": signature
        })
        return jsonify({"verified": True, "order_id": order_id, "payment_id": payment_id})
    except Exception:
        return jsonify({"verified": False, "error": "Payment signature verification failed."}), 400

@app.post("/api/webhook")
def webhook():
    if not WEBHOOK_SECRET:
        return jsonify({"error": "Webhook secret is not configured."}), 503
    body = request.get_data()
    supplied = request.headers.get("X-Razorpay-Signature", "")
    expected = hmac.new(WEBHOOK_SECRET.encode("utf-8"), body, hashlib.sha256).hexdigest()
    if not supplied or not hmac.compare_digest(expected, supplied):
        return jsonify({"error": "Invalid webhook signature."}), 400
    # A persistent order database and event de-duplication will be added
    # before treating webhook events as the source of order fulfilment.
    return jsonify({"received": True}), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "10000")))
