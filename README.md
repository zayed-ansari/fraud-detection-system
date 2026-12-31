# UserBank | Real-Time Fraud Detection System

UserBank is an end-to-end banking simulation and real-time fraud detection system built using Apache Kafka, Spark Structured Streaming, XGBoost, Redis, MongoDB, Flask, and React.

The project simulates how a banking system can process transactions, detect suspicious activity, verify transactions with customers, and handle unresolved transactions automatically.

Rather than relying solely on machine learning predictions, it combines model inference with behavioral risk analysis and a human-in-the-loop verification system.

The entire application is containerized using Docker Compose and deployed on AWS EC2.

## Live Demonstration

![UserBank Demo](source/userbank_demo.gif)

- **Website:** https://userbank-retr0.duckdns.org
- Create an account using your email address.
- Receive ₹1,00,000 in simulated funds.
- Perform UPI transfers and ATM withdrawals.
- Explore transaction screening, fraud alerts, and verification.

> This project is an educational banking simulation. No real money is involved, and it is not connected to any actual banking or payment network.

---

## Architecture

![Alt Text](source/image.png)

```text
                    Customer / Browser
                            │
                     DuckDNS + HTTPS
                            │
                      Caddy Proxy
                            │
                      React Portal
                            │
                  Flask API + Gunicorn
                            │
                 Validate Transaction
                            │
                 MongoDB Pending Ledger
                            │
                  Kafka (transactions)
                            │
               Spark Structured Streaming
                            │
                    Risk Assessment
                     ├─ XGBoost inference
                     ├─ Transaction velocity
                     ├─ Cumulative spending
                     ├─ Account drain ratio
                     ├─ Beneficiary history
                     └─ Unusual transaction hours
                            │
                  ┌─────────┴─────────┐
                  ▼                   ▼
               Approved          Pending Review
                  │                   │
                  │              Email Alert
                  │                   │
                  │          ┌────────┴────────┐
                  │          ▼                 ▼
                  │     Email Links        Portal OTP
                  │          │                 │
                  │          └────────┬────────┘
                  │                   │
                  │           Approve / Reject
                  │                   │
                  │          No response in 15 min
                  │                   │
                  │            Timeout Agent
                  │                   │
                  └─────────┬─────────┘
                            ▼
                     MongoDB Ledger
                            │
                  Customer / Admin Portal
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Tailwind CSS |
| Backend | Python, Flask |
| Application server | Gunicorn |
| Stream ingestion | Apache Kafka |
| Stream processing | Apache Spark Structured Streaming |
| Machine learning | XGBoost |
| Risk tracking and OTP management | Redis |
| Database and transaction ledger | MongoDB |
| Email notifications | Gmail SMTP / Brevo API |
| Signed transaction verification | HMAC-SHA256 |
| Containerization | Docker, Docker Compose |
| Cloud infrastructure | AWS EC2 |
| Reverse proxy and HTTPS | Caddy |
| DNS | DuckDNS |

---

## Features

### Customer Banking Portal

- Self-service account registration with email OTP verification.
- Secure login with hashed passwords.
- Automatically generated account identifiers and unique UPI IDs.
- ₹1,00,000 in virtual funds for newly registered customers.
- PIN-protected ATM withdrawal simulation.
- UPI transfers between registered customers.
- Persistent account balances.
- Transaction history and downloadable receipts.
- Notification centre and pending transaction verification.

### Real-Time Fraud Detection

- Transaction streaming using Apache Kafka.
- XGBoost inference inside Spark Structured Streaming micro-batches.
- Independent machine learning and behavioral risk evaluation.
- Rolling transaction velocity and cumulative spending analysis.
- New beneficiary detection.
- Suspicious account-draining activity detection.
- Risk reasons recorded for transactions requiring review.

### Transaction Ledger

- Transactions are persisted in MongoDB before being published to Kafka.
- Transaction amounts are stored in integer paise for ledger calculations.
- Account balances are calculated from approved transaction records.
- Pending transactions do not immediately deduct funds.
- Only one pending outgoing transaction is permitted per account.
- Transaction status checks prevent repeated settlement of already resolved transactions.

### Transaction Verification

- Fraud alerts delivered to the customer's verified email through the configured email provider.
- HMAC-SHA256 signed approval and rejection links.
- Confirmation before applying an email-based decision.
- Email OTP verification for decisions made through the banking portal.
- OTP expiration, resend cooldowns, and verification attempt limits.
- Automatic rejection of unresolved transactions after 15 minutes.

### Admin Monitoring

- Live transaction monitoring.
- Pending transaction review queue.
- ML fraud scores and behavioral risk indicators.
- Transaction decision audit.
- Decision attribution to automated screening, customer verification, validation, or timeout agent.

---

## Machine Learning Model

The fraud detection model is trained using the [PaySim1 dataset](https://www.kaggle.com/datasets/ealaxi/paysim1), which contains approximately 6.3 million synthetic mobile money transactions.

| Component | Description |
|---|---|
| Algorithm | XGBoost |
| Task | Binary fraud classification |
| Inference | Spark Python UDF |
| Model format | Joblib |
| Decision threshold | Loaded from `model_config.json` |
| Transaction types | `CASH_OUT`, `TRANSFER` |

### Model Features

The current inference pipeline uses nine features:

```text
amount
oldbalanceOrg
oldbalanceDest
type_encoded
is_merchant_dest
zero_origin_balance
zero_destination_balance
drain_ratio
insufficient_balance
```

The model returns a fraud confidence score using `predict_proba()`.

The ML score is evaluated independently alongside behavioral risk signals instead of adding manually assigned weights to the model output.

---

## Behavioral Risk Engine

Redis maintains a rolling transaction window for each account using sorted sets.

This allows the system to evaluate transaction patterns rather than assessing every transaction in isolation.

### Risk Signals

| Signal | Description |
|---|---|
| Transaction velocity | Number of outgoing transactions within a rolling window |
| Cumulative spending | Total transaction amount within the rolling window |
| Cumulative drain | Percentage of the opening balance consumed by recent transactions |
| Individual drain | Percentage of the current balance consumed by a transaction |
| New beneficiary | Whether the recipient has previously received an approved transfer from the sender |
| Odd-hour activity | Transactions occurring during unusual banking hours |

### Current Rule Configuration

```python
VELOCITY_WINDOW = 300
VELOCITY_THRESHOLD = 4
CUMULATIVE_AMOUNT = 25_000
CUMULATIVE_DRAIN = 0.50
REVIEW_TIMEOUT = 900
```

A high transaction amount alone does not necessarily indicate fraud. The system evaluates transaction frequency, cumulative spending, account depletion, beneficiary history, and transaction time together.

### Final Review Decision

```python
requires_review = ml_flag or behavioural_flag
```

If either the machine learning model or the behavioral risk engine identifies suspicious activity, the transaction is sent for customer verification.

These thresholds are configurable demonstration rules and can be improved through further evaluation and adaptive behavioral profiling.

---

## Transaction Lifecycle

```text
                    PENDING
                       │
                Fraud Screening
                       │
              ┌────────┴────────┐
              ▼                 ▼
          APPROVED       PENDING_REVIEW
                                │
                   ┌────────────┼────────────┐
                   ▼            ▼            ▼
               APPROVED     REJECTED     REJECTED
               Customer     Customer      Timeout
```

1. The customer initiates an ATM withdrawal or UPI transfer.
2. Flask validates the request and checks the available balance.
3. A pending transaction is created in MongoDB.
4. The transaction event is published to Kafka.
5. Spark consumes the event and performs ML inference.
6. Behavioral risk signals are calculated using Redis and MongoDB.
7. If no risk signals require review, the transaction is automatically approved.
8. Suspicious transactions remain pending and trigger an email alert.
9. The customer approves or rejects the transaction using email verification or the portal.
10. If the customer does not respond within 15 minutes, the timeout agent automatically rejects the transaction.

Only approved transactions affect account balances.

---

## Project Structure

```text
fraud-detection-system/
│
├── backend/
│   ├── app.py                   # Flask application and email decision routes
│   ├── portal_api.py            # Authentication, registration and banking APIs
│   ├── ledger.py                # Transaction lifecycle and balance calculations
│   ├── otp.py                   # OTP generation and verification
│   ├── email_alert.py           # Email notifications and signed action links
│   └── agent.py                 # Transaction timeout agent
│
├── pipeline/
│   └── fraud_detection.py       # Spark streaming and fraud assessment
│
├── producer/
│   ├── atm_producer.py          # Original CLI ATM simulator
│   └── upi_producer.py          # Original UPI web simulator
│
├── frontend/
│   ├── src/
│   │   ├── components/          # Reusable UI components
│   │   ├── context/             # Application state
│   │   ├── pages/               # Customer and admin pages
│   │   ├── services/            # Backend API integration
│   │   └── utils/               # Utility functions
│   ├── package.json
│   └── vite.config.ts
│
├── source/
│   └── image.png                # System architecture
│
├── train.py                     # Model training
├── fraud_model.joblib           # Trained XGBoost model
├── model_config.json            # Model configuration
├── requirements.txt
├── Dockerfile
├── Dockerfile.deploy
├── Dockerfile.deploy.dockerignore
├── docker-compose.yaml
├── docker-compose.deploy.yaml
├── DEPLOYMENT-LOCAL.md
├── .env.deploy.example
├── .gitignore
└── README.md
```

---

## Running Locally

### Prerequisites

- Docker
- Docker Compose
- Git
- Gmail account with app password or Brevo API key
- Trained model and matching model configuration
- Sufficient memory to run Kafka, Spark, MongoDB, Redis, and the web application

### 1. Clone the repository

```bash
git clone https://github.com/zayed-ansari/fraud-detection-system.git
cd fraud-detection-system
```

### 2. Configure environment variables

```bash
cp .env.deploy.example .env.deploy
```

Generate a secret key:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Update `.env.deploy` with your configuration:

```env
EMAIL_PROVIDER=gmail
YOUR_EMAIL=your_email@gmail.com
APP_PASSWORD=your_google_app_password
SECRET_KEY=your_generated_secret_key
APP_URL=http://localhost:5001
USERBANK_TZ=Asia/Kolkata
ENABLE_REGISTRATION=1
```
### Email Provider Configuration

The application supports two configurable email providers:

- Gmail SMTP (currently used in the live deployment).
- Brevo API (alternative provider).

The email provider can be selected using the `EMAIL_PROVIDER`
environment variable. 

Brevo requires `BREVO_API_KEY`, while Gmail requires `APP_PASSWORD`.

`YOUR_EMAIL` must correspond to the authenticated Gmail account or a verified Brevo sender address, depending on the selected provider.

Both providers share the same email delivery rate limits.
- 100 outgoing emails per day.
- 12 emails per recipient per hour.

Fraud alerts and OTPs are delivered to each customer's registered email address.
Never commit environment files containing credentials or secret keys.

### 3. Build the Docker image

```bash
docker compose --env-file .env.deploy \
  -f docker-compose.deploy.yaml build web
```

### 4. Start all services

```bash
docker compose --env-file .env.deploy \
  -f docker-compose.deploy.yaml up -d
```

The deployment starts:

- Kafka
- ZooKeeper
- MongoDB
- Redis
- Flask and React application
- Spark streaming pipeline
- Transaction timeout agent

### 5. Check service status

```bash
docker compose --env-file .env.deploy \
  -f docker-compose.deploy.yaml ps -a
```

View application logs:

```bash
docker compose --env-file .env.deploy \
  -f docker-compose.deploy.yaml logs -f web pipeline agent
```

Wait for the Spark pipeline to initialize before submitting transactions.

### 6. Access the application

```text
http://localhost:5001
```

Register a customer account directly through the website.

To create an administrator account:

```bash
docker compose --env-file .env.deploy \
  -f docker-compose.deploy.yaml exec web \
  python -m backend.portal_api seed admin
```

### 7. Stop the application

```bash
docker compose --env-file .env.deploy \
  -f docker-compose.deploy.yaml down
```

Docker volumes preserve transaction history and account data across application restarts.

---

## Cloud Deployment

The application is deployed on an AWS EC2 instance running Ubuntu.

| Resource | Configuration |
|---|---|
| Cloud provider | AWS |
| Compute | Amazon EC2 |
| Instance type | m7i-flex.large |
| CPU | 2 vCPUs |
| Memory | 8 GiB |
| Storage | 40 GiB |
| Region | Mumbai (ap-south-1) |
| Operating system | Ubuntu 24.04 |
| Deployment | Docker Compose |
| Reverse proxy | Caddy |
| DNS | DuckDNS |
| Protocol | HTTPS |

Caddy handles incoming HTTPS requests and forwards them to the Gunicorn application server.

Kafka, MongoDB, Redis, and other internal services communicate through the private Docker network without exposing their service ports publicly.

---

## Security

The application includes several security mechanisms intended for the demonstration environment:

- Password and PIN hashing.
- Expiring authentication sessions.
- Role-based customer and administrator access.
- Email ownership verification during registration.
- OTP-protected transaction decisions.
- HMAC-SHA256 signed email action links.
- Login, PIN, registration, and OTP rate limiting.
- Transaction ownership and status validation.
- Server-side balance verification.
- HTTPS encryption.

This remains a banking simulation and is not intended for production financial workloads.

---

## Future Improvements

- Adaptive risk scoring based on individual customer spending patterns.
- Historical behavioral profiling.
- Improved model calibration and threshold selection.
- Concept drift detection and automated retraining.
- Integration with additional transaction channels.
- Automated integration and load testing.
- Performance monitoring using Prometheus and Grafana.
- Improved transaction delivery guarantees and failure recovery.
- Distributed deployment and horizontal scaling.

---

## About the Project

This project originally started as an implementation of the data engineering concepts I learned during my internship, particularly Kafka, Spark, Redis, and real-time data processing.

It has since evolved from a basic fraud classification pipeline into a complete banking simulation with a machine learning inference pipeline, persistent transaction ledger, customer-facing banking portal, transaction verification system, and cloud deployment.

The objective is to explore how machine learning, data engineering, backend systems, and distributed infrastructure can work together to solve a practical problem.

## Author

**Zayed Ansari**

- GitHub: https://github.com/zayed-ansari
- Portfolio: https://zayed-ansari.vercel.app/