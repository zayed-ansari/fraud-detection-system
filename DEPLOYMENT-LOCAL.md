# UserBank: isolated Docker deployment test

This is a local deployment configuration, not a public hosting configuration.
It uses the updated Python and React code you already verified locally.
It intentionally does not overwrite your original Dockerfile, docker-compose.yaml,
backend, frontend, trained model, or database.

## 1. Prerequisites

Extract the five files from this zip into the root of fraud-detection-system.
Check for the trained model and its matching configuration, using the same
files from your working Python pipeline:

```bash
ls -lh fraud_model.joblib model_config.json
```

Keep the local model files at the root of the project. Do not retrain anything.
Use the current requirements.txt and frontend/package-lock.json from your working
project. The Docker build downloads packages; the first Spark start also needs
network access to Maven repositories.

## 2. Isolated deployment credentials

From the project root:

```bash
grep -qxF '.env.deploy' .gitignore 2>/dev/null || printf '\n.env.deploy\n' >> .gitignore
cp -n .env.deploy.example .env.deploy
git check-ignore .env.deploy
python -c 'import secrets; print(secrets.token_hex(32))'
```

Edit .env.deploy locally (never paste secrets into chat or commit it).
Set BREVO_API_KEY and YOUR_EMAIL from your working Brevo setup and paste
the newly generated secret into SECRET_KEY. APP_URL is the local test
URL, port 5001, not the old port 5000. Keep USERBANK_TZ or change it as needed.
This file is injected at runtime and is excluded from the build context.

## 3. Build and start

You may stop your other local Python processes and development containers to
free RAM, but do not delete their volumes or checkpoints. The deployment
uses its own named volumes and publishes the web server to loopback only.

```bash
docker compose --env-file .env.deploy -f docker-compose.deploy.yaml config --quiet
docker compose --env-file .env.deploy -f docker-compose.deploy.yaml build web
docker compose --env-file .env.deploy -f docker-compose.deploy.yaml up -d --no-build
docker compose --env-file .env.deploy -f docker-compose.deploy.yaml ps -a
docker compose --env-file .env.deploy -f docker-compose.deploy.yaml logs -f web pipeline agent
```

The first build/start can take several minutes. kafka-init should exit with code
0 after creating the topic; the other services should keep running.
Wait for Spark to initialize and start consuming before testing. If the
pipeline shows errors, stop and inspect logs rather than retrying transactions.

## 4. Create accounts in the fresh deployment database

Your existing local users and balances have NOT been migrated. Seed test
accounts with new passwords/PINs in this isolated database.

```bash
docker compose --env-file .env.deploy -f docker-compose.deploy.yaml exec web python -m backend.portal_api seed zayed@okaxis
docker compose --env-file .env.deploy -f docker-compose.deploy.yaml exec web python -m backend.portal_api seed test@paytm
docker compose --env-file .env.deploy -f docker-compose.deploy.yaml exec web python -m backend.portal_api seed admin
docker compose --env-file .env.deploy -f docker-compose.deploy.yaml exec web python -m backend.portal_api set-email zayed@okaxis
```

Use an email you control for the local test. Configure a notification email
for each customer who will initiate flagged transactions.

Open http://127.0.0.1:5001 and sign in. Check that normal UPI transfers,
ATM simulation, flagged transactions, OTP approval/rejection, the signed email
confirmation page and timeout agent work. Confirm the recipient balance and
ledger status too.

## 5. Stop without losing data

```bash
docker compose --env-file .env.deploy -f docker-compose.deploy.yaml down
```

Do not add -v unless you intentionally want to delete this deployment's data.

## Scope and next steps

- All backing-service ports are internal to Compose; the API and compiled
  frontend share a single loopback port.
- Gunicorn runs the Flask app without the development debugger.
- One local Spark worker uses two logical cores and a 2 GiB driver heap.
- This is a single-node demonstration with no database authentication inside
  its private Docker network. Kafka/ZooKeeper and MongoDB versions retain
  your original project versions for compatibility, not production hardening.
- Never publish the app outside your laptop before confirming auth,
  removing legacy unauthenticated routes, handling signed-link logging and
  tracking, configuring HTTPS, using isolated demo accounts and reviewing
  abuse/rate limits. No real banking data or real financial transactions.
- Hosting on Hugging Face or an ARM VM will require a separate compatibility
  check. Compose does not automatically run as a Hugging Face Docker Space.
- The archive contains no model, dataset, account database or secret.
