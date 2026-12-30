import time
import pymongo
import os 

mongo_client = pymongo.MongoClient(
    os.getenv("MONGO_URI", "mongodb://localhost:27017/")
)
mongo_col = mongo_client["frauddb"]["transactions"]

CHECK_INTERVAL = 10
LEDGER_VERSION = 1


def check_pending():
    now = time.time()

    result = mongo_col.update_many(
        {
            "ledger_version": LEDGER_VERSION,
            "status": {
                "$in": ["pending", "pending_review"]
            },
            "deadline": {"$lte": now}
        },
        {
            "$set": {
                "status": "rejected",
                "decision_by": "agent",
                "decision_reason": "Transaction timed out",
                "decided_at": now
            }
        }
    )

    if result.modified_count:
        print(
            f"[AGENT] Auto-rejected "
            f"{result.modified_count} expired transaction(s)"
        )


if __name__ == "__main__":
    print("[AGENT] Monitoring pending transactions")

    while True:
        try:
            check_pending()
        except pymongo.errors.PyMongoError as e:
            print(f"[AGENT] Database error: {e}")

        time.sleep(CHECK_INTERVAL)