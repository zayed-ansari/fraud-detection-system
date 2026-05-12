# =========================
# UPI TRANSACTION PRODUCER
# =========================

import json 
import random 
from datetime import datetime

from flask import Flask, request, jsonify, render_template_string
from kafka import KafkaProducer
import redis
redis_client = redis.Redis(host='localhost', port=6379, db=0)
app = Flask(__name__)

producer = KafkaProducer(
    bootstrap_servers = "localhost: 9092",
    value_serializer = lambda v: json.dumps(v).encode('utf-8')
)

# Mock UPI accounts

UPI_ACCOUNTS = {
    "zayed@okaxis":   {"balance": 85000.0,  "name": "C1111111111"},
    "test@paytm":     {"balance": 12000.0,  "name": "C2222222222"},
    "demo@ybl":       {"balance": 200000.0, "name": "C3333333333"},
}

FORM = """
    <!DOCTYPE html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>MockUPI</title>
  <style>
    body { font-family: sans-serif; max-width: 400px; margin: 40px auto; padding: 0 20px; }
    input, select { width: 100%; padding: 10px; margin: 8px 0; box-sizing: border-box; border: 1px solid #ddd; border-radius: 6px; font-size: 16px; }
    button { width: 100%; padding: 12px; background: #6c47ff; color: white; border: none; border-radius: 6px; font-size: 16px; cursor: pointer; }
    .msg { margin-top: 12px; padding: 10px; border-radius: 6px; }
    .success { background: #e6f4ea; color: #2d6a4f; }
    .error   { background: #fce8e6; color: #c0392b; }
  </style>
</head>
<body>
  <h2>MockUPI Payment</h2>
  <form id="form">
    <label>From UPI ID</label>
    <select name="sender" id="sender">
      <option value="zayed@okaxis">zayed@okaxis</option>
      <option value="test@paytm">test@paytm</option>
      <option value="demo@ybl">demo@ybl</option>
    </select>
    <label>To UPI ID</label>
    <input name="receiver" placeholder="merchant@paytm" required/>
    <label>Amount (₹)</label>
    <input name="amount" type="number" placeholder="500" required/>
    <label>Note (optional)</label>
    <input name="note" placeholder="Dinner, rent..."/>
    <button type="submit">Pay Now</button>
  </form>
  <div id="msg"></div>
  <script>
    document.getElementById('form').onsubmit = async (e) => {
      e.preventDefault();
      const data = Object.fromEntries(new FormData(e.target));
      const res = await fetch('/pay', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(data)
      });
      const json = await res.json();
      const el = document.getElementById('msg');
      el.className = 'msg ' + (json.status === 'ok' ? 'success' : 'error');
      el.innerText = json.message;
    };
  </script>
</body>
</html>
"""
# UPI payment endpoint

@app.route("/")
def index():
    return render_template_string(FORM)

@app.route("/pay", methods=["POST"])
def pay():
    data = request.get_json()
    sender   = data.get("sender")
    receiver = data.get("receiver", "unknown@upi")
    amount   = float(data.get("amount", 0))

    if sender not in UPI_ACCOUNTS:
        return jsonify({"status": "error", "message": "Sender not found"})

    account = UPI_ACCOUNTS[sender]

    if redis_client.exists(f"frozen:{account['name']}"):
        return jsonify({
            "status": "error",
            "message": "⛔ Account frozen due to suspicious activity. Check your email to unfreeze."
        })

    is_merchant = not receiver.endswith(("@okaxis","@ybl","@paytm","@upi","@ibl"))
    old_balance = account["balance"]

    event = {
        "source": "UPI",
        "type": "TRANSFER",
        "step": datetime.now().hour,
        "amount": amount,
        "nameOrig": account["name"],
        "oldbalanceOrg": old_balance,
        "newbalanceOrig": old_balance - amount,
        "oldbalanceDest": random.uniform(0, 50000),
        "newbalanceDest": random.uniform(0, 50000) + amount,
        "nameDest": f"M{random.randint(100000,999999)}" if is_merchant else f"C{random.randint(100000,999999)}",
        "is_merchant_dest": 1 if is_merchant else 0,
        "timestamp": datetime.now().isoformat()
    }

    producer.send("transactions", event)
    producer.flush()
    account["balance"] -= amount

    return jsonify({"status": "ok", "message": f"₹{amount:.2f} sent to {receiver} ✓"})
    
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)