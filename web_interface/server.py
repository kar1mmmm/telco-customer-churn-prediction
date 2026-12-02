from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import train_test_split

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"
OUTPUTS_DIR = BASE_DIR / "outputs"
PREPROCESSOR_PATH = OUTPUTS_DIR / "processed" / "preprocessor.joblib"
MODEL_PATH = OUTPUTS_DIR / "models" / "best_model.joblib"
METRICS_PATH = OUTPUTS_DIR / "metrics" / "hasil_evaluasi.json"
FIGURES_DIR = OUTPUTS_DIR / "figures"
X_TEST_PATH = OUTPUTS_DIR / "processed" / "X_test.csv"
Y_TEST_PATH = OUTPUTS_DIR / "processed" / "y_test.csv"
DATASET_PATH = BASE_DIR / "WA_Fn-UseC_-Telco-Customer-Churn.csv"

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

REQUIRED_RAW_COLS = [
    "gender",
    "SeniorCitizen",
    "Partner",
    "Dependents",
    "tenure",
    "PhoneService",
    "MultipleLines",
    "InternetService",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
    "MonthlyCharges",
    "TotalCharges",
]

FEATURE_LABELS_ID = {
    "num__tenure": "Lama Berlangganan (tenure)",
    "num__MonthlyCharges": "Tagihan Bulanan",
    "num__TotalCharges": "Total Tagihan",
    "num__AvgMonthlySpend": "Rata-rata Pengeluaran/Bulan",
    "num__TotalServices": "Jumlah Layanan Aktif",
    "bin__SeniorCitizen": "Warga Senior",
    "cat__gender_Male": "Jenis Kelamin: Laki-laki",
    "cat__Partner_Yes": "Memiliki Pasangan",
    "cat__Dependents_Yes": "Memiliki Tanggungan",
    "cat__PhoneService_Yes": "Layanan Telepon: Ya",
    "cat__MultipleLines_No phone service": "Tanpa Layanan Telepon",
    "cat__MultipleLines_Yes": "Saluran Telepon Ganda",
    "cat__InternetService_Fiber optic": "Internet: Fiber Optic",
    "cat__InternetService_No": "Tanpa Layanan Internet",
    "cat__OnlineSecurity_No internet service": "Online Security: Tanpa Internet",
    "cat__OnlineSecurity_Yes": "Online Security: Aktif",
    "cat__OnlineBackup_No internet service": "Online Backup: Tanpa Internet",
    "cat__OnlineBackup_Yes": "Online Backup: Aktif",
    "cat__DeviceProtection_No internet service": "Device Protection: Tanpa Internet",
    "cat__DeviceProtection_Yes": "Device Protection: Aktif",
    "cat__TechSupport_No internet service": "Tech Support: Tanpa Internet",
    "cat__TechSupport_Yes": "Tech Support: Aktif",
    "cat__StreamingTV_No internet service": "Streaming TV: Tanpa Internet",
    "cat__StreamingTV_Yes": "Streaming TV: Aktif",
    "cat__StreamingMovies_No internet service": "Streaming Film: Tanpa Internet",
    "cat__StreamingMovies_Yes": "Streaming Film: Aktif",
    "cat__Contract_One year": "Kontrak: 1 Tahun",
    "cat__Contract_Two year": "Kontrak: 2 Tahun",
    "cat__PaperlessBilling_Yes": "Tagihan Elektronik (Paperless)",
    "cat__PaymentMethod_Credit card (automatic)": "Pembayaran: Kartu Kredit (Auto)",
    "cat__PaymentMethod_Electronic check": "Pembayaran: Electronic Check",
    "cat__PaymentMethod_Mailed check": "Pembayaran: Mailed Check",
    "cat__tenure_group_13-24_bln": "Grup Tenure: 13-24 Bulan",
    "cat__tenure_group_25-48_bln": "Grup Tenure: 25-48 Bulan",
    "cat__tenure_group_49-72_bln": "Grup Tenure: 49-72 Bulan",
}

PRESETS = [
    {
        "id": "high_risk",
        "name": "Risiko Tinggi (Fiber + Month-to-month)",
        "badge": "high",
        "description": "Pelanggan baru (3 bulan), internet Fiber Optic tanpa TechSupport/OnlineSecurity, kontrak bulanan, bayar via Electronic Check.",
        "data": {
            "gender": "Female",
            "SeniorCitizen": 1,
            "Partner": "No",
            "Dependents": "No",
            "tenure": 3,
            "PhoneService": "Yes",
            "MultipleLines": "Yes",
            "InternetService": "Fiber optic",
            "OnlineSecurity": "No",
            "OnlineBackup": "No",
            "DeviceProtection": "No",
            "TechSupport": "No",
            "StreamingTV": "Yes",
            "StreamingMovies": "Yes",
            "Contract": "Month-to-month",
            "PaperlessBilling": "Yes",
            "PaymentMethod": "Electronic check",
            "MonthlyCharges": 99.5,
            "TotalCharges": 298.5,
        },
    },
    {
        "id": "medium_risk",
        "name": "Risiko Sedang (DSL + Kontrak Bulanan)",
        "badge": "medium",
        "description": "Pelanggan 16 bulan dengan layanan DSL, memiliki OnlineBackup, kontrak bulanan, pembayaran via transfer bank otomatis.",
        "data": {
            "gender": "Male",
            "SeniorCitizen": 0,
            "Partner": "Yes",
            "Dependents": "No",
            "tenure": 16,
            "PhoneService": "Yes",
            "MultipleLines": "No",
            "InternetService": "DSL",
            "OnlineSecurity": "No",
            "OnlineBackup": "Yes",
            "DeviceProtection": "No",
            "TechSupport": "No",
            "StreamingTV": "Yes",
            "StreamingMovies": "No",
            "Contract": "Month-to-month",
            "PaperlessBilling": "Yes",
            "PaymentMethod": "Bank transfer (automatic)",
            "MonthlyCharges": 60.5,
            "TotalCharges": 968.0,
        },
    },
    {
        "id": "low_risk",
        "name": "Pelanggan Loyal (Kontrak 2 Tahun)",
        "badge": "low",
        "description": "Pelanggan lama (58 bulan), kontrak 2 tahun, layanan lengkap termasuk TechSupport & OnlineSecurity, auto-pay kartu kredit.",
        "data": {
            "gender": "Male",
            "SeniorCitizen": 0,
            "Partner": "Yes",
            "Dependents": "Yes",
            "tenure": 58,
            "PhoneService": "Yes",
            "MultipleLines": "Yes",
            "InternetService": "DSL",
            "OnlineSecurity": "Yes",
            "OnlineBackup": "Yes",
            "DeviceProtection": "Yes",
            "TechSupport": "Yes",
            "StreamingTV": "No",
            "StreamingMovies": "No",
            "Contract": "Two year",
            "PaperlessBilling": "No",
            "PaymentMethod": "Credit card (automatic)",
            "MonthlyCharges": 68.0,
            "TotalCharges": 3944.0,
        },
    },
]


class CustomerInput(BaseModel):
    gender: str = Field(..., examples=["Female"])
    SeniorCitizen: int = Field(..., ge=0, le=1)
    Partner: str = Field(..., examples=["Yes"])
    Dependents: str = Field(..., examples=["No"])
    tenure: int = Field(..., ge=0, le=120)
    PhoneService: str = Field(..., examples=["Yes"])
    MultipleLines: str = Field(..., examples=["No"])
    InternetService: str = Field(..., examples=["Fiber optic"])
    OnlineSecurity: str = Field(..., examples=["No"])
    OnlineBackup: str = Field(..., examples=["No"])
    DeviceProtection: str = Field(..., examples=["No"])
    TechSupport: str = Field(..., examples=["No"])
    StreamingTV: str = Field(..., examples=["No"])
    StreamingMovies: str = Field(..., examples=["No"])
    Contract: str = Field(..., examples=["Month-to-month"])
    PaperlessBilling: str = Field(..., examples=["Yes"])
    PaymentMethod: str = Field(..., examples=["Electronic check"])
    MonthlyCharges: float = Field(..., ge=0.0)
    TotalCharges: float = Field(..., ge=0.0)
    threshold: float = Field(default=0.50, ge=0.05, le=0.95)


class DatasetTestRequest(BaseModel):
    mode: str = Field(default="test_split", description="'test_split' or 'random_sample'")
    sample_size: int = Field(default=100, ge=10, le=2000)
    threshold: float = Field(default=0.50, ge=0.05, le=0.95)
    seed: Optional[int] = Field(default=42)


class ModelStore:
    def __init__(self) -> None:
        self.preprocessor = None
        self.model = None
        self.metrics: dict[str, Any] = {}
        self.feature_names: list[str] = []
        self.X_test: Optional[pd.DataFrame] = None
        self.y_test: Optional[np.ndarray] = None
        self.y_test_prob: Optional[np.ndarray] = None
        self.raw_df: Optional[pd.DataFrame] = None
        self.raw_test_df: Optional[pd.DataFrame] = None
        self.load()

    def load(self) -> None:
        self.preprocessor = joblib.load(PREPROCESSOR_PATH)
        self.model = joblib.load(MODEL_PATH)
        self.feature_names = list(self.preprocessor.get_feature_names_out())

        if METRICS_PATH.exists():
            with open(METRICS_PATH, "r", encoding="utf-8") as f:
                self.metrics = json.load(f)

        if X_TEST_PATH.exists() and Y_TEST_PATH.exists():
            self.X_test = pd.read_csv(X_TEST_PATH)
            self.y_test = pd.read_csv(Y_TEST_PATH)["Churn"].to_numpy(dtype=int)
            self.y_test_prob = self.model.predict_proba(self.X_test)[:, 1]

        if DATASET_PATH.exists():
            df = pd.read_csv(DATASET_PATH)
            df["TotalCharges"] = pd.to_numeric(df["TotalCharges"], errors="coerce")
            df = df.dropna(subset=["TotalCharges"]).reset_index(drop=True)
            self.raw_df = df

            y = (df["Churn"] == "Yes").astype(int)
            _, test_idx = train_test_split(
                df.index, test_size=0.20, stratify=y, random_state=42
            )
            self.raw_test_df = df.loc[test_idx].reset_index(drop=True)


def compute_engineered_features(df_in: pd.DataFrame) -> pd.DataFrame:
    df_out = df_in.copy()
    df_out["TotalCharges"] = pd.to_numeric(df_out["TotalCharges"], errors="coerce").fillna(0.0)
    df_out["MonthlyCharges"] = pd.to_numeric(df_out["MonthlyCharges"], errors="coerce").fillna(0.0)
    df_out["tenure"] = pd.to_numeric(df_out["tenure"], errors="coerce").fillna(0).astype(int)
    df_out["SeniorCitizen"] = pd.to_numeric(df_out["SeniorCitizen"], errors="coerce").fillna(0).astype(int)

    df_out["AvgMonthlySpend"] = df_out["TotalCharges"] / (df_out["tenure"] + 1)
    df_out["tenure_group"] = pd.cut(
        df_out["tenure"],
        bins=[-1, 12, 24, 48, float("inf")],
        labels=["0-12_bln", "13-24_bln", "25-48_bln", "49-72_bln"],
    ).astype(str)
    df_out["TotalServices"] = (df_out[SERVICE_COLS] == "Yes").sum(axis=1)
    return df_out


def build_recommendations(raw_input: dict[str, Any], pred_prob: float, threshold: float) -> list[dict[str, str]]:
    recs: list[dict[str, str]] = []
    if raw_input["Contract"] == "Month-to-month":
        recs.append({
            "priority": "high",
            "title": "Migrasi Kontrak Jangka Panjang",
            "detail": "Tawarkan insentif migrasi ke kontrak 1 tahun atau 2 tahun (diskon tagihan 10–15% atau bebas biaya instalasi).",
        })
    if raw_input["InternetService"] == "Fiber optic" and raw_input["TechSupport"] == "No":
        recs.append({
            "priority": "high",
            "title": "Bundling TechSupport & OnlineSecurity",
            "detail": "Berikan paket bundling TechSupport dan OnlineSecurity gratis selama 3 bulan pertama untuk pengguna Fiber Optic.",
        })
    if raw_input["PaymentMethod"] == "Electronic check":
        recs.append({
            "priority": "medium",
            "title": "Konversi ke Auto-Pay",
            "detail": "Arahkan pelanggan ke metode pembayaran otomatis (kartu kredit / transfer bank) dengan promo cashback tagihan.",
        })
    if int(raw_input["tenure"]) <= 12:
        recs.append({
            "priority": "medium",
            "title": "Proactive Onboarding Check-in",
            "detail": "Pelanggan berada pada fase tenure kritis (≤ 12 bulan). Lakukan follow-up proaktif untuk memastikan kepuasan layanan.",
        })
    if pred_prob >= threshold and not recs:
        recs.append({
            "priority": "high",
            "title": "Intervensi Tim Retensi",
            "detail": "Hubungi pelanggan melalui tim retensi untuk survei kepuasan dan penawaran paket loyalitas khusus.",
        })
    if pred_prob < threshold:
        recs.append({
            "priority": "low",
            "title": "Program Loyalitas Standar",
            "detail": "Pertahankan kualitas layanan saat ini dan lakukan pemantauan berkala melalui program loyalitas.",
        })
    return recs


def compute_local_contributions(X_df: pd.DataFrame, store: ModelStore) -> list[dict[str, Any]]:
    """Menghitung kontribusi log-odds per fitur untuk model linear (LogisticRegression)."""
    if not hasattr(store.model, "coef_"):
        return []
    coefs = store.model.coef_[0]
    row_vals = X_df.iloc[0].to_numpy(dtype=float)
    contribs = coefs * row_vals
    items = []
    for fname, val, coef, contrib in zip(store.feature_names, row_vals, coefs, contribs):
        if abs(contrib) < 1e-4:
            continue
        items.append({
            "feature": fname,
            "label": FEATURE_LABELS_ID.get(fname, fname.replace("num__", "").replace("cat__", "").replace("bin__", "")),
            "value": round(float(val), 4),
            "coef": round(float(coef), 4),
            "contribution": round(float(contrib), 4),
            "direction": "increase_churn" if contrib > 0 else "decrease_churn",
        })
    items.sort(key=lambda x: abs(x["contribution"]), reverse=True)
    return items[:10]


def evaluate_predictions(y_true: np.ndarray, y_prob: np.ndarray, threshold: float) -> dict[str, Any]:
    y_pred = (y_prob >= threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = cm.ravel()
    result: dict[str, Any] = {
        "threshold": round(float(threshold), 2),
        "total": int(len(y_true)),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "tp": int(tp),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
    }
    if len(np.unique(y_true)) == 2:
        result["roc_auc"] = round(float(roc_auc_score(y_true, y_prob)), 4)
    else:
        result["roc_auc"] = None
    return result


app = FastAPI(
    title="Telco Churn ML Model Testing Interface",
    description="Interface pengujian interaktif untuk model prediksi Customer Churn Telekomunikasi",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

store = ModelStore()

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
if FIGURES_DIR.exists():
    app.mount("/figures", StaticFiles(directory=str(FIGURES_DIR)), name="figures")


@app.get("/")
def serve_index():
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="index.html tidak ditemukan")
    return FileResponse(str(index_path))


@app.get("/api/info")
def get_info():
    figures = []
    if FIGURES_DIR.exists():
        figure_titles = {
            "01_distribusi_churn.png": "Distribusi Target Churn",
            "02_distribusi_numerik.png": "Distribusi Fitur Numerik",
            "03_churn_by_kategori.png": "Proporsi Churn per Kategori",
            "04_heatmap_korelasi.png": "Heatmap Korelasi Fitur Numerik",
            "05_confusion_matrix.png": "Confusion Matrix Model Terbaik",
            "06_roc_curve_comparison.png": "Perbandingan Kurva ROC",
            "07_feature_importance.png": "Top 10 Feature Importance",
        }
        for p in sorted(FIGURES_DIR.glob("*.png")):
            figures.append({
                "filename": p.name,
                "title": figure_titles.get(p.name, p.stem),
                "url": f"figures/{p.name}",
            })

    roc_points = []
    if store.y_test is not None and store.y_test_prob is not None:
        fpr, tpr, thresholds = roc_curve(store.y_test, store.y_test_prob)
        step = max(1, len(fpr) // 60)
        for i in range(0, len(fpr), step):
            roc_points.append({
                "fpr": round(float(fpr[i]), 4),
                "tpr": round(float(tpr[i]), 4),
                "threshold": round(float(thresholds[i]), 4) if np.isfinite(thresholds[i]) else 1.0,
            })
        if roc_points[-1]["fpr"] != 1.0 or roc_points[-1]["tpr"] != 1.0:
            roc_points.append({"fpr": 1.0, "tpr": 1.0, "threshold": 0.0})

    return {
        "project": {
            "title": "Analisis Faktor & Prediksi Customer Churn Telekomunikasi",
            "author": "Abdul Karim Algazali (2511532029)",
            "model_name": store.metrics.get("tuned_model_name", type(store.model).__name__),
            "best_candidate": store.metrics.get("best_candidate", "LogisticRegression"),
            "dataset_rows": int(len(store.raw_df)) if store.raw_df is not None else 0,
            "test_rows": int(len(store.y_test)) if store.y_test is not None else 0,
            "feature_count": len(store.feature_names),
        },
        "metrics": store.metrics,
        "presets": PRESETS,
        "figures": figures,
        "roc_curve": roc_points,
    }


@app.post("/api/predict")
def predict_single(payload: CustomerInput):
    raw_dict = payload.model_dump()
    threshold = raw_dict.pop("threshold", 0.50)

    df_raw = pd.DataFrame([raw_dict])
    df_fe = compute_engineered_features(df_raw)
    X_arr = store.preprocessor.transform(df_fe)
    X_df = pd.DataFrame(X_arr, columns=store.feature_names)

    prob = float(store.model.predict_proba(X_df)[0, 1])
    pred_class = 1 if prob >= threshold else 0

    if prob >= threshold:
        risk_level = "Tinggi"
        risk_code = "high"
    elif prob >= max(0.25, threshold - 0.15):
        risk_level = "Sedang"
        risk_code = "medium"
    else:
        risk_level = "Rendah"
        risk_code = "low"

    engineered = {
        "AvgMonthlySpend": round(float(df_fe["AvgMonthlySpend"].iloc[0]), 2),
        "tenure_group": str(df_fe["tenure_group"].iloc[0]),
        "TotalServices": int(df_fe["TotalServices"].iloc[0]),
    }

    contributions = compute_local_contributions(X_df, store)
    intercept = round(float(store.model.intercept_[0]), 4) if hasattr(store.model, "intercept_") else 0.0

    return {
        "prediction": pred_class,
        "prediction_label": "Churn" if pred_class == 1 else "Tidak Churn",
        "probability": round(prob, 4),
        "probability_pct": round(prob * 100, 2),
        "threshold": round(threshold, 2),
        "risk_level": risk_level,
        "risk_code": risk_code,
        "engineered_features": engineered,
        "intercept": intercept,
        "contributions": contributions,
        "recommendations": build_recommendations(raw_dict, prob, threshold),
    }


@app.get("/api/sample")
def get_random_sample(
    actual_churn: str = Query(default="any", pattern="^(any|Yes|No)$"),
    source: str = Query(default="test", pattern="^(test|all)$"),
):
    df = store.raw_test_df if (source == "test" and store.raw_test_df is not None) else store.raw_df
    if df is None or df.empty:
        raise HTTPException(status_code=404, detail="Dataset tidak tersedia")

    subset = df if actual_churn == "any" else df[df["Churn"] == actual_churn]
    if subset.empty:
        raise HTTPException(status_code=404, detail="Tidak ada data yang cocok")

    row = subset.sample(n=1).iloc[0]
    sample_data = {col: row[col] for col in REQUIRED_RAW_COLS}
    sample_data["SeniorCitizen"] = int(sample_data["SeniorCitizen"])
    sample_data["tenure"] = int(sample_data["tenure"])
    sample_data["MonthlyCharges"] = round(float(sample_data["MonthlyCharges"]), 2)
    sample_data["TotalCharges"] = round(float(sample_data["TotalCharges"]), 2)

    return {
        "customerID": str(row.get("customerID", "-")),
        "actual_churn": str(row.get("Churn", "-")),
        "source": "Testing Set (20%)" if source == "test" else "Full Dataset",
        "data": sample_data,
    }


def _run_batch_dataframe(df_in: pd.DataFrame, threshold: float) -> dict[str, Any]:
    missing_cols = [c for c in REQUIRED_RAW_COLS if c not in df_in.columns]
    if missing_cols:
        raise HTTPException(
            status_code=400,
            detail=f"Kolom wajib tidak lengkap di CSV: {', '.join(missing_cols)}",
        )

    df_clean = df_in.copy()
    df_clean["TotalCharges"] = pd.to_numeric(df_clean["TotalCharges"], errors="coerce")
    dropped = int(df_clean["TotalCharges"].isna().sum())
    df_clean = df_clean.dropna(subset=["TotalCharges"]).reset_index(drop=True)

    if df_clean.empty:
        raise HTTPException(status_code=400, detail="Tidak ada baris valid setelah pembersihan TotalCharges")

    df_fe = compute_engineered_features(df_clean[REQUIRED_RAW_COLS])
    X_arr = store.preprocessor.transform(df_fe)
    X_df = pd.DataFrame(X_arr, columns=store.feature_names)

    probs = store.model.predict_proba(X_df)[:, 1]
    preds = (probs >= threshold).astype(int)

    has_actual = "Churn" in df_clean.columns
    eval_metrics = None
    actual_binary = None
    if has_actual:
        raw_churn = df_clean["Churn"].astype(str).str.strip().str.lower()
        valid_mask = raw_churn.isin(["yes", "no", "1", "0", "true", "false"])
        if valid_mask.all():
            actual_binary = raw_churn.isin(["yes", "1", "true"]).astype(int).to_numpy()
            eval_metrics = evaluate_predictions(actual_binary, probs, threshold)

    rows_out = []
    for i in range(len(df_clean)):
        prob_i = float(probs[i])
        pred_i = int(preds[i])
        if prob_i >= threshold:
            risk = "Tinggi"
        elif prob_i >= max(0.25, threshold - 0.15):
            risk = "Sedang"
        else:
            risk = "Rendah"

        item: dict[str, Any] = {
            "row_index": i + 1,
            "customerID": str(df_clean["customerID"].iloc[i]) if "customerID" in df_clean.columns else f"CUST-{i+1:04d}",
            "tenure": int(df_clean["tenure"].iloc[i]),
            "Contract": str(df_clean["Contract"].iloc[i]),
            "InternetService": str(df_clean["InternetService"].iloc[i]),
            "MonthlyCharges": round(float(df_clean["MonthlyCharges"].iloc[i]), 2),
            "TotalCharges": round(float(df_clean["TotalCharges"].iloc[i]), 2),
            "probability": round(prob_i, 4),
            "probability_pct": round(prob_i * 100, 2),
            "prediction": "Churn" if pred_i == 1 else "Tidak Churn",
            "risk_level": risk,
        }
        if actual_binary is not None:
            act = int(actual_binary[i])
            item["actual"] = "Churn" if act == 1 else "Tidak Churn"
            item["is_correct"] = bool(act == pred_i)
        rows_out.append(item)

    churn_count = int(preds.sum())
    stay_count = int(len(preds) - churn_count)

    return {
        "summary": {
            "total_tested": int(len(preds)),
            "dropped_invalid_rows": dropped,
            "predicted_churn": churn_count,
            "predicted_stay": stay_count,
            "churn_rate_pct": round(churn_count / len(preds) * 100, 2),
            "avg_probability_pct": round(float(probs.mean()) * 100, 2),
            "threshold": round(threshold, 2),
        },
        "evaluation": eval_metrics,
        "rows": rows_out,
    }


@app.post("/api/predict-batch")
async def predict_batch_csv(
    file: UploadFile = File(...),
    threshold: float = Form(default=0.50),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="File harus berformat .csv")
    content = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(content))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Gagal membaca CSV: {exc}")
    return _run_batch_dataframe(df, threshold=float(threshold))


@app.post("/api/test-dataset")
def test_builtin_dataset(req: DatasetTestRequest):
    if req.mode == "test_split":
        if store.raw_test_df is None:
            raise HTTPException(status_code=404, detail="Testing dataset tidak tersedia")
        df = store.raw_test_df
        if req.sample_size < len(df):
            df = df.sample(n=req.sample_size, random_state=req.seed).reset_index(drop=True)
    else:
        if store.raw_df is None:
            raise HTTPException(status_code=404, detail="Dataset tidak tersedia")
        n = min(req.sample_size, len(store.raw_df))
        df = store.raw_df.sample(n=n, random_state=req.seed).reset_index(drop=True)
    return _run_batch_dataframe(df, threshold=req.threshold)


@app.get("/api/threshold-eval")
def evaluate_threshold(threshold: float = Query(default=0.50, ge=0.05, le=0.95)):
    if store.y_test is None or store.y_test_prob is None:
        raise HTTPException(status_code=404, detail="Data testing (X_test/y_test) tidak tersedia")
    return evaluate_predictions(store.y_test, store.y_test_prob, threshold)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
