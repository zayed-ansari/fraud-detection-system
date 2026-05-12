# Real-Time Fraud Detection System

A production-style fraud detection pipeline using Kafka, Spark Structured Streaming, XGBoost, Redis, MongoDB, and Flask. Detects fraudulent transactions in real time using a composite risk scoring engine combining ML with behavioral signals.

---

## Architecture
![Alt Text](source/image.png)
<break>

```
ATM Producer ──┐
               ├──► Kafka (transactions topic)
UPI Producer ──┘         │
                          ▼
               Spark Structured Streaming
                    │  XGBoost UDF
                    │  Composite Risk Score
                    │    ├─ ML score
                    │    ├─ Transaction velocity
                    │    ├─ New beneficiary check
                    │    └─ Odd hour detection
                    │
          ┌─────────┴──────────┐
          ▼                    ▼
      MongoDB              Redis (freeze)
   (store all txns)     (pending:, frozen:)
          │                    │
          └─────────┬──────────┘
                    ▼
             Flask Backend
          ┌────────┴────────┐
          ▼                 ▼
     Email Alert       Dashboard
  (HMAC signed URLs)  /dashboard
          │
          ▼
     User clicks
   Approve / Reject
          │
          ▼
    Agent fallback
  (auto-reject after
     15 min TTL)
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Stream ingestion | Apache Kafka |
| Stream processing | Apache Spark Structured Streaming |
| ML model | XGBoost (trained on PaySim1) |
| Feature store / freeze | Redis |
| Storage | MongoDB |
| API + Dashboard | Flask |
| Alert security | HMAC-SHA256 signed URLs |
| Containerization | Docker Compose |

---

## Features

- **Real-time scoring** - every transaction scored via XGBoost UDF inside Spark micro-batches
- **Composite risk engine** - ML score layered with velocity checks, new beneficiary detection, and odd-hour signals
- **Account freeze** - suspicious accounts locked in Redis with 15-minute TTL
- **Human-in-the-loop** - HMAC-signed approve/reject links sent via email
- **Agent fallback** - auto-rejects unreviewed transactions after TTL expires
- **Live dashboard** - transaction table with ML score, composite score, velocity, and status; auto-refreshes every 5 seconds
- **Two producer types** - CLI-based ATM simulator and Flask-based UPI web form

---

## Model

- Dataset: [PaySim1](https://www.kaggle.com/datasets/ealaxi/paysim1) - 6.3M synthetic mobile money transactions
- Algorithm: XGBoost with undersampling (10:1 clean:fraud ratio)
- Features: `amount`, `oldbalanceOrg`, `newbalanceOrig`, `oldbalanceDest`, `newbalanceDest`, `balance_to_amount_ratio`, `dest_balance_to_amount`, `is_merchant_dest`, `type_encoded`, `step`
- Fraud precision: **0.85** | Fraud recall: **1.00**

### Composite risk score

```
composite = ml_score
+ 0.25  if velocity > 2 (3+ txns in last hour)
+ 0.15  if new beneficiary
+ 0.35  if odd hour (1am–5am)
+ 0.35  if odd hour + amount > 50% of balance
+ 0.50  if drain ratio > 0.8
+ 0.70  if velocity > 3 and drain ratio > 0.9
capped at 1.0, threshold = 0.60
```

---

## Project Structure

```
Fraud Detection/
├── pipeline/
│   └── fraud_detection.py     # Spark streaming + scoring + Redis/Mongo sink
├── producer/
│   ├── atm_producer.py        # CLI ATM simulator
│   └── upi_producer.py        # Flask UPI web form
├── backend/
│   ├── app.py                 # Flask API + dashboard
│   ├── email_alert.py         # HMAC alert emails
│   └── agent.py               # Auto-reject fallback
├── train.py                   # XGBoost training script
├── fraud_model.joblib          # Trained model
├── features.json              # Feature order for UDF
├── dataset.csv                # PaySim1 (not committed)
├── docker-compose.yml
├── Dockerfile
└── .env
```

---

## Running Locally

### 1. Start infrastructure
```bash
docker-compose up -d
```

### 2. Start Spark pipeline
```bash
python pipeline/fraud_detection.py
```

### 3. Start Flask backend
```bash
python backend/app.py
```

### 4. Start agent fallback
```bash
python backend/agent.py
```

### 5. Run a producer
```bash
# ATM (CLI)
python producer/atm_producer.py

# UPI (web form at localhost:5001)
python producer/upi_producer.py
```

### 6. View dashboard
```
http://localhost:5000/dashboard
```

---

## Environment Variables

Create a `.env` file in the project root:

```
SECRET_KEY=your_secret_key
YOUR_EMAIL=your@gmail.com
GMAIL_APP_PASSWORD=your_16_char_app_password
```

---

## How Fraud is Detected

1. Transaction arrives via Kafka
2. Spark scores it using XGBoost UDF
3. Composite score computed using behavioral signals
4. If score ≥ 0.60 → account frozen in Redis, email alert sent
5. User clicks approve/reject → Flask verifies HMAC token → MongoDB updated → Redis cleared
6. If no response in 15 minutes → agent auto-rejects

---

## Dashboard

Live transaction monitoring at `/dashboard` showing ML score, composite score, velocity, beneficiary status, and approval state. Auto-refreshes every 5 seconds.
