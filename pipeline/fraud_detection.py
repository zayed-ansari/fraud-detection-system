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

raw = spark.readStream.format("kafka").option("kafka.bootstrap.servers", "localhost:9092") \
    .option("subscribe", "transactions") \
    .option("startingOffsets", "latest") \
    .load()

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

redis_client = redis.Redis(host='localhost', port= 6379, db = 0)
mongo_client = pymongo.MongoClient("mongodb://localhost:27017")
mongo_col = mongo_client["frauddb"]["transactions"]

# =========================
# RISK SIGNALS
# =========================

def get_risk_signals(txn: dict, score: float) -> dict:
    name = txn["nameOrig"]
    amount = txn["amount"]
    balance = txn["oldbalanceOrg"]

    hour = datetime.fromisoformat(txn["timestamp"]).hour

    # Transaction velocity
    velocity_key = f"velocity:{name}"

    with redis_client.pipeline() as pipe:
        pipe.incr(velocity_key)
        pipe.expire(velocity_key, 3600, nx=True)
        velocity, _ = pipe.execute()

    # Beneficiary history (UPI only)
    is_new_beneficiary = False

    if txn["source"] == "UPI":
        seen = mongo_col.find_one({
            "ledger_version": LEDGER_VERSION,
            "nameOrig": name,
            "nameDest": txn["nameDest"],
            "status": "approved"
        })

        is_new_beneficiary = seen is None

    # Behavioural signals
    drain_ratio = amount / balance if balance > 0 else 0

    is_odd_hour = 1 <= hour <= 5
    rapid_activity = velocity >= 4
    near_full_drain = drain_ratio >= 0.8

    # Independent ML decision
    ml_flag = score >= ML_THRESHOLD

    # Behavioural decision
    behavioural_flag = near_full_drain and (
        rapid_activity
        or is_new_beneficiary
        or is_odd_hour
    )

    reasons = []

    if ml_flag:
        reasons.append("High ML fraud score")

    if behavioural_flag:
        reasons.append("Suspicious account-draining activity")

    return {
        "ml_score": score,
        "ml_flag": ml_flag,
        "behavioural_flag": behavioural_flag,
        "velocity": velocity,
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
            f"Review: {signals['requires_review']}"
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
    .option("checkpointLocation", "/tmp/fraud_ledger_checkpoint")
    .start()
)

query.awaitTermination()