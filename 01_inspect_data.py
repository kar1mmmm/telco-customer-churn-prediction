import pandas as pd

DATA_PATH = "WA_Fn-UseC_-Telco-Customer-Churn.csv"

def main():
    df = pd.read_csv(DATA_PATH)
    print("=== DIMENSI DATASET ===")
    print(f"Jumlah Baris : {df.shape[0]}")
    print(f"Jumlah Kolom : {df.shape[1]}\n")

    print("=== TIPE DATA & NON-NULL COUNT ===")
    print(df.info())
    print()

    print("=== MISSING VALUES (NaN) ===")
    missing = df.isnull().sum()
    print(missing[missing > 0] if missing.sum() > 0 else "Tidak ada NaN eksplisit.")
    print()

    # Cek string kosong / spasi pada kolom object (misal TotalCharges)
    print("=== CEK NILAI KOSONG / SPASI PADA KOLOM OBJECT ===")
    for col in df.select_dtypes(include="object").columns:
        blank_count = (df[col].astype(str).str.strip() == "").sum()
        if blank_count > 0:
            print(f"Kolom '{col}': {blank_count} nilai kosong/spasi")
    print()

    print("=== 5 SAMPEL DATA TERATAS ===")
    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 1000)
    print(df.head(5))
    print()

    print("=== DISTRIBUSI TARGET (Churn) ===")
    print(df["Churn"].value_counts())
    print(df["Churn"].value_counts(normalize=True).mul(100).round(2).astype(str) + "%")

if __name__ == "__main__":
    main()
