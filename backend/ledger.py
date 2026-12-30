import time
import pymongo
import os 
from pymongo.errors import DuplicateKeyError

client = pymongo.MongoClient(
    os.getenv("MONGO_URI", "mongodb://localhost:27017/")
)
transactions = client['frauddb']['transactions']

transactions.create_index(
    'nameOrig',
    unique = True,
    partialFilterExpression ={
        'ledger_version': 1,
        'status': {"$in": ['pending', 'pending_review']}
    },
    name= 'one_pending_transaction'
)

transactions.create_index(
    "transaction_id",
    unique = True,
    partialFilterExpression = {"ledger_version": 1},
    name = 'unique_transaction'
)

transactions.create_index([
    ("ledger_version", 1),
    ("status", 1),
    ("deadline", 1)
])

def get_balance(account_id, initial_balance):
    result = list(transactions.aggregate([
        {
            "$match": {
                "ledger_version": 1,
                "status": "approved",
                "$or": [
                    {"nameOrig": account_id},
                    {"nameDest": account_id}
                ]
            }
        },
        {
            "$group": {
                "_id": None,
                "change": {
                    "$sum": {
                        "$cond": [
                            {"$eq": ["$nameOrig", account_id]},
                            {"$multiply": ["$amount_paise", -1]},
                            "$amount_paise"
                        ]
                    }
                }
            }
        }
    ]))
    change = result[0]['change'] if result else 0

    return (round(initial_balance * 100) + change) / 100


def start_transaction(event, initial_balance):
    record = {
        **event,
        "ledger_version": 1,
        "amount_paise": round(event['amount'] * 100),
        "status": "pending",
        "deadline": time.time() + 900
    }

    try:
        transactions.insert_one(record)

    except DuplicateKeyError:
        raise ValueError("Account already has a pending transaction")

    balance = get_balance(event['nameOrig'], initial_balance)

    if event['amount'] > balance or event['oldbalanceOrg'] != balance:
        transactions.update_one(
            {"transaction_id": event['transaction_id'],
             "ledger_version": 1,
             "status" : "pending"},
            {
                "$set": {
                    "status": "rejected"
                }
            }
        )
        raise ValueError("Balance changed or insufficient funds")