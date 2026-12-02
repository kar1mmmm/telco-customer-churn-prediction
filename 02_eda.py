import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

DATA_PATH = "WA_Fn-UseC_-Telco-Customer-Churn.csv"
FIG_DIR = os.path.join("outputs", "figures")


def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    sns.set_theme(style="whitegrid", palette="Set2")

    df = pd.read_csv(DATA_PATH)
    # Konversi TotalCharges ke numerik sementara untuk EDA (tidak mengubah file CSV asli)
    df["TotalCharges"] = pd.to_numeric(df["TotalCharges"], errors="coerce")
    print(f"Jumlah NaN pada TotalCharges setelah konversi numerik: {df['TotalCharges'].isna().sum()}")

    num_cols = ["tenure", "MonthlyCharges", "TotalCharges"]

    print("\n=== 1. STATISTIK DESKRIPTIF FITUR NUMERIK (KESELURUHAN) ===")
    print(df[num_cols].describe().round(2))

    print("\n=== STATISTIK DESKRIPTIF BERDASARKAN STATUS CHURN ===")
    for col in num_cols:
        print(f"\n-- {col} --")
        print(df.groupby("Churn")[col].agg(["count", "mean", "median", "std", "min", "max"]).round(2))

    print("\n=== PROPORSI CHURN PADA FITUR KATEGORIKAL UTAMA ===")
    cat_cols = ["Contract", "InternetService", "PaymentMethod", "TechSupport", "OnlineSecurity", "PaperlessBilling", "SeniorCitizen"]
    for col in cat_cols:
        ct = pd.crosstab(df[col], df["Churn"])
        ct_pct = pd.crosstab(df[col], df["Churn"], normalize="index").mul(100).round(2)
        summary = pd.concat([ct, ct_pct.add_suffix(" (%)")], axis=1)
        print(f"\n-- {col} --")
        print(summary)

    print("\n=== 2. DETEKSI OUTLIER (METODE IQR) ===")
    for col in num_cols:
        s = df[col].dropna()
        q1 = s.quantile(0.25)
        q3 = s.quantile(0.75)
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        outliers = s[(s < lower) | (s > upper)]
        print(f"{col}: Q1={q1:.2f}, Q3={q3:.2f}, IQR={iqr:.2f}, Batas=[{lower:.2f}, {upper:.2f}], Jumlah Outlier={len(outliers)}")

    print("\n=== 3. MATRIKS KORELASI FITUR NUMERIK & TARGET ===")
    df_corr = df[num_cols + ["SeniorCitizen"]].copy()
    df_corr["Churn_Binary"] = (df["Churn"] == "Yes").astype(int)
    corr_matrix = df_corr.corr().round(4)
    print(corr_matrix)

    # --- GRAFIK 1: Distribusi Kelas Target Churn ---
    fig, ax = plt.subplots(figsize=(7, 5))
    counts = df["Churn"].value_counts()
    colors = ["#4C72B0", "#DD8452"]
    bars = ax.bar(counts.index, counts.values, color=colors, width=0.5)
    total = len(df)
    for bar in bars:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h + 80, f"{h:,}\n({h/total*100:.2f}%)",
                ha="center", va="bottom", fontsize=10, fontweight="bold")
    ax.set_title("Distribusi Kelas Target (Churn)", fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel("Status Churn", fontsize=11)
    ax.set_ylabel("Jumlah Pelanggan", fontsize=11)
    ax.set_ylim(0, counts.max() * 1.18)
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "01_distribusi_churn.png"), dpi=300)
    plt.close()

    # --- GRAFIK 2: Distribusi Numerik (Boxplot & Histogram) berdasarkan Churn ---
    fig, axes = plt.subplots(2, 3, figsize=(15, 9))
    for idx, col in enumerate(num_cols):
        sns.histplot(data=df, x=col, hue="Churn", kde=True, bins=30, ax=axes[0, idx],
                     palette={"No": "#4C72B0", "Yes": "#DD8452"}, element="step")
        axes[0, idx].set_title(f"Distribusi {col}", fontsize=11, fontweight="bold")
        axes[0, idx].set_xlabel(col)
        axes[0, idx].set_ylabel("Frekuensi")

        sns.boxplot(data=df, x="Churn", y=col, hue="Churn", legend=False, ax=axes[1, idx],
                    palette={"No": "#4C72B0", "Yes": "#DD8452"})
        axes[1, idx].set_title(f"Boxplot {col} vs Churn", fontsize=11, fontweight="bold")
        axes[1, idx].set_xlabel("Status Churn")
        axes[1, idx].set_ylabel(col)

    fig.suptitle("Distribusi Fitur Numerik Berdasarkan Status Churn", fontsize=14, fontweight="bold", y=1.01)
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "02_distribusi_numerik.png"), dpi=300, bbox_inches="tight")
    plt.close()

    # --- GRAFIK 3: Perbandingan Tingkat Churn berdasarkan Contract dan InternetService ---
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    for ax, col in zip(axes, ["Contract", "InternetService"]):
        pct = pd.crosstab(df[col], df["Churn"], normalize="index").mul(100)
        pct[["No", "Yes"]].plot(kind="bar", stacked=True, ax=ax, color=["#4C72B0", "#DD8452"], edgecolor="white")
        ax.set_title(f"Proporsi Churn Berdasarkan {col}", fontsize=12, fontweight="bold")
        ax.set_xlabel(col, fontsize=10)
        ax.set_ylabel("Persentase (%)", fontsize=10)
        ax.tick_params(axis="x", rotation=15)
        ax.legend(title="Churn", loc="upper right")
        for container in ax.containers:
            ax.bar_label(container, fmt="%.1f%%", label_type="center", color="white", fontweight="bold", fontsize=9)

    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "03_churn_by_kategori.png"), dpi=300)
    plt.close()

    # --- GRAFIK 4: Heatmap Korelasi Fitur Numerik ---
    fig, ax = plt.subplots(figsize=(7, 5.5))
    sns.heatmap(corr_matrix, annot=True, fmt=".3f", cmap="coolwarm", center=0, square=True,
                linewidths=0.5, ax=ax, vmin=-1, vmax=1)
    ax.set_title("Heatmap Korelasi Fitur Numerik dan Target Churn", fontsize=12, fontweight="bold", pad=12)
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "04_heatmap_korelasi.png"), dpi=300)
    plt.close()

    print("\nSemua grafik berhasil disimpan di:", os.path.abspath(FIG_DIR))


if __name__ == "__main__":
    main()
