import hmac
import hashlib
import os 
import requests
import pymongo
import redis
import time
from pymongo import MongoClient
import smtplib
import ssl

from email.message import EmailMessage
from html import escape

from dotenv import load_dotenv
load_dotenv()

SECRET_KEY=os.getenv('SECRET_KEY')
YOUR_EMAIL = os.getenv("YOUR_EMAIL")
APP_URL = os.getenv("APP_URL", "http://localhost:5000")

mongo_client = pymongo.MongoClient(
    os.getenv("MONGO_URI", "mongodb://localhost:27017/")
)
portal_users = mongo_client['frauddb']['portal_users']


def get_notification_email(account_id: str) -> str:
    user = portal_users.find_one({
        "account_id": account_id,
        "role": "customer"
    })

    if not user or not user.get("notification_email"):
        raise ValueError(
            f"No notification email configured for {account_id}"
        )

    return user["notification_email"]

def enforce_email_quota(recipient):
    day = int(time.time()) // 86400
    hour = int(time.time()) // 3600

    recipient_hash = hashlib.sha256(
        recipient.strip().lower().encode()
    ).hexdigest()

    script = """
    local total = tonumber(redis.call('GET', KEYS[1]) or '0')
    local recipient = tonumber(redis.call('GET', KEYS[2]) or '0')

    if total >= 100 or recipient >= 12 then
        return 0
    end

    redis.call('INCR', KEYS[1])
    redis.call('EXPIRE', KEYS[1], 172800)

    redis.call('INCR', KEYS[2])
    redis.call('EXPIRE', KEYS[2], 7200)

    return 1
    """

    with redis.Redis.from_url(
        os.getenv("REDIS_URL", "redis://localhost:6379/0"),
        socket_timeout=3
    ) as client:
        allowed = client.eval(
            script,
            2,
            f"userbank:email:global:{day}",
            f"userbank:email:recipient:{recipient_hash}:{hour}"
        )

    if not allowed:
        raise RuntimeError("Email delivery quota reached.")

    
def send_brevo_email(recipient: str, subject: str, html: str):
    response = requests.post(
        "https://api.brevo.com/v3/smtp/email",
        headers={
            "api-key": os.environ["BREVO_API_KEY"],
            "Content-Type": "application/json",
            "Accept": "application/json"
        },
        json={
            "sender": {
                "name": "UserBank",
                "email": YOUR_EMAIL
            },
            "to": [{"email": recipient}],
            "subject": subject,
            "htmlContent": html
        },
        timeout=15
    )

    response.raise_for_status()
    print(f"📥 Email accepted by Brevo for {recipient}")


def send_html_email(recipient: str, subject: str, html: str):
    enforce_email_quota(recipient)

    provider = os.getenv("EMAIL_PROVIDER", "brevo").lower()

    if provider == "brevo":
        return send_brevo_email(recipient, subject, html)

    if provider != "gmail":
        raise ValueError("Unsupported email provider")

    msg = EmailMessage()

    msg["Subject"] = subject
    msg["From"] = f"UserBank <{YOUR_EMAIL}>"
    msg["To"] = recipient

    msg.set_content("Please view this email in HTML format.")
    msg.add_alternative(html, subtype="html")

    with smtplib.SMTP_SSL(
        "smtp.gmail.com",
        465,
        timeout=15,
        context=ssl.create_default_context()
    ) as server:

        server.login(
            YOUR_EMAIL,
            os.environ["APP_PASSWORD"]
        )

        server.send_message(msg)

    print("Email sent successfully via Gmail")

# Generating signed action token
def generate_token(txn_id: str, action: str) -> str:
    msg = f"{txn_id}:{action}"
    return hmac.new(
        SECRET_KEY.encode(),
        msg.encode(),
        hashlib.sha256
    ).hexdigest()

# Send the fraud review email
def send_fraud_alert(txn:dict):
    txn_id = txn["transaction_id"]
    account_id = txn["nameOrig"]
    recipient = get_notification_email(account_id)
    score = txn["fraud_score"]
    amount = txn["amount"]
    source = txn["source"]
    timestamp = txn["timestamp"]

    approve_token = generate_token(txn_id, "approve")
    reject_token = generate_token(txn_id, "reject")

    approve_url = f"{APP_URL}/api/txn/decide?txn_id={txn_id}&action=approve&token={approve_token}"
    reject_url  = f"{APP_URL}/api/txn/decide?txn_id={txn_id}&action=reject&token={reject_token}"


    reasons = escape(", ".join(txn.get("risk_reasons", [])))
    html = f"""
    <h2 style="color:#c0392b">Fraud Alert</h2>
    <table style="border-collapse:collapse;width:100%">
      <tr><td><b>Source</b></td><td>{source}</td></tr>
      <tr><td><b>Amount</b></td><td>₹{amount:,.2f}</td></tr>
      <tr><td><b>Account</b></td><td>{account_id}</td></tr>
      <tr><td><b>Transaction ID</b></td><td>{txn_id}</td></tr>
      <tr><td><b>Fraud score</b></td><td>{score:.4f}</td></tr>
      <tr><td><b>Time</b></td><td>{timestamp}</td></tr>
      <tr><td><b>Reason</b></td><td>{reasons}</td></tr>
    </table>
    <br>
    <a href="{approve_url}" style="padding:10px 20px;background:#27ae60;color:white;text-decoration:none;border-radius:6px;margin-right:10px">
      APPROVE
    </a>
    <a href="{reject_url}" style="padding:10px 20px;background:#c0392b;color:white;text-decoration:none;border-radius:6px">
      REJECT
    </a>
    <p style="color:#888;font-size:12px">This alert expires in 15 minutes. No response = agent handles it.</p>
    """

    send_html_email(
        recipient=recipient,
        subject=f"Fraud Detected — ₹{amount:,.2f} {source} transaction",
        html=html
        )

