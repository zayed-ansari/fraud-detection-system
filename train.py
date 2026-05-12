import pandas as pd
from xgboost import XGBClassifier

from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    roc_auc_score
)

# =========================
# LOAD DATA
# =========================

df = pd.read_csv("source/dataset.csv")

print("Shape:", df.shape)
print("\nData Types:\n", df.dtypes)

print("\nFirst 5 Rows:")
print(df.head())

print("\nFraud Distribution:")
print(df['isFraud'].value_counts())

print("\nTransaction Types:")
print(df['type'].value_counts())

print("\nMissing Values:")
print(df.isnull().sum())

print("\nDuplicate Rows:", df.duplicated().sum())

# =========================
# FEATURE ENGINEERING
# =========================

# Merchant destination flag
df['is_merchant_dest'] = (
    df['nameDest']
    .str
    .startswith('M')
    .astype(int)
)

# Safer ratio features
df['balance_to_amount_ratio'] = (
    df['oldbalanceOrg'] / (df['amount'] + 1)
)

df['dest_balance_to_amount'] = (
    df['oldbalanceDest'] / (df['amount'] + 1)
)

# Encode transaction type
df['type_encoded'] = df['type'].map({
    'PAYMENT': 0,
    'TRANSFER': 1,
    'CASH_OUT': 2,
    'DEBIT': 3,
    'CASH_IN': 4
})

# =========================
# FEATURES
# =========================

features = [
    'amount',
    'oldbalanceOrg',
    'newbalanceOrig',
    'oldbalanceDest',
    'newbalanceDest',
    'balance_to_amount_ratio',
    'dest_balance_to_amount',
    'is_merchant_dest',
    'type_encoded',
    'step'
]

X = df[features]
y = df['isFraud']

# =========================
# TRAIN TEST SPLIT
# =========================

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

# =========================
# BALANCE ONLY TRAINING SET
# =========================

train_data = pd.concat([X_train, y_train], axis=1)

fraud_train = train_data[
    train_data['isFraud'] == 1
]

clean_train = train_data[
    train_data['isFraud'] == 0
]

# Keep 10x clean samples
clean_sample = clean_train.sample(
    n=len(fraud_train) * 10,
    random_state=42
)

balanced_train = pd.concat([
    fraud_train,
    clean_sample
])

balanced_train = balanced_train.sample(
    frac=1,
    random_state=42
)

X_train_bal = balanced_train[features]
y_train_bal = balanced_train['isFraud']

print("\nBalanced Training Distribution:")
print(y_train_bal.value_counts())

print("\nOriginal Test Distribution:")
print(y_test.value_counts())

# =========================
# MODEL
# =========================

model = XGBClassifier(
    n_estimators=200,
    max_depth=6,
    learning_rate=0.1,
    subsample=0.8,
    colsample_bytree=0.8,
    scale_pos_weight=10,
    random_state=42,
    eval_metric='logloss'
)

# =========================
# TRAIN
# =========================

model.fit(X_train_bal.values, y_train_bal)

# =========================
# PREDICTIONS
# =========================

y_pred = model.predict(X_test)

y_prob = model.predict_proba(X_test)[:, 1]

# =========================
# EVALUATION
# =========================

print("\nClassification Report:\n")
print(classification_report(y_test, y_pred))

print("\nConfusion Matrix:\n")
print(confusion_matrix(y_test, y_pred))

print("\nROC AUC Score:")
print(roc_auc_score(y_test, y_prob))

# =========================
# Feature importance ranking
# =========================

importance_df = pd.DataFrame({
    'Feature': features,
    'Importance': model.feature_importances_
})

importance_df = importance_df.sort_values(
    by='Importance',
    ascending=False
)

print("\nFeature Importance:\n")
print(importance_df)



# Persist model artifacts

import joblib
joblib.dump(model, "fraud_model.joblib")

 
import json
with open("features.json", "w") as f:
    json.dump(features, f)
