# =========================
# STREAM PROCESSING
# =========================

import math
import json 
import time 
import joblib
import numpy as np
import pymongo 
import redis
import sys
import os 

sys.path.append(".")
from pyspark.sql import SparkSession
from datetime import datetime
from backend.email_alert import send_fraud_alert
from pyspark.sql.functions import from_json, col, udf
from pyspark.sql.types import (
    DoubleType,
    StringType,
    StructField,
    StructType,
    IntegerType
)
spark = SparkSession.builder.appName("FraudDetector") \
.config("spark.jars.packages", "org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.8").getOrCreate()

spark.sparkContext.setLogLevel("WARN")

model = joblib.load("fraud_model.joblib")

with open("model_config.json") as f:
    config = json.load(f)

ML_THRESHOLD = config["threshold"]
LEDGER_VERSION = 1
REVIEW_TIMEOUT = 900

VELOCITY_WINDOW = 300       # 5 minutes
VELOCITY_THRESHOLD = 4
CUMULATIVE_AMOUNT = 25_000
CUMULATIVE_DRAIN = 0.50
model_broadcast = spark.sparkContext.broadcast(model)


def score_txn(
    amount,
    oldbalanceOrg,
    oldbalanceDest,
    type_str,
    is_merchant_dest
):
    type_map = {'CASH_OUT':0, 
                'TRANSFER':1}

    
    type_encoded = type_map[type_str]
    drain_ratio = (
        amount / oldbalanceOrg
        if oldbalanceOrg > 0
        else np.nan
    )
    features = np.array([[
        amount,
        oldbalanceOrg,
        oldbalanceDest,
        type_encoded,
        is_merchant_dest,
        int(oldbalanceOrg == 0),
        int(oldbalanceDest == 0),
        drain_ratio,
        int(amount > oldbalanceOrg)
    ]], dtype=np.float64)

    score = model_broadcast.value.predict_proba(
        features
    )[0][1]

    return float(score)

fraud_udf = udf(score_txn, DoubleType())

schema = StructType([
    StructField("transaction_id", StringType()),
    StructField("source", StringType()),
    StructField("type", StringType()),
    StructField("step", IntegerType()),
    StructField("amount", DoubleType()),
    StructField("nameOrig", StringType()),
    StructField("oldbalanceOrg", DoubleType()),
    StructField("newbalanceOrig", DoubleType()),
    StructField("oldbalanceDest", DoubleType()),
    StructField("newbalanceDest", DoubleType()),
    StructField("nameDest", StringType()),
    StructField("is_merchant_dest", IntegerType()),
    StructField("timestamp", StringType()),
])

raw = (
    spark.readStream
    .format("kafka")
    .option(
        "kafka.bootstrap.servers",
        os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    )
    .option("subscribe", "transactions")
    .option(
        "startingOffsets",
        os.getenv("KAFKA_STARTING_OFFSETS", "latest")
    )
    .load()
)
parsed = raw.select(
    from_json(col("value").cast("string"), schema).alias("data")
).select("data.*")


scored = parsed.withColumn(
    "fraud_score",
    fraud_udf(
        col("amount"),
        col("oldbalanceOrg"),
        col("oldbalanceDest"),
        col("type"),
        col("is_merchant_dest")
    )
)

redis_client = redis.Redis.from_url(
    os.getenv("REDIS_URL", "redis://localhost:6379/0"),
    decode_responses=True
)
mongo_client = pymongo.MongoClient(
    os.getenv("MONGO_URI", "mongodb://localhost:27017/")
)
mongo_col = mongo_client["frauddb"]["transactions"]

# =========================
# RISK SIGNALS
# =========================

def get_risk_signals(txn: dict, score: float) -> dict:
    name = txn["nameOrig"]
    amount = txn["amount"]
    balance = txn["oldbalanceOrg"]

    hour = datetime.fromisoformat(txn["timestamp"]).hour
    now = time.time()

    # Rolling transaction window
    velocity_key = f"velocity:rolling:{name}"

    member = (
        f"{txn['transaction_id']}|"
        f"{round(amount * 100)}|"
        f"{round(balance * 100)}"
    )

    with redis_client.pipeline() as pipe:

        # Remove transactions outside the window
        pipe.zremrangebyscore(
            velocity_key,
            "-inf",
            now - VELOCITY_WINDOW
        )

        # Register the current transaction
        pipe.zadd(
            velocity_key,
            {member: now},
            nx=True
        )

        # Retrieve transactions in chronological order
        pipe.zrange(velocity_key, 0, -1)

        # Clean up inactive accounts
        pipe.expire(
            velocity_key,
            VELOCITY_WINDOW + 60
        )

        _, _, members, _ = pipe.execute()

    # Calculate rolling statistics
    recent_transactions = []

    for item in members:

        if isinstance(item, bytes):
            item = item.decode("utf-8")

        txn_id, amount_paise, balance_paise = item.split("|")

        recent_transactions.append({
            "transaction_id": txn_id,
            "amount": int(amount_paise) / 100,
            "balance": int(balance_paise) / 100
        })

    velocity = len(recent_transactions)

    rolling_amount = sum(
        t["amount"] for t in recent_transactions
    )

    opening_balance = (
        recent_transactions[0]["balance"]
        if recent_transactions
        else balance
    )

    rolling_drain_ratio = (
        rolling_amount / opening_balance
        if opening_balance > 0
        else 0
    )

    # Beneficiary history
    is_new_beneficiary = False

    if txn["source"] == "UPI":

        seen = mongo_col.find_one({
            "ledger_version": LEDGER_VERSION,
            "nameOrig": name,
            "nameDest": txn["nameDest"],
            "status": "approved"
        })

        is_new_beneficiary = seen is None

    # Independent behavioural signals
    drain_ratio = amount / balance if balance > 0 else 0

    is_odd_hour = 1 <= hour <= 5

    rapid_activity = velocity >= VELOCITY_THRESHOLD

    high_cumulative_amount = (
        rolling_amount >= CUMULATIVE_AMOUNT
    )

    high_cumulative_drain = (
        rolling_drain_ratio >= CUMULATIVE_DRAIN
    )

    near_full_drain = drain_ratio >= 0.8

    # ML decision
    ml_flag = score >= ML_THRESHOLD

    # Repeated suspicious transaction activity
    burst_flag = rapid_activity and (
        high_cumulative_amount
        or high_cumulative_drain
    )

    severe_drain_flag = (
        velocity >= 2
        and rolling_drain_ratio >= 0.80
        )
    # Suspicious individual account-draining transaction
    drain_flag = near_full_drain and (
        rapid_activity
        or is_new_beneficiary
        or is_odd_hour
    )

    behavioural_flag = (
    burst_flag
    or drain_flag
    or severe_drain_flag
)

    reasons = []

    if ml_flag:
        reasons.append("High ML fraud score")

    if severe_drain_flag:
        reasons.append("Rapid cumulative account depletion")
        
    if burst_flag:
        reasons.append("Suspicious transaction burst")

        if high_cumulative_amount:
            reasons.append("High cumulative transaction amount")

        if high_cumulative_drain:
            reasons.append("High cumulative account drain")

    if drain_flag:
        reasons.append("Suspicious account-draining activity")

    return {
        "ml_score": score,
        "ml_flag": ml_flag,
        "behavioural_flag": behavioural_flag,
        "velocity": velocity,
        "rolling_amount": rolling_amount,
        "rolling_drain_ratio": rolling_drain_ratio,
        "drain_ratio": drain_ratio,
        "is_new_beneficiary": is_new_beneficiary,
        "is_odd_hour": is_odd_hour,
        "risk_reasons": reasons,
        "requires_review": ml_flag or behavioural_flag
    }

def process_batch(batch_df, batch_id):
    for row in batch_df.collect():

        txn = row.asDict()
        txn_id = txn["transaction_id"]

        # Find the existing ledger transaction
        pending_filter = {
            "transaction_id": txn_id,
            "ledger_version": LEDGER_VERSION,
            "status": "pending",
            "deadline": {"$gt": time.time()}
        }

        existing = mongo_col.find_one(pending_filter)

        if existing is None:
            print(f"Skipping missing, expired or processed transaction: {txn_id}")
            continue

        # Verify the Kafka event matches the ledger record
        if any(
            txn[field.name] != existing.get(field.name)
            for field in schema.fields
        ):
            print(f"Transaction data mismatch: {txn_id}")
            continue

        # Calculate risk signals
        ml_score = txn["fraud_score"]

        if not math.isfinite(ml_score):
            print(f"Invalid ML score: {txn_id}")
            continue

        signals = get_risk_signals(txn, ml_score)
        txn.update(signals)

        print(
            f"[{txn['source']}] "
            f"₹{txn['amount']} | "
            f"ML: {ml_score:.4f} | "
            f"Velocity: {signals['velocity']} | "
            f"Drain: {signals['drain_ratio']:.2%} | "
            f"Review: {signals['requires_review']} |"
            f"Rolling Amount: ₹{signals['rolling_amount']:.2f} | "
            f"Rolling Drain: {signals['rolling_drain_ratio']:.2%} | "
        )

        updates = {
            **signals,
            "fraud_score": ml_score,
            "screened_at": time.time()
        }

        if signals["requires_review"]:
            updates["status"] = "pending_review"
            updates["deadline"] = time.time() + REVIEW_TIMEOUT
        else:
            updates["status"] = "approved"

        # Recheck deadline and status before updating
        pending_filter["deadline"] = {"$gt": time.time()}

        result = mongo_col.update_one(
            pending_filter,
            {"$set": updates}
        )

        if result.modified_count != 1:
            print(f"Transaction already resolved or expired: {txn_id}")
            continue

        txn.update(updates)

        if signals["requires_review"]:
            print(f"FLAGGED FOR REVIEW: {txn_id}")
            print(signals["risk_reasons"])

            try:
                send_fraud_alert(txn)
            except Exception as e:
                print(f"Email failed: {e}")

        else:
            print(f"TRANSACTION APPROVED: {txn_id}")

query = (
    scored.writeStream
    .foreachBatch(process_batch)
    .option(
    "checkpointLocation",
    os.getenv("CHECKPOINT_LOCATION", "/tmp/fraud_ledger_checkpoint")
)
    .start()
)

query.awaitTermination()