# Runs every 60 seconds, auto-rejects transactions user ignored
import time
import json
import redis
import pymongo

redis_client = redis.Redis(host='localhost', port=6379, db=0)
mongo_client = pymongo.MongoClient("mongodb://localhost:27017/")
mongo_col = mongo_client["frauddb"]["transactions"]

# =========================
# PENDING TRANSACTION HANDLER
# =========================

AUTO_REJECT_TTL = 120 

def check_pending():
    keys = redis_client.keys("pending:*")
    for key in keys:
        key_str = key.decode()
        ttl = redis_client.ttl(key)

        if ttl < 0:
            continue 

        if ttl <= AUTO_REJECT_TTL:
            raw = redis_client.get(key)
            if not raw:
                continue

            txn = json.loads(raw)
            txn_id = txn.get("nameOrig")
            amount = txn.get("amount", 0)
            score  = txn.get("fraud_score", 0)

            print(f"[AGENT] Auto-rejecting {txn_id} | ₹{amount} | score {score:.4f} | TTL {ttl}s")

            mongo_col.update_one(
                {"nameOrig": txn_id, "status": "pending_review"},
                {"$set": {"status": "rejected", "decision_by": "agent"}}
            )

    
            redis_client.delete(key)
            redis_client.delete(f"frozen:{txn_id}")
            print(f"[AGENT] {txn_id} rejected and unfrozen")

if __name__ == "__main__":
    print("[AGENT] Running — checking every 60s")
    while True:
        check_pending()
        time.sleep(60)