FROM python:3.11-slim

WORKDIR /app
COPY . .

RUN pip install flask redis pymongo kafka-python python-dotenv xgboost scikit-learn pandas joblib

EXPOSE 5000