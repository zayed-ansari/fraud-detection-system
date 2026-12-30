# =========================
# UPI TRANSACTION PRODUCER
# =========================

import json 
import math
import sys


from datetime import datetime
from uuid import uuid4
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.ledger import get_balance, start_transaction
from flask import Flask, request, jsonify, render_template_string
from kafka import KafkaProducer

app = Flask(__name__)

producer = KafkaProducer(
    bootstrap_servers="localhost: 9092",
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
    .pending {
            background: #fff3cd;
            color: #856404;
        }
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
      el.className = 'msg ' + (
            json.status === 'pending' ? 'pending' :
            json.status === 'ok' ? 'success' : 'error'
        );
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
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "status": "error",
            "message": "Invalid request."
        }), 400

    sender = data.get("sender")
    receiver = data.get("receiver")

    try:
        amount = float(str(data.get("amount", 0)))
    except (ValueError, TypeError):
        return jsonify({
            "status": "error",
            "message": "Invalid amount."
        }), 400

    if not isinstance(sender, str) or sender not in UPI_ACCOUNTS:
        return jsonify({
            "status": "error",
            "message": "Sender not found."
        }), 400

    if not isinstance(receiver, str) or receiver not in UPI_ACCOUNTS:
        return jsonify({
            "status": "error",
            "message": "Receiver not found."
        }), 400

    if sender == receiver:
        return jsonify({
            "status": "error",
            "message": "Cannot transfer to the same account."
        }), 400

    if (
        not math.isfinite(amount)
        or amount <= 0
        or amount != round(amount, 2)
    ):
        return jsonify({
            "status": "error",
            "message": "Invalid transaction amount."
        }), 400

    account = UPI_ACCOUNTS[sender]
    destination = UPI_ACCOUNTS[receiver]

    origin_balance = get_balance(
        account["name"],
        account["balance"]
    )

    destination_balance = get_balance(
        destination["name"],
        destination["balance"]
    )

    if amount > origin_balance:
        return jsonify({
            "status": "error",
            "message": "Insufficient balance."
        }), 400



    event = {
        "transaction_id": str(uuid4()),
        "source": "UPI",
        "type": "TRANSFER",
        "step": datetime.now().hour,
        "amount": amount,
        "nameOrig": account["name"],
        "oldbalanceOrg": origin_balance,
        "newbalanceOrig": round(origin_balance - amount, 2),
        "nameDest": destination["name"],
        "oldbalanceDest": destination_balance,
        "newbalanceDest": round(destination_balance + amount, 2),
        "is_merchant_dest": 0,
        "timestamp": datetime.now().isoformat()
    }

    try:
        start_transaction(event, account["balance"])
    except ValueError as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 409

    try:
        producer.send("transactions", event).get(timeout=10)
    except Exception as e:
        print(f"Kafka delivery failed: {e}")

        return jsonify({
            "status": "error",
            "message": "Delivery uncertain. Transaction remains pending.",
            "transaction_id": event["transaction_id"]
        }), 503

    return jsonify({
        "status": "pending",
        "message": f"₹{amount:.2f} transfer submitted. Awaiting fraud decision.",
        "transaction_id": event["transaction_id"]
    }), 202

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)