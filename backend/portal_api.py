"""Local UserBank simulation API; register portal on the existing Flask app."""
import argparse
import hashlib
import json
import math
import os
import re
from pymongo.errors import DuplicateKeyError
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

def get_account_details(account_id):
    # Preserve existing demo accounts
    if account_id in ACCOUNTS:
        return ACCOUNTS[account_id]

    # Look up newly registered customers
    user = users.find_one({
        "account_id": account_id,
        "role": "customer"
    })

    if not user:
        return None

    return (
        user["initial_balance_paise"] / 100,
        user["upi_vpa"],
        user["name"]
    )


def get_initial_balance(account_id):
    account = get_account_details(account_id)

    if account is None:
        raise ValueError("Account not found.")

    return account[0]


def get_upi_id(account_id):
    account = get_account_details(account_id)
    return account[1] if account else ""


def resolve_vpa(vpa):
    vpa = vpa.strip().lower()

    if vpa in VPA:
        return VPA[vpa]

    user = users.find_one({
        "upi_vpa": vpa,
        "role": "customer"
    })

    return user["account_id"] if user else None

def failure(message, status=400):
    return jsonify(error=message), status


def body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()
INITIAL_BALANCE_PAISE = 10_000_000


def registration_enabled():
    return os.getenv("ENABLE_REGISTRATION", "0") == "1"


def normalize_email(value):
    if not isinstance(value, str):
        return None

    email = value.strip().lower()

    if len(email) > 150:
        return None

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return None

    return email


def registration_limit(key, maximum, seconds):
    window = int(time.time()) // seconds

    record = attempts.find_one_and_update(
        {"_id": token_hash(f"registration:{key}:{window}")},
        {
            "$inc": {"count": 1},
            "$setOnInsert": {
                "expires_at": datetime.now(timezone.utc)
                + timedelta(seconds=seconds * 2)
            }
        },
        upsert=True,
        return_document=ReturnDocument.AFTER
    )

    return record["count"] <= maximum

def profile(user):
    account = user.get("account_id", "")
    return {"id": str(user["_id"]), "name": user["name"],
            "initials": "".join(x[0].upper() for x in user["name"].split()[:2]),
            "email": user["login"], "role": user["role"],
            "accountLabel": account or "Risk analyst", "accountNumberMasked": account,
           "upiVpa": get_upi_id(account), "title": "Risk analyst" if user["role"] == "admin" else "Customer"}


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

@portal.post("/auth/register/otp")
def registration_otp():
    if not registration_enabled():
        return failure("Registration is disabled.", 403)

    email = normalize_email(body().get("email"))

    if not email:
        return failure("Invalid email address.")

    if not registration_limit(
        f"request-ip:{request.remote_addr}", 10, 3600
    ):
        return failure("Too many requests.", 429)

    if not registration_limit(
        f"request-email:{email}", 3, 3600
    ):
        return failure("OTP request limit exceeded.", 429)

    message = "If registration is available, a verification code will be sent."

    if users.find_one({"login": email}):
        return jsonify(message=message)

    try:
        code, ttl = issue_otp(
            "registration",
            token_hash(email),
            "Register",
            300
        )

        if not registration_limit("global-email", 30, 86400):
            return failure("Daily registration email limit reached.", 429)

        send_html_email(
            recipient=email,
            subject="UserBank — Account Verification",
            html=f"""
                <h2>Welcome to UserBank</h2>
                <p>Your registration verification code is:</p>
                <h1>{code}</h1>
                <p>This code expires in 5 minutes.</p>
                <p>UserBank is a banking simulation.
                No real money is involved.</p>
            """
        )

    except OTPError as e:
        return failure(str(e), 429)

    except Exception:
        current_app.logger.exception("Registration OTP failed")
        return failure("Unable to send verification code.", 503)

    return jsonify(message=message, expires_in=ttl)

@portal.post("/auth/register")
def register():
    if not registration_enabled():
        return failure("Registration is disabled.", 403)

    data = body()

    email = normalize_email(data.get("email"))
    name = data.get("name")
    password = data.get("password")
    pin = data.get("pin")
    code = data.get("otp")

    if not email:
        return failure("Invalid email address.")

    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
        return failure("Invalid name.")

    if not isinstance(password, str) or not 10 <= len(password) <= 256:
        return failure("Password must contain at least 10 characters.")

    if (
        not isinstance(pin, str)
        or len(pin) != 4
        or not pin.isascii()
        or not pin.isdigit()
    ):
        return failure("PIN must contain four digits.")

    if (
        not isinstance(code, str)
        or len(code) != 6
        or not code.isascii()
        or not code.isdigit()
    ):
        return failure("Invalid verification code.")

    if not registration_limit(
        f"verify-ip:{request.remote_addr}", 20, 3600
    ):
        return failure("Too many verification attempts.", 429)

    if not registration_limit(
        f"verify-email:{email}", 10, 3600
    ):
        return failure("Too many verification attempts.", 429)

    try:
        users.create_index("login", unique=True)
        users.create_index("account_id", unique=True, sparse=True)
        users.create_index("upi_vpa", unique=True, sparse=True)

        verified = verify_otp(
            "registration",
            token_hash(email),
            "Register",
            code
        )

        if not verified:
            return failure("Incorrect or expired OTP.", 403)

        account_id = f"C{secrets.randbelow(10**12):012d}"
        upi_vpa = f"user{account_id[1:]}@userbank"

        user = {
            "login": email,
            "name": name.strip(),
            "role": "customer",
            "account_id": account_id,
            "upi_vpa": upi_vpa,
            "password_hash": generate_password_hash(password),
            "pin_hash": generate_password_hash(pin),
            "notification_email": email,
            "email_verified": True,
            "initial_balance_paise": INITIAL_BALANCE_PAISE,
            "created_at": datetime.now(timezone.utc)
        }

        users.insert_one(user)

    except DuplicateKeyError:
        return failure(
            "Account already exists or identifier unavailable.",
            409
        )

    except Exception:
        current_app.logger.exception("Registration failed")
        return failure("Unable to create account.", 503)

    return jsonify(
        message="Account created successfully.",
        upiVpa=upi_vpa
    ), 201

@portal.post("/auth/login")
def login():
    data = body()
    login_id, password = data.get("email"), data.get("password")
    if not isinstance(login_id, str) or not isinstance(password, str) or len(login_id) > 150 or len(password) > 256:
        return failure("Invalid credentials.", 401)
    login_id = login_id.strip().lower()
    if not registration_limit(
        f"login-account:{login_id}", 15, 300
    ):
        return failure("Too many login attempts.", 429)

    if not registration_limit(
        f"login-ip:{request.remote_addr}", 60, 300
    ):
        return failure("Too many login attempts.", 429)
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
        "counterparty": label(other), "identifier": get_upi_id(other) or other,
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
        balance = get_balance(account, get_initial_balance(account))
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
    if not registration_limit(
    f"transactions-account:{sender}", 20, 3600
):
        return failure("Hourly transaction limit reached.", 429)

    if not registration_limit(
        "transactions-global", 120, 3600
    ):
        return failure("System transaction limit reached.", 429)
    try:
        amount = parse_amount(data.get("amount"))
        old = get_balance(sender, get_initial_balance(sender))
        if amount > old:
            return failure("Insufficient balance.")
        dest_balance = get_balance(destination, get_initial_balance(destination)) if source == "UPI" else 0.0
        now = datetime.now()
        event = {"transaction_id": str(uuid4()), "source": source,
                 "type": "TRANSFER" if source == "UPI" else "CASH_OUT", "step": now.hour,
                 "amount": amount, "nameOrig": sender, "oldbalanceOrg": old,
                 "newbalanceOrig": round(old - amount, 2), "nameDest": destination,
                 "oldbalanceDest": dest_balance,
                 "newbalanceDest": round(dest_balance + amount, 2) if source == "UPI" else 0.0,
                 "is_merchant_dest": 0, "timestamp": now.isoformat(),
                 "note": str(data.get("note") or "")[:200]}
        start_transaction(event, get_initial_balance(sender))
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
    destination = resolve_vpa(request.args.get("vpa", ""))
    if not destination or destination == g.portal_user["account_id"]:
        return failure("Recipient not found or is your own account.", 404)
    return jsonify(name=label(destination))


@portal.post("/transfers/upi")
@authenticated("customer")
def upi():
    data = body()
    vpa = data.get("vpa")
    destination = resolve_vpa(vpa) if isinstance(vpa, str) else None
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