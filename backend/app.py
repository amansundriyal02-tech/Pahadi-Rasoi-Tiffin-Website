import hmac
import hashlib
import os
import json
import time
import base64
import re
from decimal import Decimal
from flask import Flask, jsonify, request
from flask_cors import CORS
import razorpay
from supabase import create_client
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 * 1024
# Permit the GitHub Pages origin and the production custom domain.
# Extra origins can be supplied as a comma-separated FRONTEND_ORIGINS value.
_default_origins = {
    "https://amansundriyal02-tech.github.io",
    "https://pahadirasoi.co.in",
    "https://www.pahadirasoi.co.in",
    "capacitor://localhost",
    "http://localhost",
}
_configured_origins = os.environ.get("FRONTEND_ORIGINS", "").strip()
if _configured_origins:
    _default_origins.update(x.strip() for x in _configured_origins.split(",") if x.strip())
_legacy_origin = os.environ.get("FRONTEND_ORIGIN", "").strip()
if _legacy_origin:
    _default_origins.add(_legacy_origin)
CORS(app, resources={r"/api/*": {"origins": sorted(_default_origins)}})

KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "").strip()
KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "").strip()
WEBHOOK_SECRET = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "").strip()
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
OWNER_EMAIL = os.environ.get("OWNER_EMAIL", "").strip().lower()
OWNER_PASSWORD = os.environ.get("OWNER_PASSWORD", "")
OWNER_SESSION_SECRET = os.environ.get("OWNER_SESSION_SECRET", "")
CUSTOMER_SESSION_SECRET = os.environ.get("CUSTOMER_SESSION_SECRET", "").strip()
VAPID_PUBLIC_KEY = os.environ.get("VAPID_PUBLIC_KEY", "").strip()
VAPID_PRIVATE_KEY = os.environ.get("VAPID_PRIVATE_KEY", "").strip()
VAPID_SUBJECT = os.environ.get("VAPID_SUBJECT", "mailto:admin@pahadirasoi.in").strip()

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

def _b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")

def _owner_token_valid(token):
    if not OWNER_SESSION_SECRET or not token or "." not in token:
        return False
    try:
        payload_part, signature = token.rsplit(".", 1)
        expected = hmac.new(OWNER_SESSION_SECRET.encode("utf-8"), payload_part.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(_b64url(expected), signature):
            return False
        payload = json.loads(base64.urlsafe_b64decode(payload_part + "=" * (-len(payload_part) % 4)))
        return payload.get("sub") == OWNER_EMAIL and int(payload.get("exp", 0)) > int(time.time())
    except (ValueError, TypeError, json.JSONDecodeError):
        return False

def owner_required():
    header = request.headers.get("Authorization", "")
    token = header[7:].strip() if header.startswith("Bearer ") else ""
    return _owner_token_valid(token)

@app.post("/api/owner/login")
def owner_login():
    if not (OWNER_EMAIL and OWNER_PASSWORD and OWNER_SESSION_SECRET):
        return jsonify({"error": "Owner login is not configured yet. Set OWNER_EMAIL, OWNER_PASSWORD and OWNER_SESSION_SECRET in Render."}), 503
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    if not (hmac.compare_digest(email, OWNER_EMAIL) and hmac.compare_digest(password, OWNER_PASSWORD)):
        return jsonify({"error": "Email or password is incorrect."}), 401
    payload = _b64url(json.dumps({"sub": OWNER_EMAIL, "exp": int(time.time()) + 8 * 60 * 60}, separators=(",", ":")).encode("utf-8"))
    signature = _b64url(hmac.new(OWNER_SESSION_SECRET.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).digest())
    return jsonify({"token": payload + "." + signature, "expires_in": 28800})

@app.get("/api/owner/session")
def owner_session():
    if not owner_required():
        return jsonify({"authenticated": False}), 401
    return jsonify({"authenticated": True, "owner": OWNER_EMAIL})



def _normalize_customer_phone(value):
    phone = re.sub(r"[\s()+-]", "", str(value or ""))
    if phone.startswith("91") and len(phone) == 12:
        phone = phone[2:]
    return phone if re.fullmatch(r"[6-9][0-9]{9}", phone) else ""

def _customer_token(customer_id, phone):
    if not CUSTOMER_SESSION_SECRET:
        raise RuntimeError("Customer authentication is not configured.")
    payload = _b64url(json.dumps({
        "sub": str(customer_id), "phone": phone,
        "exp": int(time.time()) + 7 * 24 * 60 * 60
    }, separators=(",", ":")).encode("utf-8"))
    signature = _b64url(hmac.new(CUSTOMER_SESSION_SECRET.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).digest())
    return payload + "." + signature

def _customer_from_request():
    header = request.headers.get("Authorization", "")
    token = header[7:].strip() if header.startswith("Bearer ") else ""
    if not CUSTOMER_SESSION_SECRET or not token or "." not in token:
        return None
    try:
        payload_part, signature = token.rsplit(".", 1)
        expected = hmac.new(CUSTOMER_SESSION_SECRET.encode("utf-8"), payload_part.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(_b64url(expected), signature):
            return None
        payload = json.loads(base64.urlsafe_b64decode(payload_part + "=" * (-len(payload_part) % 4)))
        if int(payload.get("exp", 0)) <= int(time.time()):
            return None
        return {"id": str(payload.get("sub", "")), "phone": str(payload.get("phone", ""))}
    except (ValueError, TypeError, json.JSONDecodeError):
        return None

@app.post("/api/customer/register")
def customer_register():
    if not CUSTOMER_SESSION_SECRET:
        return jsonify({"error": "Customer login is not configured on the server."}), 503
    data = request.get_json(silent=True) or {}
    phone = _normalize_customer_phone(data.get("phone"))
    name = str(data.get("name", "")).strip()[:120]
    password = str(data.get("password", ""))
    if not phone or not name or len(password) < 10 or len(password) > 128:
        return jsonify({"error": "Enter a valid 10-digit Indian mobile number, name, and password of 10–128 characters."}), 400
    try:
        db = supabase_client()
        existing = db.table("customer_accounts").select("id").eq("phone", phone).limit(1).execute()
        if existing.data:
            return jsonify({"error": "An account already exists for this mobile number. Please log in."}), 409
        saved = db.table("customer_accounts").insert({
            "phone": phone, "name": name,
            "password_hash": generate_password_hash(password, method="scrypt")
        }).execute()
        if not saved.data:
            return jsonify({"error": "Account could not be created. Please try again."}), 503
        row = saved.data[0]
        return jsonify({"created": True, "token": _customer_token(row["id"], phone),
                        "customer": {"id": row["id"], "name": row["name"], "phone": phone}}), 201
    except Exception:
        app.logger.exception("Customer registration failed")
        return jsonify({"error": "Unable to create account right now. Please try again."}), 503

@app.post("/api/customer/login")
def customer_login():
    if not CUSTOMER_SESSION_SECRET:
        return jsonify({"error": "Customer login is not configured on the server."}), 503
    data = request.get_json(silent=True) or {}
    phone = _normalize_customer_phone(data.get("phone"))
    password = str(data.get("password", ""))
    if not phone or not password or len(password) > 128:
        return jsonify({"error": "Enter your registered mobile number and password."}), 400
    try:
        db = supabase_client()
        ip_hash = hmac.new(CUSTOMER_SESSION_SECRET.encode("utf-8"),
                           request.remote_addr.encode("utf-8"), hashlib.sha256).hexdigest()
        cutoff = __import__("datetime").datetime.now(__import__("datetime").timezone.utc) - __import__("datetime").timedelta(minutes=15)
        recent = db.table("customer_login_attempts").select("id").eq("ip_hash", ip_hash).gte("created_at", cutoff.isoformat()).execute()
        if len(recent.data or []) >= 10:
            return jsonify({"error": "Too many login attempts. Please wait 15 minutes and try again."}), 429
        db.table("customer_login_attempts").insert({"ip_hash": ip_hash}).execute()
        result = db.table("customer_accounts").select("id,name,phone,password_hash").eq("phone", phone).limit(1).execute()
        row = result.data[0] if result.data else None
        if not row or not check_password_hash(row["password_hash"], password):
            return jsonify({"error": "Mobile number or password is incorrect."}), 401
        return jsonify({"token": _customer_token(row["id"], phone),
                        "customer": {"id": row["id"], "name": row["name"], "phone": phone},
                        "expires_in": 604800})
    except Exception:
        app.logger.exception("Customer login failed")
        return jsonify({"error": "Unable to log in right now. Please try again."}), 503

@app.get("/api/customer/session")
def customer_session():
    customer = _customer_from_request()
    if not customer:
        return jsonify({"authenticated": False}), 401
    try:
        result = supabase_client().table("customer_accounts").select("id,name,phone").eq("id", customer["id"]).limit(1).execute()
        if not result.data:
            return jsonify({"authenticated": False}), 401
        row = result.data[0]
        return jsonify({"authenticated": True, "customer": row})
    except Exception:
        app.logger.exception("Customer session lookup failed")
        return jsonify({"error": "Unable to check session."}), 503

@app.get("/api/customer/orders")
def customer_orders():
    customer = _customer_from_request()
    if not customer:
        return jsonify({"error": "Please log in to view your orders."}), 401
    try:
        result = supabase_client().table("orders").select(
            "id,display_order_id,customer_name,items,total_inr,order_status,payment_status,created_at"
        ).eq("customer_id", customer["id"]).order("created_at", desc=True).limit(100).execute()
        return jsonify({"orders": result.data or []})
    except Exception:
        app.logger.exception("Could not load customer order history")
        return jsonify({"error": "Unable to load your orders right now."}), 503

def send_owner_push(payload):
    """Send best-effort Web Push notifications; never block successful payment confirmation."""
    if not (VAPID_PUBLIC_KEY and VAPID_PRIVATE_KEY):
        app.logger.warning("Web Push is not configured; owner notification skipped.")
        return
    try:
        from pywebpush import webpush, WebPushException
        db = supabase_client()
        rows = db.table("push_subscriptions").select("endpoint,subscription").execute().data or []
        for row in rows:
            subscription = row.get("subscription") or {}
            try:
                webpush(
                    subscription_info=subscription,
                    data=json.dumps(payload),
                    vapid_private_key=VAPID_PRIVATE_KEY,
                    vapid_claims={"sub": VAPID_SUBJECT}
                )
            except WebPushException as exc:
                status = getattr(getattr(exc, "response", None), "status_code", None)
                app.logger.warning("Web Push delivery failed (HTTP %s).", status)
                if status in (404, 410):
                    db.table("push_subscriptions").delete().eq("endpoint", row.get("endpoint")).execute()
            except Exception:
                app.logger.exception("Could not send owner push notification.")
    except Exception:
        app.logger.exception("Owner push notification service failed.")

@app.get("/api/push/public-key")
def push_public_key():
    if not VAPID_PUBLIC_KEY:
        return jsonify({"error": "Push notifications are not configured on the server."}), 503
    return jsonify({"publicKey": VAPID_PUBLIC_KEY})

@app.post("/api/owner/push-subscription")
def owner_save_push_subscription():
    if not owner_required():
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json(silent=True) or {}
    subscription = data.get("subscription")
    if not isinstance(subscription, dict) or not str(subscription.get("endpoint", "")).startswith("https://"):
        return jsonify({"error": "Invalid browser push subscription."}), 400
    keys = subscription.get("keys")
    if not isinstance(keys, dict) or not keys.get("p256dh") or not keys.get("auth"):
        return jsonify({"error": "Push subscription keys are missing."}), 400
    try:
        supabase_client().table("push_subscriptions").upsert({
            "endpoint": subscription["endpoint"],
            "subscription": subscription
        }, on_conflict="endpoint").execute()
        return jsonify({"saved": True})
    except Exception:
        app.logger.exception("Could not save owner push subscription")
        return jsonify({"error": "Could not save notification settings. Please try again."}), 503

@app.get("/api/owner/orders")
def owner_orders():
    if not owner_required():
        return jsonify({"error": "Unauthorized"}), 401
    try:
        result = supabase_client().table("orders").select("*").order("created_at", desc=True).limit(500).execute()
        return jsonify({"orders": result.data or []})
    except Exception:
        app.logger.exception("Could not load owner orders")
        return jsonify({"error": "Unable to load orders from the database."}), 503

@app.get("/api/owner/subscriptions")
def owner_subscriptions():
    if not owner_required():
        return jsonify({"error": "Unauthorized"}), 401
    try:
        result = supabase_client().table("subscriptions").select("*").order("created_at", desc=True).limit(500).execute()
        return jsonify({"subscriptions": result.data or []})
    except Exception:
        app.logger.exception("Could not load owner subscriptions")
        return jsonify({"error": "Unable to load subscriptions from the database."}), 503

@app.patch("/api/owner/orders/<int:order_id>")
def owner_update_order(order_id):
    if not owner_required():
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json(silent=True) or {}
    status = str(data.get("status", "")).strip()
    allowed = {"Confirmed", "Preparing", "Ready", "Out for Delivery", "Delivered", "Cancelled"}
    if status not in allowed:
        return jsonify({"error": "Invalid order status."}), 400
    try:
        result = supabase_client().table("orders").update({
            "order_status": status,
            "updated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()
        }).eq("id", order_id).execute()
        if not result.data:
            return jsonify({"error": "Order not found."}), 404
        return jsonify({"updated": True, "order": result.data[0]})
    except Exception:
        app.logger.exception("Could not update order status")
        return jsonify({"error": "Unable to update order status."}), 503


def default_catalog():
    return {
        "foods": [
            {"id": 1, "name": "Pahadi Veg Thali", "category": "Thali", "price": 120, "emoji": "🍛", "desc": "Roti, seasonal sabzi, dal, rice, salad and pickle."},
            {"id": 2, "name": "Rajma Chawal", "category": "Pahadi", "price": 90, "emoji": "🍲", "desc": "Comforting slow-cooked rajma served with steamed rice."},
            {"id": 3, "name": "Aloo Ke Gutke", "category": "Pahadi", "price": 70, "emoji": "🥔", "desc": "A classic pahadi-style potato preparation with spices."},
            {"id": 4, "name": "Aloo Paratha", "category": "Breakfast", "price": 60, "emoji": "🫓", "desc": "Stuffed paratha served with curd and pickle."},
            {"id": 5, "name": "Kadhi Chawal", "category": "Thali", "price": 85, "emoji": "🥣", "desc": "Homestyle kadhi with rice and a seasonal side."},
            {"id": 6, "name": "Fresh Salad & Raita", "category": "Sides", "price": 35, "emoji": "🥗", "desc": "A refreshing side made fresh for your meal."},
            {"id": 7, "name": "Instant Maggi", "category": "Snacks", "price": 40, "emoji": "🍜", "desc": "Hot instant Maggi noodles."},
            {"id": 8, "name": "Veg Sandwich", "category": "Snacks", "price": 50, "emoji": "🥪", "desc": "Fresh vegetable sandwich."},
            {"id": 9, "name": "Soup", "category": "Snacks", "price": 40, "emoji": "🍲", "desc": "Warm soup of the day."},
            {"id": 10, "name": "Onion Pakode", "category": "Snacks", "price": 50, "emoji": "🧅", "desc": "Crispy onion pakode."},
            {"id": 11, "name": "Aloo Pakode", "category": "Snacks", "price": 50, "emoji": "🥔", "desc": "Crispy aloo pakode."},
            {"id": 12, "name": "Pahadi Special Thali", "category": "Thali", "price": 300, "emoji": "🍱", "desc": "A special pahadi meal."},
            {"id": 13, "name": "Extra Desi Cow Ghee", "category": "Thali Add-ons", "price": 10, "emoji": "🧈", "desc": "Extra serving of Desi Cow Ghee."},
            {"id": 14, "name": "Sprout", "category": "Thali Add-ons", "price": 50, "emoji": "🥗", "desc": "Fresh sprout bowl."},
            {"id": 15, "name": "Fruit Chaat", "category": "Thali Add-ons", "price": 50, "emoji": "🍎", "desc": "Fresh seasonal fruit chaat."}
        ],
        "plans": [
            {"id":"breakfast1","name":"Breakfast Tiffin – 1 Day","price":60,"duration":"1 day","desc":"Try one fresh breakfast for ₹60.","items":["Breakfast for 1 day","₹60 total","Advance payment"]},
            {"id":"breakfast7","name":"Breakfast Tiffin – 7 Days","price":350,"duration":"7 days","desc":"₹50 per breakfast for a 7-day subscription.","items":["Breakfast daily for 7 days","₹50 per day","Advance payment"]},
            {"id":"breakfast15","name":"Breakfast Tiffin – 15 Days","price":600,"duration":"15 days","desc":"₹40 per breakfast for 15 days or longer.","items":["Breakfast daily for 15 days","₹40 per day","Advance payment"]},
            {"id":"breakfast30","name":"Breakfast Tiffin – 1 Month","price":1100,"duration":"30 days","desc":"Best value: approximately ₹36.67 per breakfast.","items":["Breakfast daily for 30 days","₹1,100 total","Advance payment"],"featured":True},
            {"id":"lunch7","name":"Lunch Tiffin – 7 Days","price":490,"duration":"7 days","desc":"₹70 per lunch for a 7-day subscription.","items":["Lunch daily for 7 days","₹70 per day","Advance payment"]},
            {"id":"lunch15","name":"Lunch Tiffin – 15 Days","price":900,"duration":"15 days","desc":"₹60 per lunch for 15 days or longer.","items":["Lunch daily for 15 days","₹60 per day","Advance payment"]},
            {"id":"lunch30","name":"Lunch Tiffin – 1 Month","price":1800,"duration":"30 days","desc":"₹60 per lunch, based on 30 days.","items":["Lunch daily for 30 days","₹1,800 total","Advance payment"]},
            {"id":"dinner7","name":"Dinner Tiffin – 7 Days","price":490,"duration":"7 days","desc":"Same rates as lunch: ₹70 per dinner.","items":["Dinner daily for 7 days","₹70 per day","Advance payment"]},
            {"id":"dinner15","name":"Dinner Tiffin – 15 Days","price":900,"duration":"15 days","desc":"Same rates as lunch: ₹60 per dinner.","items":["Dinner daily for 15 days","₹60 per day","Advance payment"]},
            {"id":"dinner30","name":"Dinner Tiffin – 1 Month","price":1800,"duration":"30 days","desc":"Same rates as lunch: ₹60 per dinner.","items":["Dinner daily for 30 days","₹1,800 total","Advance payment"]}
        ]
    }

def get_catalog():
    try:
        result = supabase_client().table("app_settings").select("value").eq("key", "menu_catalog").limit(1).execute()
        if result.data and isinstance(result.data[0].get("value"), dict):
            saved = result.data[0]["value"]
            if isinstance(saved.get("foods"), list) and isinstance(saved.get("plans"), list):
                return saved
    except Exception:
        app.logger.exception("Could not read shared menu catalogue")
    return default_catalog()

@app.get("/api/catalog")
def public_catalog():
    try:
        return jsonify(get_catalog())
    except Exception:
        app.logger.exception("Could not load public catalogue")
        return jsonify({"error": "Menu is temporarily unavailable."}), 503

@app.put("/api/owner/catalog")
def owner_save_catalog():
    if not owner_required():
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json(silent=True) or {}
    foods, plans = data.get("foods"), data.get("plans")
    if not isinstance(foods, list) or not isinstance(plans, list) or len(foods) > 200 or len(plans) > 100:
        return jsonify({"error": "Invalid menu or tiffin plan data."}), 400
    try:
        clean_foods = []
        seen = set()
        for item in foods:
            if not isinstance(item, dict):
                return jsonify({"error": "Invalid food item."}), 400
            item_id = str(item.get("id", "")).strip()
            name = str(item.get("name", "")).strip()[:120]
            price = int(item.get("price", -1))
            if not item_id or item_id in seen or not name or price < 0 or price > 100000:
                return jsonify({"error": "Each food needs a unique ID, name and valid rate."}), 400
            seen.add(item_id)
            photo = str(item.get("photo", ""))[:2_000_000]
            clean_foods.append({
                "id": int(item_id) if item_id.isdigit() else item_id,
                "name": name, "category": str(item.get("category", "Other"))[:60],
                "price": price, "emoji": str(item.get("emoji", "🍲"))[:12],
                "desc": str(item.get("desc", ""))[:500], "photo": photo
            })
        clean_plans = []
        seen = set()
        for plan in plans:
            if not isinstance(plan, dict):
                return jsonify({"error": "Invalid tiffin plan."}), 400
            plan_id = str(plan.get("id", "")).strip()
            name = str(plan.get("name", "")).strip()[:120]
            price = int(plan.get("price", -1))
            if not plan_id or plan_id in seen or not name or price < 0 or price > 100000:
                return jsonify({"error": "Each plan needs a unique ID, name and valid rate."}), 400
            seen.add(plan_id)
            clean_plans.append({
                "id": plan_id, "name": name, "price": price,
                "duration": str(plan.get("duration", ""))[:50],
                "desc": str(plan.get("desc", ""))[:500],
                "items": [str(x)[:120] for x in plan.get("items", [])[:20]],
                "featured": bool(plan.get("featured", False))
            })
        payload = {"foods": clean_foods, "plans": clean_plans}
        supabase_client().table("app_settings").upsert({"key": "menu_catalog", "value": payload}, on_conflict="key").execute()
        return jsonify({"saved": True, "catalog": payload})
    except Exception:
        app.logger.exception("Could not save shared menu catalogue")
        return jsonify({"error": "Unable to save menu to the database. Please try again."}), 503

@app.get("/api/health")
def health():
    configured = bool(KEY_ID and KEY_SECRET)
    database_configured = bool(SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY)
    database_connected = False
    if database_configured:
        try:
            supabase_client().table("app_settings").select("key").limit(1).execute()
            supabase_client().table("orders").select("id").limit(1).execute()
            supabase_client().table("subscriptions").select("id").limit(1).execute()
            database_connected = True
        except Exception:
            app.logger.exception("Supabase connection health check failed")
    return jsonify({
        "status": "ok",
        "razorpay_configured": configured,
        "supabase_configured": database_configured,
        "supabase_connected": database_connected,
        "owner_login_configured": bool(OWNER_EMAIL and OWNER_PASSWORD and OWNER_SESSION_SECRET),
        "customer_login_configured": bool(CUSTOMER_SESSION_SECRET),
        "mode": "live" if KEY_ID.startswith("rzp_live_") else "test"
    })

@app.post("/api/create-order")
def create_order():
    data = request.get_json(silent=True) or {}
    items = data.get("items")
    customer = data.get("customer") or {}
    if not isinstance(items, list) or not items or len(items) > 30:
        return jsonify({"error": "Your cart is empty or contains too many different items."}), 400
    account = _customer_from_request()
    name = str(customer.get("name", "")).strip()[:120]
    phone = str(customer.get("phone", "")).strip()[:20]
    address = str(customer.get("address", "")).strip()[:500]
    if not name or not phone or not address:
        return jsonify({"error": "Please provide your name, phone number and delivery address."}), 400
    verified_items = []
    amount_rupees = Decimal("0")
    try:
        catalog = get_catalog()
        live_catalog = {}
        for f in catalog.get("foods", []):
            live_catalog[str(f.get("id"))] = (str(f.get("name", "")), int(f.get("price", 0)))
        for p in catalog.get("plans", []):
            live_catalog["plan-" + str(p.get("id", ""))] = (str(p.get("name", "")), int(p.get("price", 0)))
    except Exception:
        app.logger.exception("Could not load catalogue for checkout")
        return jsonify({"error": "Menu is temporarily unavailable. Please try again."}), 503
    for item in items:
        if not isinstance(item, dict):
            return jsonify({"error": "Invalid cart item."}), 400
        item_id = str(item.get("id", "")).strip()
        try:
            qty = int(item.get("qty", 0))
        except (TypeError, ValueError):
            qty = 0
        if item_id not in live_catalog or qty < 1 or qty > 50:
            return jsonify({"error": "A cart item is unavailable or has an invalid quantity. Please refresh your menu."}), 400
        item_name, price = live_catalog[item_id]
        amount_rupees += Decimal(price) * qty
        verified_items.append({"id": item_id, "name": item_name, "price": price, "qty": qty})
    if amount_rupees <= 0 or amount_rupees > Decimal("100000"):
        return jsonify({"error": "The cart total is outside the permitted payment range."}), 400
    amount_paise = int(amount_rupees * 100)
    try:
        order = razorpay_client().order.create({
            "amount": amount_paise, "currency": "INR",
            "receipt": "pahadi-" + str(os.urandom(5).hex()),
            "notes": {"project": "Pahadi Rasoi"}
        })
        try:
            supabase_client().table("orders").insert({
                "razorpay_order_id": order["id"],
                **({"customer_id": account["id"]} if account else {}),
                "customer_name": name, "phone": phone, "address": address,
                "duration_unit": str(customer.get("durationUnit", ""))[:30] or None,
                "duration_count": int(customer.get("durationCount") or 0) or None,
                "meals": customer.get("meals") if isinstance(customer.get("meals"), list) else [],
                "service_days": customer.get("serviceDays") if isinstance(customer.get("serviceDays"), list) else [],
                "start_date": customer.get("startDate") or None,
                "notes": str(customer.get("notes", ""))[:1000],
                "items": verified_items, "total_inr": int(amount_rupees), "total_paise": amount_paise,
                "payment_status": "Pending", "order_status": "Awaiting Payment"
            }).execute()
        except Exception:
            app.logger.exception("Could not save pending order to Supabase")
            return jsonify({"error": "We could not save your order securely. Please try again; you have not been charged."}), 503
        return jsonify({"order_id": order["id"], "amount": order["amount"],
                        "currency": order["currency"], "key_id": KEY_ID,
                        "items": verified_items})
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
        db = supabase_client()
        saved = db.table("orders").select("*").eq("razorpay_order_id", order_id).limit(1).execute()
        if not saved.data:
            app.logger.error("Verified Razorpay order has no matching Supabase order: %s", order_id)
            return jsonify({"verified": False, "error": "Payment is verified but the order record needs manual review. Please contact the kitchen with your payment ID."}), 503
        row = saved.data[0]
        updated = db.table("orders").update({
            "razorpay_payment_id": payment_id, "payment_status": "Paid",
            "order_status": "Confirmed",
            "updated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()
        }).eq("razorpay_order_id", order_id).execute()
        if not updated.data:
            return jsonify({"verified": False, "error": "Payment is verified but order confirmation could not be saved. Please contact the kitchen with your payment ID."}), 503
        if any(str(item.get("id", "")).startswith("plan-") for item in (row.get("items") or [])):
            db.table("subscriptions").upsert({
                "order_id": row["id"], "customer_name": row["customer_name"],
                "phone": row["phone"], "address": row["address"],
                "duration_unit": row.get("duration_unit"), "duration_count": row.get("duration_count"),
                "meals": row.get("meals") or [], "service_days": row.get("service_days") or [],
                "start_date": row.get("start_date"), "amount_paise": row["total_paise"],
                "status": "Active"
            }, on_conflict="order_id").execute()

        is_subscription = any(str(item.get("id", "")).startswith("plan-") for item in (row.get("items") or []))
        send_owner_push({
            "title": "Pahadi Rasoi: " + ("Subscription received" if is_subscription else "New paid order"),
            "body": f"{row.get('customer_name', 'Customer')} paid ₹{int(row.get('total_inr') or 0)}. " + ("New subscription is active." if is_subscription else "Order is confirmed."),
            "url": "https://amansundriyal02-tech.github.io/Pahadi-Rasoi-Tiffin-Website/"
        })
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
