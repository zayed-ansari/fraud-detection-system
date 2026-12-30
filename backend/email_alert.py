import smtplib
import hmac
import hashlib
import json 
import os 
from dotenv import load_dotenv
from html import escape
load_dotenv()
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

SECRET_KEY=os.getenv('SECRET_KEY')
YOUR_EMAIL = os.getenv("YOUR_EMAIL")
APP_URL = os.getenv("APP_URL", "http://localhost:5000")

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

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Fraud Detected — ₹{amount:,.2f} {source} transaction"
    msg["From"]    = YOUR_EMAIL
    msg["To"]      = YOUR_EMAIL
    msg.attach(MIMEText(html, "html"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(YOUR_EMAIL, os.getenv('APP_PASSWORD'))
        server.sendmail(YOUR_EMAIL, YOUR_EMAIL, msg.as_string())
        print(f"📧 Alert sent to {YOUR_EMAIL}")