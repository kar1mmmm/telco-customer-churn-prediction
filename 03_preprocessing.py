import os
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

DATA_PATH = "WA_Fn-UseC_-Telco-Customer-Churn.csv"
PROCESSED_DIR = os.path.join("outputs", "processed")

SERVICE_COLS = [
    "PhoneService",
    "MultipleLines",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
]


def add_engineered_features(df_in: pd.DataFrame) -> pd.DataFrame:
    """Menambahkan fitur turunan berbasis domain tanpa menyebabkan data leakage."""
    df_out = df_in.copy()
    # 1. Rata-rata pengeluaran bulanan efektif
    df_out["AvgMonthlySpend"] = df_out["TotalCharges"] / (df_out["tenure"] + 1)

    # 2. Pengelompokan durasi langganan (tenure_group)
    df_out["tenure_group"] = pd.cut(
        df_out["tenure"],
        bins=[-1, 12, 24, 48, 72],
        labels=["0-12_bln", "13-24_bln", "25-48_bln", "49-72_bln"],
    ).astype(str)

    # 3. Jumlah layanan aktif yang digunakan pelanggan
    df_out["TotalServices"] = (df_out[SERVICE_COLS] == "Yes").sum(axis=1)
    return df_out


def main():
    os.makedirs(PROCESSED_DIR, exist_ok=True)

    # 1. Load data mentah
    df = pd.read_csv(DATA_PATH)
    print(f"Dataset awal: {df.shape[0]} baris, {df.shape[1]} kolom")
    print(f"Jumlah baris duplikat: {df.duplicated().sum()}")

    # 2. Hapus kolom identifier customerID
    df = df.drop(columns=["customerID"])

    # 3. Konversi TotalCharges ke float & tangani 11 nilai kosong/spasi
    df["TotalCharges"] = pd.to_numeric(df["TotalCharges"], errors="coerce")
    nan_count = df["TotalCharges"].isna().sum()
    print(f"Jumlah NaN pada TotalCharges setelah konversi: {nan_count}")

    # Hapus 11 baris dengan TotalCharges NaN (semuanya merupakan pelanggan tenure=0, ~0,16% dari total data)
    df = df.dropna(subset=["TotalCharges"]).reset_index(drop=True)
    print(f"Dataset setelah pembersihan TotalCharges: {df.shape[0]} baris, {df.shape[1]} kolom")

    # 4. Pisahkan fitur (X) dan target biner (y: Yes=1, No=0)
    X = df.drop(columns=["Churn"])
    y = (df["Churn"] == "Yes").astype(int)

    print("\nDistribusi Target Setelah Pembersihan:")
    print(y.value_counts())
    print(y.value_counts(normalize=True).mul(100).round(2).astype(str) + "%")

    # 5. Data Splitting terlebih dahulu (80% Training, 20% Testing, stratified) sebelum transformasi apa pun
    X_train_raw, X_test_raw, y_train, y_test = train_test_split(
        X, y, test_size=0.20, stratify=y, random_state=42
    )
    print(f"\nUkuran Training Set : {X_train_raw.shape[0]} baris ({X_train_raw.shape[0]/len(df)*100:.2f}%)")
    print(f"Ukuran Testing Set  : {X_test_raw.shape[0]} baris ({X_test_raw.shape[0]/len(df)*100:.2f}%)")
    print(f"Proporsi Churn=1 di Train : {y_train.mean()*100:.2f}%")
    print(f"Proporsi Churn=1 di Test  : {y_test.mean()*100:.2f}%")

    # 6. Feature Engineering (dilakukan terpisah setelah split)
    X_train_fe = add_engineered_features(X_train_raw)
    X_test_fe = add_engineered_features(X_test_raw)

    numeric_features = [
        "tenure",
        "MonthlyCharges",
        "TotalCharges",
        "AvgMonthlySpend",
        "TotalServices",
    ]
    binary_passthrough = ["SeniorCitizen"]
    categorical_features = [
        c for c in X_train_fe.columns
        if c not in numeric_features and c not in binary_passthrough
    ]

    print(f"\nFitur Numerik ({len(numeric_features)}): {numeric_features}")
    print(f"Fitur Biner Passthrough ({len(binary_passthrough)}): {binary_passthrough}")
    print(f"Fitur Kategorikal ({len(categorical_features)}): {categorical_features}")

    # 7. ColumnTransformer / Pipeline (di-fit HANYA pada data Training)
    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical_transformer = OneHotEncoder(
        drop="first", handle_unknown="ignore", sparse_output=False
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, numeric_features),
            ("cat", categorical_transformer, categorical_features),
            ("bin", "passthrough", binary_passthrough),
        ]
    )

    X_train_arr = preprocessor.fit_transform(X_train_fe)
    X_test_arr = preprocessor.transform(X_test_fe)

    feature_names = preprocessor.get_feature_names_out()
    X_train_proc = pd.DataFrame(X_train_arr, columns=feature_names, index=X_train_fe.index)
    X_test_proc = pd.DataFrame(X_test_arr, columns=feature_names, index=X_test_fe.index)

    print(f"\nDimensi X_train hasil preprocessing : {X_train_proc.shape}")
    print(f"Dimensi X_test hasil preprocessing  : {X_test_proc.shape}")
    print(f"Jumlah total fitur setelah encoding : {len(feature_names)}")

    # 8. Simpan hasil preprocessing dan pipeline
    X_train_proc.to_csv(os.path.join(PROCESSED_DIR, "X_train.csv"), index=False)
    X_test_proc.to_csv(os.path.join(PROCESSED_DIR, "X_test.csv"), index=False)
    y_train.to_frame(name="Churn").to_csv(os.path.join(PROCESSED_DIR, "y_train.csv"), index=False)
    y_test.to_frame(name="Churn").to_csv(os.path.join(PROCESSED_DIR, "y_test.csv"), index=False)
    joblib.dump(preprocessor, os.path.join(PROCESSED_DIR, "preprocessor.joblib"))

    print("\nFile berhasil disimpan di:", os.path.abspath(PROCESSED_DIR))


if __name__ == "__main__":
    main()
