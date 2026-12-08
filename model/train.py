import csv
import os
import pickle

import numpy as np
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

DATA_PATH = os.getenv("DATA_PATH", "data/train_and_test_titanic.csv")
MODEL_PATH = os.getenv("MODEL_PATH", "model/model.pkl")


def load_dataset(path):
    with open(path, newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        rows = [row for row in reader if row]

    feature_names = header[:-1]
    target_name = header[-1]

    values = []
    labels = []
    for row in rows:
        values.append([float(cell) if cell != "" else np.nan for cell in row[:-1]])
        labels.append(int(float(row[-1])))

    X = np.asarray(values, dtype=float)
    y = np.asarray(labels, dtype=int)

    col_mean = np.nanmean(X, axis=0)
    nan_rows, nan_cols = np.where(np.isnan(X))
    X[nan_rows, nan_cols] = col_mean[nan_cols]

    return X, y, feature_names, target_name


def main():
    X, y, feature_names, target_name = load_dataset(DATA_PATH)
    print(f"Dataset: {DATA_PATH}")
    print(f"Samples: {X.shape[0]}, features: {X.shape[1]}, target: {target_name}")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    eval_model = DecisionTreeClassifier(max_depth=3, random_state=42)
    eval_model.fit(X_train, y_train)
    train_acc = accuracy_score(y_train, eval_model.predict(X_train))
    test_acc = accuracy_score(y_test, eval_model.predict(X_test))
    print(f"Train accuracy: {train_acc:.4f}")
    print(f"Test accuracy:  {test_acc:.4f}")

    model = DecisionTreeClassifier(max_depth=3, random_state=42)
    model.fit(X, y)

    os.makedirs(os.path.dirname(MODEL_PATH) or ".", exist_ok=True)
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(model, f)

    print(f"Model trained: {MODEL_PATH}")
    print(f"n_features_in_: {model.n_features_in_}")


if __name__ == "__main__":
    main()
