# =========================
# FLASK ROUTES
# =========================

import time 
import hmac 
import hashlib
import os 
import pymongo

from portal_api import portal
from pymongo import ReturnDocument
from flask import Flask, request, jsonify, render_template_string
from dotenv import load_dotenv
from pathlib import Path
from flask import send_from_directory

load_dotenv()

app = Flask(__name__)
app.register_blueprint(portal)

SECRET_KEY = os.getenv("SECRET_KEY")
YOUR_EMAIL = os.getenv("YOUR_EMAIL")

mongo_client = pymongo.MongoClient(
    os.getenv("MONGO_URI", "mongodb://localhost:27017/")
)
mongo_col = mongo_client["frauddb"]["transactions"]


def verify_token(txn_id: str, action: str, token: str) -> bool:
    if not SECRET_KEY:
        return False

    expected = hmac.new(
        SECRET_KEY.encode(),
        f"{txn_id}:{action}".encode(),
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(expected, token)



@app.route("/api/txn/decide", methods=["GET", "POST"])
def decide():
    data = request.args if request.method == "GET" else request.form

    txn_id = data.get("txn_id")
    action = data.get("action")
    token = data.get("token")

    if not all([txn_id, action, token]):
        return jsonify({"error": "missing parameters"}), 400

    if action not in ("approve", "reject"):
        return jsonify({"error": "invalid action"}), 400

    if not verify_token(txn_id, action, token):
        return jsonify({"error": "invalid token"}), 403

    pending_filter = {
        "transaction_id": txn_id,
        "ledger_version": 1,
        "status": "pending_review",
        "deadline": {"$gt": time.time()}
    }

    txn = mongo_col.find_one(pending_filter)

    if txn is None:
        return render_template_string(
            ALREADY_HANDLED,
            txn_id=txn_id
        ), 409

    if request.method == "GET":
        return render_template_string(
            CONFIRM_PAGE,
            txn_id=txn_id,
            action=action,
            token=token,
            amount=txn["amount"]
        )

    status = "approved" if action == "approve" else "rejected"

    pending_filter["deadline"] = {"$gt": time.time()}

    txn = mongo_col.find_one_and_update(
        pending_filter,
        {
            "$set": {
                "status": status,
                "decision_by": "user",
                "decided_at": time.time()
            }
        },
        return_document=ReturnDocument.AFTER
    )

    if txn is None:
        return render_template_string(
            ALREADY_HANDLED,
            txn_id=txn_id
        ), 409

    print(f"Transaction {txn_id}: {status} by user")

    return render_template_string(
        DECISION_PAGE,
        action=status,
        color="#27ae60" if status == "approved" else "#c0392b",
        emoji  = "success" if status == "approved" else "failed",
        txn_id=txn_id,
        amount=txn["amount"]
    )
# =========================
# DASHBOARD
# =========================

@app.route("/dashboard")
def dashboard():
    
    return render_template_string(DASHBOARD_PAGE)

@app.route("/api/transactions")
def get_transactions():
    base_filter = {"ledger_version": 1}

    txns = list(
        mongo_col.find(base_filter, {"_id": 0})
        .sort("_id", -1)
        .limit(50)
    )

    return jsonify({
        "transactions": txns,
        "stats": {
            "total": mongo_col.count_documents(base_filter),
            "flagged": mongo_col.count_documents({
                **base_filter,
                "status": "pending_review"
            }),
            "approved": mongo_col.count_documents({
                **base_filter,
                "status": "approved"
            }),
            "rejected": mongo_col.count_documents({
                **base_filter,
                "status": "rejected"
            })
        }
    })


# =========================
# HTML TEMPLATES
# =========================
 
DECISION_PAGE = """
<!DOCTYPE html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Transaction {{ action }}</title>
  <style>
    body { font-family: sans-serif; display: flex; align-items: center;
           justify-content: center; height: 100vh; margin: 0; background: #f5f5f5; }
    .card { background: white; padding: 40px; border-radius: 12px;
            text-align: center; box-shadow: 0 2px 12px rgba(0,0,0,0.1); }
    h1 { color: {{ color }}; }
  </style>
</head>
<body>
  <div class="card">
    <div style="font-size: 48px">{{ emoji }}</div>
    <h1>Transaction {{ action }}</h1>
    <p>Transaction ID: <b>{{ txn_id }}</b></p>
    <p>Amount: <b>₹{{ "%.2f"|format(amount) }}</b></p>
    <p style="color:#888;font-size:13px">You can close this tab.</p>
  </div>
</body>
</html>
"""

ALREADY_HANDLED = """
<!DOCTYPE html>
<html>
<body style="font-family:sans-serif;text-align:center;padding:60px">
  <h2>Already handled or expired</h2>
  <p>This transaction was already decided or the 15 minute window passed.</p>
  <p style="color:#888">Account: {{ txn_id }}</p>
</body>
</html>
"""
CONFIRM_PAGE = """
<!DOCTYPE html>
<html>
<body style="font-family:sans-serif;text-align:center;padding:60px">
    <h2>Confirm transaction {{ action }}</h2>
    <p>Amount: ₹{{ "%.2f"|format(amount) }}</p>
    <form method="POST" action="/api/txn/decide">
        <input type="hidden" name="txn_id" value="{{ txn_id }}">
        <input type="hidden" name="action" value="{{ action }}">
        <input type="hidden" name="token" value="{{ token }}">
        <button type="submit">
            Confirm {{ action }}
        </button>
    </form>
</body>
</html>
"""

DASHBOARD_PAGE = """
<!DOCTYPE html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Fraud Detection Dashboard</title>
  <style>
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: sans-serif; background: #0f0f0f; color: #e0e0e0; padding: 24px; }
h1 { font-size: 20px; font-weight: 600; margin-bottom: 20px; }
.stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 24px; }
.stat { background: #1a1a1a; border-radius: 10px; padding: 16px 20px; border: 1px solid #2a2a2a; }
.stat-label { font-size: 12px; color: #666; margin-bottom: 6px; }
.stat-value { font-size: 26px; font-weight: 600; }
.total { color: #e0e0e0; }
.flagged { color: #f39c12; }
.approved { color: #2ecc71; }
.rejected { color: #e74c3c; }
table { width: 100%; border-collapse: collapse; background: #1a1a1a; border-radius: 10px; overflow: hidden; border: 1px solid #2a2a2a; }
th { background: #141414; font-size: 12px; color: #555; font-weight: 500; text-align: left; padding: 10px 14px; border-bottom: 1px solid #2a2a2a; }
td { font-size: 13px; padding: 10px 14px; border-bottom: 1px solid #222; color: #ccc; }
tr:last-child td { border-bottom: none; }
.badge { display: inline-block; padding: 3px 10px; border-radius: 20px; font-size: 11px; font-weight: 500; }
.badge-approved { background: #1a3a2a; color: #2ecc71; }
.badge-rejected { background: #3a1a1a; color: #e74c3c; }
.badge-pending  { background: #3a2a0a; color: #f39c12; }
.score-high { color: #e74c3c; font-weight: 600; }
.score-mid  { color: #f39c12; font-weight: 500; }
  </style>
</head>
<body>
  <h1>Fraud Detection Dashboard</h1>
  <div class="stats">
    <div class="stat"><div class="stat-label">Total Transactions</div><div class="stat-value total" id="total">—</div></div>
    <div class="stat"><div class="stat-label">Flagged</div><div class="stat-value flagged" id="flagged">—</div></div>
    <div class="stat"><div class="stat-label">Approved</div><div class="stat-value approved" id="approved">—</div></div>
    <div class="stat"><div class="stat-label">Rejected</div><div class="stat-value rejected" id="rejected">—</div></div>
  </div>
  <div class="refresh" id="refresh-time">Refreshing every 5s</div>
  <table>
    <thead>
      <tr>
        <th>Account</th>
        <th>Source</th>
        <th>Amount</th>
        <th>ML Score</th>
        <th>Behavioural Flag</th>
        <th>Velocity</th>
        <th>New Beneficiary</th>
        <th>Odd Hour</th>
        <th>Status</th>
        <th>Time</th>
      </tr>
    </thead>
    <tbody id="txn-body"></tbody>
  </table>

  <script>
    function scoreClass(s) {
      if (s >= 0.85) return 'score-high';
      if (s >= 0.5)  return 'score-mid';
      return 'score-low';
    }
    function badge(status) {
      if (status === 'approved')       return '<span class="badge badge-approved">approved</span>';
      if (status === 'rejected')       return '<span class="badge badge-rejected">rejected</span>';
      if (status === 'pending_review') return '<span class="badge badge-pending">pending</span>';
      if (status === 'pending')
          return '<span class="badge badge-pending">awaiting screening</span>';
      return status;
    }
    function load() {
      fetch('/api/transactions')
        .then(r => r.json())
        .then(data => {
          document.getElementById('total').textContent    = data.stats.total;
          document.getElementById('flagged').textContent  = data.stats.flagged;
          document.getElementById('approved').textContent = data.stats.approved;
          document.getElementById('rejected').textContent = data.stats.rejected;

          const tbody = document.getElementById('txn-body');
          tbody.innerHTML = data.transactions.map(t => {
            const score = t.ml_score ?? t.fraud_score;
            const ml = score == null ? '—' : Number(score).toFixed(4);
            const time = t.timestamp ? t.timestamp.slice(0, 19).replace('T', ' ') : '—';
            return `<tr>
              <td>${t.nameOrig}</td>
              <td>${t.source}</td>
              <td>₹${Number(t.amount).toLocaleString('en-IN')}</td>
              <td class="${scoreClass(ml)}">${ml}</td>
              <td>${t.behavioural_flag == null ? '—' : t.behavioural_flag ? 'Yes' : 'No'}</td>
              <td>${t.velocity ?? '—'}</td>
              <td>${t.is_new_beneficiary ?? '—'}</td>
              <td>${t.is_odd_hour ?? '—'}</td>
              <td>${badge(t.status)}</td>
              <td>${time}</td>
            </tr>`;
          }).join('');

          document.getElementById('refresh-time').textContent =
            'Last updated: ' + new Date().toLocaleTimeString();
        });
    }
    load();
    setInterval(load, 5000);
  </script>
</body>
</html>
"""

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend" / "dist"


@app.route("/")
@app.route("/login")
@app.route("/customer")
@app.route("/customer/<path:page>")
@app.route("/admin")
@app.route("/admin/<path:page>")
def serve_frontend(page=None):
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/assets/<path:filename>")
def serve_assets(filename):
    return send_from_directory(
        FRONTEND_DIR / "assets", filename
    )


@app.route("/src/assets/<path:filename>")
def serve_source_assets(filename):
    return send_from_directory(
        FRONTEND_DIR / "src" / "assets", filename
    )

if __name__ =="__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)