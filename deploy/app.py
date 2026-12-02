from pathlib import Path
import joblib
import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent.parent
PREPROCESSOR_PATH = BASE_DIR / "outputs" / "processed" / "preprocessor.joblib"
MODEL_PATH = BASE_DIR / "outputs" / "models" / "best_model.joblib"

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


@st.cache_resource
def load_artifacts():
    """Memuat pipeline preprocessing dan model terbaik dari disk."""
    preprocessor = joblib.load(PREPROCESSOR_PATH)
    model = joblib.load(MODEL_PATH)
    return preprocessor, model


def compute_engineered_features(df_in: pd.DataFrame) -> pd.DataFrame:
    """Menghitung fitur turunan yang identik dengan 03_preprocessing.py."""
    df_out = df_in.copy()
    df_out["AvgMonthlySpend"] = df_out["TotalCharges"] / (df_out["tenure"] + 1)
    df_out["tenure_group"] = pd.cut(
        df_out["tenure"],
        bins=[-1, 12, 24, 48, 72],
        labels=["0-12_bln", "13-24_bln", "25-48_bln", "49-72_bln"],
    ).astype(str)
    df_out["TotalServices"] = (df_out[SERVICE_COLS] == "Yes").sum(axis=1)
    return df_out


def predict_churn(raw_input: dict, preprocessor, model) -> tuple[int, float]:
    """Menjalankan preprocessing + inferensi probabilitas churn."""
    df_raw = pd.DataFrame([raw_input])
    df_fe = compute_engineered_features(df_raw)
    X_arr = preprocessor.transform(df_fe)
    X_df = pd.DataFrame(X_arr, columns=preprocessor.get_feature_names_out())
    pred_class = int(model.predict(X_df)[0])
    pred_prob = float(model.predict_proba(X_df)[0, 1])
    return pred_class, pred_prob


def build_recommendations(raw_input: dict, pred_prob: float) -> list[str]:
    """Menghasilkan rekomendasi tindakan retensi berdasarkan profil pelanggan."""
    recs = []
    if raw_input["Contract"] == "Month-to-month":
        recs.append("Tawarkan insentif migrasi ke kontrak **1 tahun** atau **2 tahun** (diskon tagihan 10–15%).")
    if raw_input["InternetService"] == "Fiber optic" and raw_input["TechSupport"] == "No":
        recs.append("Berikan paket *bundling* **TechSupport** dan **OnlineSecurity** gratis selama 3 bulan pertama.")
    if raw_input["PaymentMethod"] == "Electronic check":
        recs.append("Arahkan pelanggan ke metode pembayaran otomatis (*auto-pay* kartu kredit/transfer bank) dengan promo *cashback*.")
    if raw_input["tenure"] <= 12:
        recs.append("Lakukan *proactive onboarding check-in* oleh tim layanan pelanggan karena pelanggan berada pada fase *tenure* kritis (≤ 12 bulan).")
    if pred_prob >= 0.50 and not recs:
        recs.append("Hubungi pelanggan melalui tim retensi untuk survei kepuasan dan penawaran paket loyalitas khusus.")
    if pred_prob < 0.50:
        recs.append("Pertahankan kualitas layanan saat ini dan lakukan pemantauan berkala melalui program loyalitas standar.")
    return recs


def main():
    st.set_page_config(
        page_title="Prediksi Customer Churn Telco",
        page_icon="📡",
        layout="wide",
    )

    st.title("📡 Sistem Prediksi Risiko Customer Churn Telekomunikasi")
    st.markdown(
        "Aplikasi prototipe berbasis **LogisticRegression (Tuned)** untuk memprediksi "
        "risiko pelanggan berhenti berlangganan secara *real-time*."
    )

    preprocessor, model = load_artifacts()

    with st.form("churn_form"):
        col1, col2, col3 = st.columns(3)

        with col1:
            st.subheader("1. Profil Demografi")
            gender = st.selectbox("Jenis Kelamin (`gender`)", ["Female", "Male"])
            senior_label = st.selectbox("Warga Senior (`SeniorCitizen`)", ["Tidak (0)", "Ya (1)"])
            senior_citizen = 1 if "1" in senior_label else 0
            partner = st.selectbox("Memiliki Pasangan (`Partner`)", ["Yes", "No"])
            dependents = st.selectbox("Memiliki Tanggungan (`Dependents`)", ["No", "Yes"])
            tenure = st.slider("Lama Berlangganan / Bulan (`tenure`)", min_value=0, max_value=72, value=6)

        with col2:
            st.subheader("2. Layanan yang Digunakan")
            phone_service = st.selectbox("Layanan Telepon (`PhoneService`)", ["Yes", "No"])
            multiple_lines = st.selectbox("Saluran Ganda (`MultipleLines`)", ["No", "Yes", "No phone service"])
            internet_service = st.selectbox("Layanan Internet (`InternetService`)", ["Fiber optic", "DSL", "No"])
            online_security = st.selectbox("Keamanan Daring (`OnlineSecurity`)", ["No", "Yes", "No internet service"])
            online_backup = st.selectbox("Cadangan Daring (`OnlineBackup`)", ["No", "Yes", "No internet service"])
            device_protection = st.selectbox("Proteksi Perangkat (`DeviceProtection`)", ["No", "Yes", "No internet service"])
            tech_support = st.selectbox("Dukungan Teknis (`TechSupport`)", ["No", "Yes", "No internet service"])
            streaming_tv = st.selectbox("Streaming TV (`StreamingTV`)", ["No", "Yes", "No internet service"])
            streaming_movies = st.selectbox("Streaming Film (`StreamingMovies`)", ["No", "Yes", "No internet service"])

        with col3:
            st.subheader("3. Kontrak & Tagihan")
            contract = st.selectbox("Jenis Kontrak (`Contract`)", ["Month-to-month", "One year", "Two year"])
            paperless_billing = st.selectbox("Tagihan Elektronik (`PaperlessBilling`)", ["Yes", "No"])
            payment_method = st.selectbox(
                "Metode Pembayaran (`PaymentMethod`)",
                [
                    "Electronic check",
                    "Mailed check",
                    "Bank transfer (automatic)",
                    "Credit card (automatic)",
                ],
            )
            monthly_charges = st.number_input("Tagihan Bulanan (`MonthlyCharges`)", min_value=0.0, max_value=200.0, value=75.0, step=0.5)
            total_charges = st.number_input(
                "Total Tagihan (`TotalCharges`)",
                min_value=0.0,
                max_value=15000.0,
                value=float(round(monthly_charges * max(tenure, 1), 2)),
                step=10.0,
            )

        submitted = st.form_submit_button("🔍 Prediksi Risiko Churn", use_container_width=True)

    if submitted:
        raw_input = {
            "gender": gender,
            "SeniorCitizen": senior_citizen,
            "Partner": partner,
            "Dependents": dependents,
            "tenure": tenure,
            "PhoneService": phone_service,
            "MultipleLines": multiple_lines,
            "InternetService": internet_service,
            "OnlineSecurity": online_security,
            "OnlineBackup": online_backup,
            "DeviceProtection": device_protection,
            "TechSupport": tech_support,
            "StreamingTV": streaming_tv,
            "StreamingMovies": streaming_movies,
            "Contract": contract,
            "PaperlessBilling": paperless_billing,
            "PaymentMethod": payment_method,
            "MonthlyCharges": monthly_charges,
            "TotalCharges": total_charges,
        }

        pred_class, pred_prob = predict_churn(raw_input, preprocessor, model)

        st.divider()
        res_col1, res_col2 = st.columns([1, 2])
        with res_col1:
            st.metric("Probabilitas Churn", f"{pred_prob * 100:.2f}%")
            st.progress(min(max(pred_prob, 0.0), 1.0))
            if pred_prob >= 0.50:
                st.error("⚠️ Status Prediksi: **CHURN (Risiko Tinggi)**")
            elif pred_prob >= 0.35:
                st.warning("⚡ Status Prediksi: **TIDAK CHURN (Risiko Sedang — Perlu Pantauan)**")
            else:
                st.success("✅ Status Prediksi: **TIDAK CHURN (Risiko Rendah)**")

        with res_col2:
            st.subheader("Rekomendasi Tindakan Retensi")
            for rec in build_recommendations(raw_input, pred_prob):
                st.markdown(f"- {rec}")


if __name__ == "__main__":
    main()
