"""Local UserBank simulation API; register portal on the existing Flask app."""
import argparse
import hashlib
import json
import math
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from functools import wraps
from getpass import getpass
from uuid import uuid4
from html import escape

try:
    from .otp import issue_otp, verify_otp, OTPError
    from .email_alert import get_notification_email, send_html_email

except ImportError:
    from otp import issue_otp, verify_otp, OTPError
    from email_alert import get_notification_email, send_html_email

from flask import Blueprint, current_app, g, jsonify, request
from kafka import KafkaProducer
from pymongo import ReturnDocument
from werkzeug.security import check_password_hash, generate_password_hash

try:
    from .ledger import get_balance, start_transaction, transactions
except ImportError:
    from ledger import get_balance, start_transaction, transactions

portal = Blueprint("userbank_portal", __name__, url_prefix="/api/portal")
db = transactions.database
users = db["portal_users"]
sessions = db["portal_sessions"]
attempts = db["portal_login_attempts"]
ACCOUNTS = {
    "C1231006815": (170000, "", "ATM customer 1234"),
    "C5678901234": (50000, "", "ATM customer 5678"),
    "C9999000001": (9000, "", "ATM customer 9999"),
    "C1111111111": (85000, "zayed@okaxis", "Zayed"),
    "C2222222222": (12000, "test@paytm", "Test customer"),
    "C3333333333": (200000, "demo@ybl", "Demo customer"),
}
VPA = {v[1]: k for k, v in ACCOUNTS.items() if v[1]}
STATUSES = {"pending": "Awaiting Screening", "pending_review": "Under Review",
            "approved": "Approved", "rejected": "Rejected"}
LIMIT = 500


def failure(message, status=400):
    return jsonify(error=message), status


def body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def profile(user):
    account = user.get("account_id", "")
    return {"id": str(user["_id"]), "name": user["name"],
            "initials": "".join(x[0].upper() for x in user["name"].split()[:2]),
            "email": user["login"], "role": user["role"],
            "accountLabel": account or "Risk analyst", "accountNumberMasked": account,
            "upiVpa": ACCOUNTS.get(account, (0, "", ""))[1], "title": "Risk analyst" if user["role"] == "admin" else "Customer"}


def authenticated(role=None):
    def decorate(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            header = request.headers.get("Authorization", "")
            if not header.startswith("Bearer ") or len(header) > 200:
                return failure("Please sign in.", 401)
            key = token_hash(header[7:])
            session = sessions.find_one({"_id": key, "expires_at": {"$gt": datetime.now(timezone.utc)}})
            user = users.find_one({"_id": session["user_id"]}) if session else None
            if not user:
                return failure("Session expired. Sign in again.", 401)
            if role and user["role"] != role:
                return failure("Access denied.", 403)
            g.portal_user, g.portal_session = user, key
            return fn(*args, **kwargs)
        return wrapped
    return decorate


@portal.post("/auth/login")
def login():
    data = body()
    login_id, password = data.get("email"), data.get("password")
    if not isinstance(login_id, str) or not isinstance(password, str) or len(login_id) > 150 or len(password) > 256:
        return failure("Invalid credentials.", 401)
    login_id = login_id.strip().lower()
    # Rate limit per IP + login in fixed 5-minute windows, including unknown accounts.
    window = int(time.time()) // 300
    key = token_hash(f"{request.remote_addr}:{login_id}:{window}")
    attempt = attempts.find_one_and_update({"_id": key}, {"$inc": {"count": 1},
        "$setOnInsert": {"expires_at": datetime.now(timezone.utc) + timedelta(minutes=10)}},
        upsert=True, return_document=ReturnDocument.AFTER)
    if attempt["count"] > 10:
        return failure("Too many attempts. Try again in five minutes.", 429)
    user = users.find_one({"login": login_id})
    if not user or not check_password_hash(user["password_hash"], password):
        return failure("Invalid credentials.", 401)
    attempts.delete_one({"_id": key})
    token = secrets.token_urlsafe(32)
    sessions.insert_one({"_id": token_hash(token), "user_id": user["_id"],
                         "expires_at": datetime.now(timezone.utc) + timedelta(hours=8)})
    return jsonify(user=profile(user), token=token)


@portal.get("/auth/me")
@authenticated()
def me():
    return jsonify(user=profile(g.portal_user))


@portal.post("/auth/logout")
@authenticated()
def logout():
    sessions.delete_one({"_id": g.portal_session})
    return jsonify(ok=True)


def label(account):
    if account == "ATM_001":
        return "ATM withdrawal"
    if not hasattr(g, "portal_names"):
        g.portal_names = {u["account_id"]: u["name"] for u in users.find({"role": "customer"}, {"account_id": 1, "name": 1})}
    return g.portal_names.get(account, ACCOUNTS.get(account, (0, "", account))[2])


def date_text(value):
    if not value:
        return "—"
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value).astimezone().isoformat(timespec="seconds")
        return str(value)
    except (ValueError, OverflowError, OSError):
        return "—"


def view(record, account=None):
    sender, receiver = record["nameOrig"], record["nameDest"]
    incoming = account is not None and sender != account and receiver == account
    other = sender if incoming else receiver
    status = STATUSES[record["status"]]
    score = record.get("ml_score", record.get("fraud_score"))
    if not isinstance(score, (int, float)) or not math.isfinite(score):
        score = None
    who = record.get("decision_by")
    maker = {"user": "User", "agent": "Timeout Agent", "analyst": "Risk Analyst"}.get(who)
    if not maker:
        maker = ("Automated Screening" if record["status"] == "approved"
                 else "Validation" if record["status"] == "rejected" else "Pending")
    reasons = record.get("risk_reasons") or []
    deadline = record.get("deadline")
    return {
        "id": record["transaction_id"], "utr": record["transaction_id"],
        "counterparty": label(other), "identifier": ACCOUNTS.get(other, (0, "", ""))[1] or other,
        "channel": "UPI Transfer" if record["source"] == "UPI" else "ATM Cash",
        "channelCategory": record["source"], "sourceAccount": sender,
        "timestamp": date_text(record.get("timestamp")), "amount": record["amount"],
        "status": status, "mlScore": score, "behaviouralFlags": reasons,
        "decisionAttribution": maker, "decidedBy": maker, "note": record.get("note", ""),
        "drainPct": record["drain_ratio"] * 100 if record.get("drain_ratio") is not None else None,
        "velocity": str(record["velocity"]) if record.get("velocity") is not None else None,
        "timeoutRemainingSec": max(0, int(deadline - time.time())) if deadline and status in ("Under Review", "Awaiting Screening") else None,
        "direction": "incoming" if incoming else "outgoing",
        "decidedAt": date_text(record.get("decided_at") or record.get("screened_at")),
        "reason": record.get("decision_reason") or "; ".join(reasons) or "—",
    }


@portal.get("/state")
@authenticated()
def state():
    account = g.portal_user.get("account_id")
    query = {"ledger_version": 1, "status": {"$in": list(STATUSES)}}
    balance, held = None, 0
    if g.portal_user["role"] == "customer":
        query["$or"] = [{"nameOrig": account}, {"nameDest": account, "status": "approved"}]
        balance = get_balance(account, ACCOUNTS[account][0])
        held = sum(t.get("amount_paise", 0) for t in transactions.find({
            "ledger_version": 1, "nameOrig": account, "status": {"$in": ["pending", "pending_review"]}},
            {"amount_paise": 1})) / 100
    rows = list(transactions.find(query).sort("_id", -1).limit(LIMIT))
    return jsonify(balance=balance, held=held, transactions=[view(t, account) for t in rows], limit=LIMIT)


def parse_amount(value):
    try:
        amount = Decimal(str(value))
        if not amount.is_finite() or amount <= 0 or amount > Decimal("100000000") or amount != amount.quantize(Decimal("0.01")):
            raise ValueError
        return float(amount)
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("Enter a positive amount with at most two decimal places.")


def submit(data, source, destination):
    sender = g.portal_user["account_id"]
    try:
        amount = parse_amount(data.get("amount"))
        old = get_balance(sender, ACCOUNTS[sender][0])
        if amount > old:
            return failure("Insufficient balance.")
        dest_balance = get_balance(destination, ACCOUNTS[destination][0]) if source == "UPI" else 0.0
        now = datetime.now()
        event = {"transaction_id": str(uuid4()), "source": source,
                 "type": "TRANSFER" if source == "UPI" else "CASH_OUT", "step": now.hour,
                 "amount": amount, "nameOrig": sender, "oldbalanceOrg": old,
                 "newbalanceOrig": round(old - amount, 2), "nameDest": destination,
                 "oldbalanceDest": dest_balance,
                 "newbalanceDest": round(dest_balance + amount, 2) if source == "UPI" else 0.0,
                 "is_merchant_dest": 0, "timestamp": now.isoformat(),
                 "note": str(data.get("note") or "")[:200]}
        start_transaction(event, ACCOUNTS[sender][0])
    except ValueError as exc:
        return failure(str(exc), 409)
    except Exception:
        current_app.logger.exception("Ledger error")
        return failure("Ledger unavailable. Check backend logs.", 503)
    producer = None
    message = "Submitted. Awaiting fraud screening."
    try:
        producer = KafkaProducer(
                    bootstrap_servers=os.getenv(
                        "KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"
                    ),
                    value_serializer=lambda value: json.dumps(value).encode("utf-8"),
                    max_block_ms=5000
)
        producer.send("transactions", event).get(timeout=10)
    except Exception:
        current_app.logger.exception("Kafka delivery unconfirmed")
        # Delivery can be ambiguous; do not retry or debit independently.
        message = "Kafka delivery unconfirmed. Transaction remains recorded; the timeout agent will resolve it if not screened."
    finally:
        if producer is not None:
            producer.close(timeout=1)
    record = transactions.find_one({"ledger_version": 1, "transaction_id": event["transaction_id"]})
    return jsonify(transaction=view(record, sender), message=message), 202


@portal.get("/upi/verify")
@authenticated("customer")
def verify_upi():
    destination = VPA.get(request.args.get("vpa", "").strip().lower())
    if not destination or destination == g.portal_user["account_id"]:
        return failure("Recipient not found or is your own account.", 404)
    return jsonify(name=label(destination))


@portal.post("/transfers/upi")
@authenticated("customer")
def upi():
    data = body()
    vpa = data.get("vpa")
    destination = VPA.get(vpa.strip().lower()) if isinstance(vpa, str) else None
    if not destination or destination == g.portal_user["account_id"]:
        return failure("Choose another registered UPI account.")
    return submit(data, "UPI", destination)


@portal.post("/atm/simulate")
@authenticated("customer")
def atm():
    data = body()
    pin = data.get("pin")
    if not isinstance(pin, str) or not (len(pin) == 4 and pin.isdigit()):
        return failure("Invalid ATM PIN.", 403)
    key = token_hash(f"pin:{g.portal_user['_id']}:{int(time.time()) // 300}")
    attempt = attempts.find_one_and_update({"_id": key}, {"$inc": {"count": 1},
        "$setOnInsert": {"expires_at": datetime.now(timezone.utc) + timedelta(minutes=10)}},
        upsert=True, return_document=ReturnDocument.AFTER)
    if attempt["count"] > 5:
        return failure("Too many PIN attempts. Try again in five minutes.", 429)
    if not check_password_hash(g.portal_user.get("pin_hash", ""), pin):
        return failure("Incorrect ATM PIN.", 403)
    attempts.delete_one({"_id": key})
    return submit(data, "ATM", "ATM_001")


@portal.post("/transactions/<transaction_id>/otp")
@authenticated("customer")
def request_otp(transaction_id):
    outcome = body().get("outcome")

    if outcome not in ("Approved", "Rejected"):
        return failure("Invalid decision.")

    account_id = g.portal_user["account_id"]

    record = transactions.find_one({
        "ledger_version": 1,
        "transaction_id": transaction_id,
        "nameOrig": account_id,
        "status": "pending_review",
        "deadline": {"$gt": time.time()}
    })

    if not record:
        return failure("Transaction unavailable or expired.", 409)

    try:
        recipient = get_notification_email(account_id)

        code, ttl = issue_otp(
            account_id,
            transaction_id,
            outcome,
            record["deadline"] - time.time()
        )

        html = f"""
        <h2>UserBank Transaction Verification</h2>

        <p>Amount: ₹{record["amount"]:,.2f}</p>
        <p>Recipient: {escape(str(record["nameDest"]))}</p>
        <p>Requested decision: {escape(outcome)}</p>
        <p>Transaction: {escape(transaction_id)}</p>

        <h1>{code}</h1>

        <p>This code expires in at most 5 minutes.</p>
        <p>Never share this code with anyone.</p>
        """

        send_html_email(
            recipient=recipient,
            subject="UserBank — Transaction Verification OTP",
            html=html
        )

    except OTPError as e:
        return failure(str(e), 429)

    except Exception:
        current_app.logger.exception("OTP delivery failed")
        return failure("Unable to send verification code.", 503)

    return jsonify({
        "message": "Verification code sent to your registered email.",
        "expires_in": ttl
    })

@portal.post("/transactions/<transaction_id>/decision")
@authenticated("customer")
def decide(transaction_id):
    data = body()

    outcome = data.get("outcome")
    code = data.get("otp")

    if outcome not in ("Approved", "Rejected"):
        return failure("Invalid decision.")

    if (
        not isinstance(code, str)
        or len(code) != 6
        or not code.isascii()
        or not code.isdigit()
    ):
        return failure("A valid 6-digit OTP is required.", 400)

    account_id = g.portal_user["account_id"]

    query = {
        "ledger_version": 1,
        "transaction_id": transaction_id,
        "nameOrig": account_id,
        "status": "pending_review",
        "deadline": {"$gt": time.time()}
    }

    if not transactions.find_one(query):
        return failure("Transaction unavailable or expired.", 409)

    try:
        verified = verify_otp(
            account_id,
            transaction_id,
            outcome,
            code
        )

    except Exception:
        current_app.logger.exception("OTP verification failed")
        return failure("Verification service unavailable.", 503)

    if not verified:
        return failure("Incorrect or expired OTP.", 403)

    now = time.time()
    query["deadline"] = {"$gt": now}

    record = transactions.find_one_and_update(
        query,
        {
            "$set": {
                "status": outcome.lower(),
                "decision_by": "user",
                "decided_at": now,
                "decision_reason": "Customer verified via email OTP"
            }
        },
        return_document=ReturnDocument.AFTER
    )

    if not record:
        return failure("Transaction already handled or expired.", 409)

    return jsonify(
        transaction=view(record, account_id)
    )

def seed(identifier):
    account = VPA.get(identifier.lower(), identifier.upper())
    role = "admin" if identifier.lower() == "admin" else "customer"
    if role == "customer" and account not in ACCOUNTS:
        raise SystemExit("Unknown account. Use an existing account ID or UPI ID.")
    login_id = "admin" if role == "admin" else (ACCOUNTS[account][1] or account.lower())
    if users.find_one({"login": login_id}):
        raise SystemExit("Login exists; no credentials were changed.")
    name = input("Display name: ").strip()
    password = getpass("New password (min 10 characters): ")
    if not name or len(name) > 80 or not 10 <= len(password) <= 256 or password != getpass("Confirm password: "):
        raise SystemExit("Invalid name/password or passwords do not match.")
    doc = {"login": login_id, "name": name, "role": role,
           "password_hash": generate_password_hash(password)}
    if role == "customer":
        pin = getpass("New 4-digit portal ATM PIN: ")
        if len(pin) != 4 or not pin.isdigit():
            raise SystemExit("PIN must be four digits.")
        doc.update(account_id=account, pin_hash=generate_password_hash(pin))
    users.create_index("login", unique=True)
    users.create_index("account_id", unique=True, sparse=True)
    sessions.create_index("expires_at", expireAfterSeconds=0)
    attempts.create_index("expires_at", expireAfterSeconds=0)
    users.insert_one(doc)
    print(f"Created {role} login: {login_id}. Existing transaction balances were not changed.")


def set_email(identifier):
    login_id = identifier.strip().lower()

    email = input("Notification email: ").strip().lower()

    if not email or "@" not in email:
        raise SystemExit("Invalid email address.")

    result = users.update_one(
        {
            "login": login_id,
            "role": "customer"
        },
        {
            "$set": {
                "notification_email": email
            }
        }
    )

    if result.matched_count == 0:
        raise SystemExit("Customer account not found.")

    print(f"Notification email configured for {login_id}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "command",
        choices=["seed", "set-email"]
    )

    parser.add_argument("identifier")

    args = parser.parse_args()

    if args.command == "seed":
        seed(args.identifier)

    elif args.command == "set-email":
        set_email(args.identifier)