# Telco Customer Churn Prediction

Analisis faktor pendorong dan pemodelan prediksi *customer churn* pada layanan telekomunikasi menggunakan algoritma klasifikasi *Machine Learning*, dilengkapi antarmuka web interaktif berbasis **FastAPI** dan **Streamlit**.

## Ringkasan Proyek

Tingginya tingkat berhenti berlangganan (*customer churn*) berdampak langsung pada penurunan pendapatan berulang (*recurring revenue*) perusahaan telekomunikasi. Proyek ini mengekstraksi pola historis dari **7.043 pelanggan** (21 atribut, proporsi *churn* **26,54%**) untuk mengidentifikasi faktor risiko utama serta membangun sistem pendukung keputusan bagi tim retensi pelanggan.

### Tahapan Pipeline
1. **Data Cleaning & Split Terstratifikasi** — Penghapusan pengenal unik `customerID`, pembersihan nilai kosong pada `TotalCharges` (`tenure = 0`), dan pembagian data 80:20 (*5.625 Training* & *1.407 Testing*).
2. **Feature Engineering** — Penambahan tiga fitur turunan: `AvgMonthlySpend`, `tenure_group`, dan `TotalServices`, diikuti *scaling* numerik dan *One-Hot Encoding* yang di-*fit* khusus pada data *Training*.
3. **Pemodelan & Evaluasi** — Perbandingan tiga algoritma dengan `class_weight='balanced'` melalui *5-Fold Stratified Cross-Validation* dan *hyperparameter tuning* (`GridSearchCV`).
4. **Deployment Antarmuka Web** — Integrasi pipeline `preprocessor.joblib` dan `best_model.joblib` ke dalam aplikasi web FastAPI (prediksi individu, simulasi *threshold*, & *batch CSV*) serta dashboard Streamlit.

---

## Perbandingan Kinerja Model (Data Testing)

| Model | CV ROC-AUC (5-Fold) | Accuracy | Precision | Recall | F1-Score | Test ROC-AUC |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Logistic Regression (Tuned)** | **0,8490** | 73,21% | 49,75% | **78,88%** | 61,01% | **0,8376** |
| HistGradientBoosting | 0,8384 | 74,63% | 51,55% | 75,40% | **61,24%** | 0,8307 |
| Random Forest | 0,8309 | **77,33%** | **56,21%** | 66,58% | 60,95% | 0,8215 |

> **Model Terpilih:** `LogisticRegression_Tuned` (`C=0.5`, `solver='liblinear'`) dipilih karena memberikan generalisasi **ROC-AUC** tertinggi (**0,8376**) dan **Recall** tertinggi (**78,88%**), sehingga meminimalkan risiko pelanggan *churn* yang gagal terdeteksi (*False Negative*).

### Faktor Paling Berpengaruh (Permutation Importance)
1. **Lama Berlangganan (`tenure`)** — Pelanggan pada 0–12 bulan pertama memiliki risiko *churn* paling tinggi.
2. **Rata-rata Pengeluaran Bulanan (`AvgMonthlySpend`)** — Beban biaya bulanan tinggi berkorelasi positif terhadap *churn*.
3. **Layanan Internet `Fiber optic`** — Tingkat *churn* lebih tinggi terutama bila tanpa dukungan teknis (`TechSupport`).
4. **Durasi Kontrak (`Contract`)** — Kontrak *Month-to-month* jauh lebih rentan dibanding kontrak 1 atau 2 tahun.

![Perbandingan Kurva ROC](outputs/figures/06_roc_curve_comparison.png)
![Feature Importance](outputs/figures/07_feature_importance.png)

---

## Struktur Repositori

```text
├── 01_inspect_data.py              # Eksplorasi struktur awal & kualitas dataset
├── 02_eda.py                       # Exploratory Data Analysis & visualisasi
├── 03_preprocessing.py             # Data cleaning, feature engineering, & train/test split
├── 04_modeling_evaluation.py       # Pelatihan model, tuning, evaluasi, & feature importance
├── 05_generate_docx.py             # Otomasi penyusunan laporan berbasis metrik evaluasi
├── deploy/
│   └── app.py                      # Aplikasi dashboard prediksi berbasis Streamlit
├── web_interface/
│   ├── server.py                   # Backend API & web server berbasis FastAPI
│   └── static/                     # Antarmuka frontend interaktif (HTML, CSS, JS)
├── outputs/
│   ├── figures/                    # Grafik hasil EDA & evaluasi model
│   ├── metrics/hasil_evaluasi.json # Ringkasan metrik eksperimen
│   ├── models/best_model.joblib    # Model klasifikasi terbaik tersimpan
│   └── processed/                  # Pipeline preprocessor & data hasil split
├── WA_Fn-UseC_-Telco-Customer-Churn.csv
├── Laporan_Akhir_PDS_AbdulKarimAlgazali_2511532029.pdf
└── requirements.txt
```

---

## Cara Menjalankan

### 1. Instalasi Dependensi
```bash
pip install -r requirements.txt
```

### 2. Menjalankan Ulang Pipeline Data Science *(Opsional)*
Artefak model dan hasil prapemrosesan sudah tersedia di folder `outputs/`. Jika ingin menjalankan ulang dari awal:
```bash
python 01_inspect_data.py
python 02_eda.py
python 03_preprocessing.py
python 04_modeling_evaluation.py
```

### 3. Menjalankan Antarmuka Web
**Opsi A — FastAPI Interactive Web App (Prediksi Individu, Batch CSV, & Simulasi Threshold):**
```bash
python web_interface/server.py
```
Lalu buka `http://127.0.0.1:8000` di browser.

**Opsi B — Streamlit Dashboard:**
```bash
streamlit run deploy/app.py
```

---

## Identitas Pengembang
- **Nama:** Abdul Karim Algazali
- **NIM:** 2511532029
- **Mata Kuliah:** Pengantar Data Science (PDS A)
