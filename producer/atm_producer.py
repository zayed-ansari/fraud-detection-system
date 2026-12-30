# =========================
# ATM TRANSACTION PRODUCER
# =========================

import json
import math
import sys
import redis

from pathlib import Path
from uuid import uuid4  
from datetime import datetime
from kafka import KafkaProducer


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.ledger import get_balance, start_transaction

producer = KafkaProducer(
    bootstrap_servers='localhost:9092',
    value_serializer=lambda v: json.dumps(v).encode('utf-8')
)

# Mock ATM accounts
ACCOUNTS = {
    "1234": {"pin": "0000", "balance": 170000.0, "name": "C1231006815"},
    "5678": {"pin": "1111", "balance": 50000.0,  "name": "C5678901234"},
    "9999": {"pin": "9999", "balance": 9000.0,   "name": "C9999000001"},
}

def get_account():
    card = input("Enter card number: ").strip()
    if card not in ACCOUNTS:
        print("Card not found.")
        return None, None
    pin = input("Enter PIN: ").strip()
    if ACCOUNTS[card]["pin"] != pin:
        print("Wrong PIN.")
        return None, None
    return card, ACCOUNTS[card]

def main():
    while True:
        print("\n====== Dummy ATM ======")
        card_no, account = get_account()
        if not account:
            continue

        old_balance = get_balance(
        account["name"],
        account["balance"]
                 )
        print(f"\nWelcome! Balance: ₹{old_balance:.2f}")
        print("1. Withdraw\n2. Check Balance\n3. Exit")
        choice = input("Choose: ").strip()

        if choice == "1":
            try:
                amount = float(input("Enter amount to withdraw: ₹"))
            except ValueError:
                print("Invalid amount.")
                continue

            if not math.isfinite(amount) or amount <= 0:
                print("Amount must be positive and finite.")
                continue

            if amount != round(amount, 2):
                print("Maximum two decimal places allowed.")
                continue

            if amount > old_balance:
                print("Insufficient balance.")
                continue

            event = {
                "transaction_id": str(uuid4()),
                "source": "ATM",
                "type": "CASH_OUT",
                "step": datetime.now().hour,
                "amount": amount,
                "nameOrig": account["name"],
                "oldbalanceOrg": old_balance,
                "newbalanceOrig": round(old_balance - amount, 2),
                "oldbalanceDest": 0.0,
                "newbalanceDest": 0.0,
                "nameDest": "ATM_001",
                "is_merchant_dest": 0,
                "timestamp": datetime.now().isoformat()
            }

            try:
                start_transaction(event, account["balance"])
            except ValueError as e:
                print(e)
                continue

            try:
                producer.send("transactions", event).get(timeout=10)
            except Exception as e:
                print(f"Kafka delivery failed: {e}")
                print(f"Transaction {event['transaction_id']} remains pending.")
                continue

            print(f"Transaction ID: {event['transaction_id']}")
            print(f"Withdrawal requested: ₹{amount:.2f}")
            print("Awaiting fraud decision.")
        elif choice == "2":
            balance = get_balance(
                account['name'],
                account['balance']
            )
            print(f"Balance: ₹{balance:.2f}")
            
        elif choice == "3":
            print("Goodbye!")
            break 
if __name__ == "__main__":
    main()