import os, re, secrets
import razorpay
from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024
raw_origins = os.getenv("FRONTEND_ORIGINS", "*").strip()
origins = "*" if raw_origins == "*" else [v.strip() for v in raw_origins.split(",") if v.strip()]
CORS(app, resources={r"/api/*": {"origins": origins}})

KEY_ID = os.getenv("RAZORPAY_KEY_ID", "").strip()
KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "").strip()
gateway = razorpay.Client(auth=(KEY_ID, KEY_SECRET)) if KEY_ID and KEY_SECRET else None

# Server-side catalogue: browser-submitted prices are never trusted.
FOODS = {
 "1":("Pahadi Veg Thali",120),"2":("Rajma Chawal",90),"3":("Aloo Ke Gutke",70),
 "4":("Aloo Paratha",60),"5":("Kadhi Chawal",85),"6":("Fresh Salad & Raita",35),
 "7":("Instant Maggi",40),"8":("Veg Sandwich",50),"9":("Soup",40),
 "10":("Onion Pakode",50),"11":("Aloo Pakode",50),"12":("Pahadi Special Thali",300),
 "13":("Extra Desi Cow Ghee",10),"14":("Sprout",50),"15":("Fruit Chaat",50)
}
PLANS = {
 "breakfast1":("Breakfast Tiffin – 1 Day",60),"breakfast7":("Breakfast Tiffin – 7 Days",350),
 "breakfast15":("Breakfast Tiffin – 15 Days",600),"breakfast30":("Breakfast Tiffin – 1 Month",1100),
 "lunch7":("Lunch Tiffin – 7 Days",490),"lunch15":("Lunch Tiffin – 15 Days",900),
 "lunch30":("Lunch Tiffin – 1 Month",1800),"dinner7":("Dinner Tiffin – 7 Days",490),
 "dinner15":("Dinner Tiffin – 15 Days",900),"dinner30":("Dinner Tiffin – 1 Month",1800)
}

def error(message, status=400):
 return jsonify({"error":message}), status

def calculate(items):
 if not isinstance(items,list) or not items or len(items)>30:
  raise ValueError("Cart is empty or invalid.")
 result=[]; total=0
 for item in items:
  if not isinstance(item,dict): raise ValueError("Invalid cart item.")
  item_id=str(item.get("id","")).strip()
  qty=item.get("qty",1)
  if isinstance(qty,bool) or not isinstance(qty,int) or qty<1 or qty>20:
   raise ValueError("Quantity must be between 1 and 20.")
  if item_id.startswith("plan-"):
   product=PLANS.get(item_id[5:])
   if qty!=1: raise ValueError("A tiffin plan can only be purchased once per checkout.")
  else: product=FOODS.get(item_id)
  if not product: raise ValueError("Unknown item. Refresh the website and try again.")
  name,price=product; line=price*qty; total+=line
  result.append({"id":item_id,"name":name,"price":price,"qty":qty,"line_total":line})
 if total<1 or total>500000: raise ValueError("Order amount is outside the allowed range.")
 return result,total

@app.get("/")
def home():
 return jsonify({"service":"Pahadi Rasoi Razorpay API","status":"ok"})

@app.get("/api/health")
def health():
 return jsonify({"status":"ok","razorpay_configured":bool(gateway)})

@app.post("/api/create-order")
def create_order():
 if gateway is None: return error("Razorpay keys are not configured in Render.",503)
 data=request.get_json(silent=True) or {}
 try: items,total=calculate(data.get("items"))
 except ValueError as exc: return error(str(exc))
 customer=data.get("customer") if isinstance(data.get("customer"),dict) else {}
 try:
  order=gateway.order.create(data={
   "amount":total*100,"currency":"INR","receipt":"pr_"+secrets.token_hex(8),
   "notes":{"business":"Pahadi Rasoi","customer_name":str(customer.get("name",""))[:80],
    "customer_phone":re.sub(r"\\D","",str(customer.get("phone","")))[:15],
    "items":", ".join(f"{x['qty']}x {x['name']}" for x in items)[:250]}
  })
 except Exception:
  app.logger.exception("Razorpay order creation failed")
  return error("Razorpay could not create the order. Please try again.",502)
 return jsonify({"order_id":order["id"],"amount":order["amount"],"currency":order["currency"],
  "key_id":KEY_ID,"items":items})

@app.post("/api/verify-payment")
def verify_payment():
 if gateway is None: return error("Razorpay keys are not configured.",503)
 data=request.get_json(silent=True) or {}
 order_id=str(data.get("razorpay_order_id","")).strip()
 payment_id=str(data.get("razorpay_payment_id","")).strip()
 signature=str(data.get("razorpay_signature","")).strip()
 if not order_id or not payment_id or not signature: return error("Missing payment verification fields.")
 try:
  gateway.utility.verify_payment_signature({"razorpay_order_id":order_id,
   "razorpay_payment_id":payment_id,"razorpay_signature":signature})
  payment=gateway.payment.fetch(payment_id)
  if payment.get("order_id")!=order_id: return error("Payment does not match this order.")
  if payment.get("status")!="captured": return error("Payment is not captured yet.",409)
  if payment.get("currency")!="INR" or int(payment.get("amount",0))<=0:
   return error("Payment amount or currency is invalid.")
 except razorpay.errors.SignatureVerificationError:
  return error("Payment signature verification failed.")
 except Exception:
  app.logger.exception("Razorpay verification failed")
  return error("Could not verify payment. Contact the kitchen with your Payment ID.",502)
 return jsonify({"verified":True,"payment_id":payment_id,"order_id":order_id,
  "amount":int(payment["amount"]),"currency":payment["currency"],"status":payment["status"]})

if __name__=="__main__":
 app.run(host="0.0.0.0",port=int(os.getenv("PORT","10000")))
