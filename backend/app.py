import hmac
import hashlib
import os
from decimal import Decimal
from flask import Flask, jsonify, request
from flask_cors import CORS
import razorpay
from supabase import create_client

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
allowed_origin = os.environ.get("FRONTEND_ORIGIN", "https://amansundriyal02-tech.github.io")
CORS(app, resources={r"/api/*": {"origins": [allowed_origin]}})

KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "").strip()
KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "").strip()
WEBHOOK_SECRET = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "").strip()
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()

def supabase_client():
    if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        raise RuntimeError("Supabase credentials are not configured.")
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)

# Server-side price catalogue. Client-supplied prices are never trusted.
ITEM_PRICES_INR = {
    "1": ("Pahadi Veg Thali", 120),
    "2": ("Rajma Chawal", 90),
    "3": ("Aloo Ke Gutke", 70),
    "4": ("Aloo Paratha", 60),
    "5": ("Kadhi Chawal", 85),
    "6": ("Fresh Salad & Raita", 35),
    "7": ("Instant Maggi", 40),
    "8": ("Veg Sandwich", 50),
    "9": ("Soup", 40),
    "10": ("Onion Pakode", 50),
    "11": ("Aloo Pakode", 50),
    "12": ("Pahadi Special Thali", 300),
    "13": ("Extra Desi Cow Ghee", 10),
    "14": ("Sprout", 50),
    "15": ("Fruit Chaat", 50),
}
PLAN_PRICES_INR = {
    "plan-breakfast1": ("Breakfast Tiffin – 1 Day", 60),
    "plan-breakfast7": ("Breakfast Tiffin – 7 Days", 350),
    "plan-breakfast15": ("Breakfast Tiffin – 15 Days", 600),
    "plan-breakfast30": ("Breakfast Tiffin – 1 Month", 1100),
    "plan-lunch7": ("Lunch Tiffin – 7 Days", 490),
    "plan-lunch15": ("Lunch Tiffin – 15 Days", 900),
    "plan-lunch30": ("Lunch Tiffin – 1 Month", 1800),
    "plan-dinner7": ("Dinner Tiffin – 7 Days", 490),
    "plan-dinner15": ("Dinner Tiffin – 15 Days", 900),
    "plan-dinner30": ("Dinner Tiffin – 1 Month", 1800),
}
CATALOG = {**ITEM_PRICES_INR, **PLAN_PRICES_INR}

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
    database_configured = bool(SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY)
    database_connected = False
    if database_configured:
        try:
            supabase_client().table("app_settings").select("key").limit(1).execute()
            database_connected = True
        except Exception:
            app.logger.exception("Supabase connection health check failed")
    return jsonify({
        "status": "ok",
        "razorpay_configured": configured,
        "supabase_configured": database_configured,
        "supabase_connected": database_connected,
        "mode": "live" if KEY_ID.startswith("rzp_live_") else "test"
    })

@app.post("/api/create-order")
def create_order():
    data = request.get_json(silent=True) or {}
    items = data.get("items")
    if not isinstance(items, list) or not items or len(items) > 30:
        return jsonify({"error": "Your cart is empty or contains too many different items."}), 400

    verified_items = []
    amount_rupees = Decimal("0")
    for item in items:
        if not isinstance(item, dict):
            return jsonify({"error": "Invalid cart item."}), 400
        item_id = str(item.get("id", "")).strip()
        try:
            qty = int(item.get("qty", 0))
        except (TypeError, ValueError):
            qty = 0
        if item_id not in CATALOG or qty < 1 or qty > 50:
            return jsonify({"error": "A cart item is unavailable or has an invalid quantity. Please refresh your menu."}), 400
        name, price = CATALOG[item_id]
        amount_rupees += Decimal(price) * qty
        verified_items.append({"id": item_id, "name": name, "price": price, "qty": qty})

    if amount_rupees <= 0 or amount_rupees > Decimal("100000"):
        return jsonify({"error": "The cart total is outside the permitted payment range."}), 400

    amount_paise = int(amount_rupees * 100)
    try:
        client = razorpay_client()
        order = client.order.create({
            "amount": amount_paise,
            "currency": "INR",
            "receipt": "pahadi-" + str(os.urandom(5).hex()),
            "notes": {
                "project": "Pahadi Rasoi",
                "items": ", ".join(f'{x["name"]} x{x["qty"]}' for x in verified_items)[:250]
            }
        })
        return jsonify({
            "order_id": order["id"],
            "amount": order["amount"],
            "currency": order["currency"],
            "key_id": KEY_ID,
            "items": verified_items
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
        client = razorpay_client()
        client.utility.verify_payment_signature({
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": signature
        })
        order = client.order.fetch(order_id)
        payment = client.payment.fetch(payment_id)
        if payment.get("order_id") != order_id or payment.get("amount") != order.get("amount"):
            return jsonify({"verified": False, "error": "Payment amount or order does not match."}), 400
        if payment.get("status") != "captured":
            return jsonify({"verified": False, "error": "Payment has not been captured yet. Please contact the kitchen if money was deducted."}), 409
        return jsonify({
            "verified": True,
            "order_id": order_id,
            "payment_id": payment_id,
            "amount": payment.get("amount"),
            "currency": payment.get("currency")
        })
    except Exception:
        app.logger.exception("Payment verification failed")
        return jsonify({"verified": False, "error": "Payment verification failed. Please contact the kitchen with your payment ID."}), 400

@app.post("/api/webhook")
def webhook():
    if not WEBHOOK_SECRET:
        return jsonify({"error": "Webhook secret is not configured."}), 503
    body = request.get_data()
    supplied = request.headers.get("X-Razorpay-Signature", "")
    expected = hmac.new(WEBHOOK_SECRET.encode("utf-8"), body, hashlib.sha256).hexdigest()
    if not supplied or not hmac.compare_digest(expected, supplied):
        return jsonify({"error": "Invalid webhook signature."}), 400
    return jsonify({"received": True}), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "10000")))
