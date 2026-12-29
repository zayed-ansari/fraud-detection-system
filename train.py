import pandas as pd
import numpy as np
import joblib
import json

from xgboost import XGBClassifier

from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    roc_auc_score,
    average_precision_score,
    precision_recall_curve
)

df = pd.read_csv("source/dataset.csv")

df = df[df["type"].isin([
    "CASH_OUT", "TRANSFER"
])].copy()

df.sort_values("step", inplace=True)
df.reset_index(drop=True, inplace=True)



df["is_merchant_dest"] = (
    df["nameDest"].str.startswith("M").astype(int)
)

df["type_encoded"] = df["type"].map({
    "CASH_OUT": 0,
    "TRANSFER": 1
})

df["zero_origin_balance"] = (
    df["oldbalanceOrg"] == 0
).astype(int)

df["zero_destination_balance"] = (
    df["oldbalanceDest"] == 0
).astype(int)


# Fixing the drain ratio
df["drain_ratio"] = np.divide(
    df["amount"],
    df["oldbalanceOrg"],
    out=np.full(len(df), np.nan),
    where=df["oldbalanceOrg"] > 0
)

df["insufficient_balance"] = (
    df["amount"] > df["oldbalanceOrg"]
).astype(int)


features = [
    "amount",
    "oldbalanceOrg",
    "oldbalanceDest",
    "type_encoded",
    "is_merchant_dest",
    "zero_origin_balance",
    "zero_destination_balance",
    "drain_ratio",
    "insufficient_balance"
]

# Model training
X = df[features]
y = df['isFraud']


train_end = df['step'].quantile(0.70)
val_end = df['step'].quantile(0.85)

train_mask = df['step'] <= train_end
val_mask = (
    (df['step'] > train_end) &
    (df['step'] <= val_end)
)
test_mask = df['step'] > val_end

X_train, y_train = X[train_mask], y[train_mask]
X_val, y_val = X[val_mask], y[val_mask]
X_test, y_test = X[test_mask], y[test_mask]


negative_count = (y_train == 0).sum()
positive_count = (y_train == 1).sum()

scale_pos_weight = negative_count / positive_count



model = XGBClassifier(
    objective = 'binary:logistic',
    n_estimators = 500,
    max_depth = 6,
    learning_rate = 0.05,
        subsample=0.8,
    colsample_bytree=0.8,
    scale_pos_weight=scale_pos_weight,
    reg_lambda=1.0,
    tree_method="hist",
    eval_metric="aucpr",
    early_stopping_rounds=30,
    random_state=42,
    n_jobs=-1
)

model.fit(
    X_train,
    y_train,
    eval_set = [(X_val, y_val)],
    verbose = 25
)

# Eval
y_val_prob = model.predict_proba(X_val)[:, 1]
y_val_pred = (y_val_prob >= 0.5).astype(int)

precision, recall, thresholds = precision_recall_curve(
    y_val,
    y_val_prob
)

f1_scores = np.divide(
    2 * precision[:-1] * recall[:-1],
    precision[:-1] + recall[:-1],
    out=np.zeros_like(thresholds),
    where=(precision[:-1] + recall[:-1]) != 0
)

best_idx = np.argmax(f1_scores)
best_threshold = float(thresholds[best_idx])

print("Best threshold:", best_threshold)
print("Best validation F1:", f1_scores[best_idx])

importance_df = pd.DataFrame({
    'feature': features,
    'importance': model.feature_importances_
}).sort_values('importance', ascending=False)

print(importance_df)



y_test_prob = model.predict_proba(X_test)[:, 1]

y_test_pred = (
    y_test_prob >= best_threshold
).astype(int)

print("\nTest Classification Report:")
print(classification_report(y_test, y_test_pred))

print("\nConfusion Matrix:")
print(confusion_matrix(y_test, y_test_pred))

print("\nROC-AUC:", roc_auc_score(
    y_test, y_test_prob
))

print("Average Precision:", average_precision_score(
    y_test, y_test_prob
))
