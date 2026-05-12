# =========================
# STREAM PROCESSING
# =========================

from pyspark.sql import SparkSession
import pymongo 
import redis
import json 
import joblib
import sys
sys.path.append(".")
from datetime import datetime
from backend.email_alert import send_fraud_alert
from pyspark.sql.functions import from_json, col, udf
from pyspark.sql.types import FloatType, StringType, StructField, StructType, IntegerType
spark = SparkSession.builder.appName("FraudDetector") \
.config("spark.jars.packages", "org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.8").getOrCreate()

spark.sparkContext.setLogLevel("WARN")

model = joblib.load("fraud_model.joblib")

model_broadcast = spark.sparkContext.broadcast(model)

def score_txn(amount, oldbalanceOrg, newbalanceOrig,
              oldbalanceDest, newbalanceDest,
              type_str, is_merchant_dest, step):
    type_map = {'PAYMENT':0, 'TRANSFER':1, 'CASH_OUT':2, 'DEBIT':3, 'CASH_IN':4}
    type_encoded = type_map.get(type_str, 0)
    bal_to_amt = oldbalanceOrg / (amount + 1)
    dest_bal_to_amt = oldbalanceDest / (amount + 1)

    features = [[
        amount, oldbalanceOrg, newbalanceOrig,   
        oldbalanceDest, newbalanceDest,
        bal_to_amt, dest_bal_to_amt,
        is_merchant_dest, type_encoded, step
    ]]

    prob = model_broadcast.value.predict_proba(features)[0][1]
    return float(prob)

fraud_udf = udf(score_txn, FloatType())

schema = StructType([
    StructField("source", StringType()),
    StructField("type", StringType()),
    StructField("step", IntegerType()),
    StructField("amount", FloatType()),
    StructField("nameOrig", StringType()),
    StructField("oldbalanceOrg", FloatType()),
    StructField("newbalanceOrig", FloatType()),  
    StructField("oldbalanceDest", FloatType()),
    StructField("newbalanceDest", FloatType()),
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


scored = parsed.withColumn("fraud_score", fraud_udf(
    col("amount"),
    col("oldbalanceOrg"),
    col("newbalanceOrig"),   
    col("oldbalanceDest"),
    col("newbalanceDest"),    
    col("type"),
    col("is_merchant_dest"),
    col("step")
))

redis_client = redis.Redis(host='localhost', port= 6379, db = 0)
mongo_client = pymongo.MongoClient("mongodb://localhost:27017")
mongo_col = mongo_client["frauddb"]["transactions"]

# =========================
# RISK SIGNALS
# =========================

FRAUD_THRESHOLD = 0.60  
def get_risk_signals(txn: dict, score: float) -> dict:
    name = txn["nameOrig"]
    hour = datetime.now().hour
    amount = txn["amount"]
    oldbalanceOrg = txn["oldbalanceOrg"]

    # Velocity signal
    velocity_key = f"velocity:{name}"
    redis_client.incr(velocity_key)
    redis_client.expire(velocity_key, 3600)
    velocity = int(redis_client.get(velocity_key))
    
    # Beneficiary history signal
    seen = mongo_col.find_one({
        "nameOrig": name,
        "nameDest": txn["nameDest"],
        "status": "approved"
    })
    is_new_beneficiary = 0 if seen else 1
    
    # Odd-hour activity signal
    is_odd_hour = 1 if 1 <= hour <= 5 else 0
    
    # composite score
    composite = score

    drain_ratio = amount / (oldbalanceOrg + 1)

    if velocity > 2:
        composite += 0.25

    if is_new_beneficiary:
        composite += 0.15

    if is_odd_hour:
        composite += 0.35

    if is_odd_hour and amount > (oldbalanceOrg * 0.5):
        composite += 0.35  # Large odd-hour withdrawal

    if drain_ratio > 0.8:
        composite += 0.50  # Near-full account drain

    if velocity > 3 and drain_ratio > 0.9:
        composite += 0.70  # Rapid account drain pattern

    composite = min(1.0, composite)
    return {
        "composite_score": composite,
        "ml_score": score,
        "velocity": velocity,
        "is_new_beneficiary": is_new_beneficiary,
        "is_odd_hour": is_odd_hour
    }
def process_batch(batch_df, batch_id):
    rows = batch_df.collect()
    for row in rows:
        txn = row.asDict()
        ml_score = txn["fraud_score"]
        
        signals = get_risk_signals(txn, ml_score)
        composite = signals["composite_score"]
        
        print(f"[{txn['source']}] ₹{txn['amount']} | ML: {ml_score:.4f} | composite: {composite:.4f} | velocity: {signals['velocity']} | new_beneficiary: {signals['is_new_beneficiary']} | odd_hour: {signals['is_odd_hour']}")

        if composite >= FRAUD_THRESHOLD:
            redis_client.setex(f"pending:{txn['nameOrig']}", 900, json.dumps({**txn, "fraud_score": composite}))
            redis_client.setex(f"frozen:{txn['nameOrig']}", 900, "1")
            txn["status"] = "pending_review"
            print(f"FRAUD FLAGGED - {txn['nameOrig']} frozen")
            try:
                send_fraud_alert({**txn, "fraud_score": composite})
            except Exception as e:
                print(f"Email failed {e}")
        else:
            txn["status"] = "approved"

        txn["fraud_score"] = composite
        txn.update(signals)
        mongo_col.insert_one(txn)

query = scored.writeStream\
        .foreachBatch(process_batch) \
        .option("checkpointLocation", "/tmp/fraud_checkpoint") \
        .start()

query.awaitTermination()