import json
from pathlib import Path
import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

TEMPLATE_PATH = Path("Template Laporan Individu Data Science.docx")
OUTPUT_PATH = Path("Laporan_Akhir_DS_Abdul_Karim_Algazali_2511532029.docx")
METRICS_PATH = Path("outputs/metrics/hasil_evaluasi.json")
FIG_DIR = Path("outputs/figures")


def set_paragraph_text_preserve_format(paragraph, new_text: str):
    """Mengganti teks paragraf dengan mempertahankan format run pertama jika ada."""
    if paragraph.runs:
        first_run = paragraph.runs[0]
        font_name = first_run.font.name
        font_size = first_run.font.size
        bold = first_run.bold
        italic = first_run.italic
        color = first_run.font.color.rgb if first_run.font.color else None
        for r in paragraph.runs[1:]:
            r.text = ""
        first_run.text = new_text
        first_run.font.name = font_name
        first_run.font.size = font_size
        first_run.bold = bold
        first_run.italic = italic
        if color:
            first_run.font.color.rgb = color
    else:
        paragraph.text = new_text


def set_cell_text(cell, text: str, bold: bool = False):
    """Mengisi sel tabel dengan mempertahankan ukuran dan jenis font bawaan."""
    p = cell.paragraphs[0]
    font_name = None
    font_size = Pt(10)
    if p.runs:
        font_name = p.runs[0].font.name
        if p.runs[0].font.size:
            font_size = p.runs[0].font.size
        for r in p.runs[1:]:
            r.text = ""
        run = p.runs[0]
        run.text = text
    else:
        p.text = ""
        run = p.add_run(text)
    if font_name:
        run.font.name = font_name
    run.font.size = font_size
    run.bold = bold


def delete_paragraph(paragraph):
    """Menghapus paragraf dari struktur XML dokumen."""
    p_elem = paragraph._element
    p_parent = p_elem.getparent()
    if p_parent is not None:
        p_parent.remove(p_elem)


def set_table_borders(table):
    """Menambahkan garis batas tipis pada tabel baru agar rapi."""
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for border_name in ["top", "left", "bottom", "right", "insideH", "insideV"]:
        border = OxmlElement(f"w:{border_name}")
        border.set(qn("w:val"), "single")
        border.set(qn("w:sz"), "4")
        border.set(qn("w:space"), "0")
        border.set(qn("w:color"), "BFBFBF")
        borders.append(border)
    tblPr.append(borders)


def insert_styled_table_before(anchor_paragraph, headers: list[str], rows: list[list[str]]):
    """Membuat tabel baru dan menyisipkannya tepat sebelum anchor_paragraph."""
    doc = anchor_paragraph._parent
    # Dapatkan Document root melalui parent chain
    root_doc = doc
    while hasattr(root_doc, "_parent") and root_doc._parent is not None:
        root_doc = root_doc._parent
    tbl = root_doc.add_table(rows=1 + len(rows), cols=len(headers))
    set_table_borders(tbl)

    for c_idx, h in enumerate(headers):
        set_cell_text(tbl.rows[0].cells[c_idx], h, bold=True)
        shading = OxmlElement("w:shd")
        shading.set(qn("w:fill"), "E9EFF7")
        tbl.rows[0].cells[c_idx]._tc.get_or_add_tcPr().append(shading)

    for r_idx, row_vals in enumerate(rows, start=1):
        for c_idx, val in enumerate(row_vals):
            set_cell_text(tbl.rows[r_idx].cells[c_idx], val, bold=(c_idx == 0))

    anchor_paragraph._p.addprevious(tbl._tbl)
    spacer = anchor_paragraph.insert_paragraph_before("")
    spacer.paragraph_format.space_after = Pt(4)
    return tbl


def insert_paragraphs_before(anchor_paragraph, texts: list[str], space_after: int = 6):
    """Menyisipkan daftar paragraf teks sebelum anchor_paragraph."""
    for t in texts:
        p = anchor_paragraph.insert_paragraph_before(t)
        p.paragraph_format.space_after = Pt(space_after)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY


def insert_bullets_before(anchor_paragraph, items: list[tuple[str, str]]):
    """Menyisipkan daftar poin berlabel tebal sebelum anchor_paragraph."""
    for label, body in items:
        p = anchor_paragraph.insert_paragraph_before(style="List Bullet")
        r_bold = p.add_run(label)
        r_bold.bold = True
        p.add_run(body)
        p.paragraph_format.space_after = Pt(4)


def insert_figure_before(anchor_paragraph, img_path: Path, caption: str, width_in: float = 5.6):
    """Menyisipkan gambar terpusat dan keterangan gambar sebelum anchor_paragraph."""
    if not img_path.exists():
        raise FileNotFoundError(f"Gambar tidak ditemukan: {img_path}")
    p_img = anchor_paragraph.insert_paragraph_before()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.add_run().add_picture(str(img_path), width=Inches(width_in))

    p_cap = anchor_paragraph.insert_paragraph_before()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_after = Pt(8)
    r_cap = p_cap.add_run(caption)
    r_cap.italic = True
    r_cap.font.size = Pt(9.5)
    r_cap.font.color.rgb = RGBColor(0x44, 0x44, 0x44)


def find_paragraph_by_prefix(doc, prefix: str):
    for p in doc.paragraphs:
        if p.text.strip().startswith(prefix):
            return p
    raise ValueError(f"Paragraf dengan awalan '{prefix}' tidak ditemukan.")


def clear_section_placeholders(doc, start_prefix: str, end_prefix: str):
    """Menghapus instruksi template dan baris titik-titik di antara dua heading."""
    in_section = False
    to_delete = []
    for p in doc.paragraphs:
        txt = p.text.strip()
        if txt.startswith(start_prefix):
            in_section = True
            continue
        if in_section and txt.startswith(end_prefix):
            break
        if in_section:
            if (
                txt.startswith("....")
                or txt.startswith("1. ....")
                or txt.startswith("2. ....")
                or txt.startswith("3. ....")
                or txt.startswith("4. ....")
                or txt.startswith("5. ....")
                or txt.startswith("Tuliskan ")
                or txt.startswith("Jelaskan ")
                or txt.startswith("Sajikan ")
                or txt.startswith("Pilih metrik ")
                or txt.startswith("Sertakan ")
                or txt.startswith("Interpretasikan ")
                or txt.startswith("Identifikasi ")
                or txt.startswith("Jawab tujuan ")
                or txt.startswith("Gunakan gaya sitasi ")
                or txt == "Ringkasan:"
                or txt == "Kata kunci (3–5 kata):"
            ):
                to_delete.append(p)
    for p in to_delete:
        delete_paragraph(p)


def main():
    with open(METRICS_PATH, "r", encoding="utf-8") as f:
        metrics = json.load(f)

    doc = docx.Document(str(TEMPLATE_PATH))
    orig_tables = list(doc.tables)

    # =========================================================
    # 1. HALAMAN SAMPUL (P009 - P011)
    # =========================================================
    set_paragraph_text_preserve_format(find_paragraph_by_prefix(doc, "Nama:"), "Nama: Abdul Karim Algazali")
    set_paragraph_text_preserve_format(find_paragraph_by_prefix(doc, "NIM:"), "NIM: 2511532029")
    set_paragraph_text_preserve_format(find_paragraph_by_prefix(doc, "Kelas:"), "Kelas: A")

    # =========================================================
    # 2. TABEL IDENTITAS MAHASISWA DAN DATASET (Table 3)
    # =========================================================
    t3_data = [
        ("Nama", "Abdul Karim Algazali"),
        ("NIM", "2511532029"),
        ("Kelas", "A"),
        ("Judul proyek", "Analisis Faktor dan Prediksi Customer Churn pada Layanan Telekomunikasi Menggunakan Algoritma Klasifikasi Machine Learning"),
        ("Tema/bidang", "Customer Churn Prediction / Telekomunikasi"),
        ("Nama dataset", "Telco Customer Churn (WA_Fn-UseC_-Telco-Customer-Churn.csv)"),
        ("Platform/sumber dataset", "Kaggle"),
        ("URL dataset", "https://www.kaggle.com/datasets/blastchar/telco-customer-churn"),
        ("Pemilik/penerbit dataset", "BlastChar (IBM Sample Data Sets)"),
        ("Lisensi/ketentuan penggunaan", "Data files © Original Authors / IBM Sample Data License (Public Use for Educational & Analytical Purposes)"),
        ("Tanggal akses", "2026-11-28"),
    ]
    t3 = orig_tables[3]
    for idx, (k, v) in enumerate(t3_data, start=1):
        set_cell_text(t3.rows[idx].cells[0], k, bold=True)
        set_cell_text(t3.rows[idx].cells[1], v)

    # =========================================================
    # 3. RINGKASAN EKSEKUTIF
    # =========================================================
    clear_section_placeholders(doc, "RINGKASAN EKSEKUTIF", "BAB I. PENDAHULUAN")
    p_bab1 = find_paragraph_by_prefix(doc, "BAB I. PENDAHULUAN")
    insert_paragraphs_before(p_bab1, [
        "Industri telekomunikasi menghadapi tantangan serius berupa tingginya tingkat berhenti berlangganan pelanggan (customer churn), yang berdampak langsung pada penurunan pendapatan berulang serta meningkatnya biaya akuisisi pelanggan baru. Proyek ini bertujuan menganalisis faktor-faktor pendorong churn dan membangun model klasifikasi prediktif menggunakan dataset publik Telco Customer Churn (WA_Fn-UseC_-Telco-Customer-Churn.csv) yang berisi 7.043 observasi pelanggan dengan 21 atribut, di mana 26,54% pelanggan berstatus churn. Tahap pra-pemrosesan mencakup penghapusan pengenal customerID, pembersihan 11 observasi bernilai kosong pada TotalCharges (tenure = 0), pembagian data terstratifikasi 80:20 (5.625 Training dan 1.407 Testing), penambahan tiga fitur turunan (AvgMonthlySpend, tenure_group, TotalServices), serta transformasi scaling dan one-hot encoding yang hanya di-fit pada data Training. Tiga algoritma klasifikasi dengan class_weight='balanced' dibandingkan menggunakan 5-Fold Stratified Cross-Validation dan disetel melalui GridSearchCV. Hasil eksperimen menunjukkan bahwa LogisticRegression_Tuned (C=0.5, solver='liblinear') memberikan kinerja generalisasi terbaik dengan CV ROC-AUC 0,8490, serta pada data Testing mencapai ROC-AUC 0,8376, Recall 0,7888 (295 True Positive vs 79 False Negative), F1-Score 0,6101, Precision 0,4975, dan Accuracy 0,7321. Analisis Permutation Importance mengidentifikasi lama berlangganan (tenure), rata-rata pengeluaran bulanan (AvgMonthlySpend), layanan Fiber optic, dan durasi kontrak sebagai faktor paling berpengaruh. Model terbaik dan pipeline prapemrosesan telah diintegrasikan ke dalam prototipe web interaktif berbasis Streamlit (deploy/app.py) untuk mendukung tim retensi merancang intervensi pemasaran yang lebih terarah.",
    ])
    p_kw = p_bab1.insert_paragraph_before()
    r_kw_lbl = p_kw.add_run("Kata kunci: ")
    r_kw_lbl.bold = True
    p_kw.add_run("Customer Churn, Telekomunikasi, Machine Learning, Logistic Regression, Klasifikasi Biner.")
    p_kw.paragraph_format.space_after = Pt(8)

    # =========================================================
    # 4. BAB I. PENDAHULUAN
    # =========================================================
    clear_section_placeholders(doc, "1.1 Latar Belakang", "1.2 Identifikasi dan Rumusan Masalah")
    insert_paragraphs_before(find_paragraph_by_prefix(doc, "1.2 Identifikasi dan Rumusan Masalah"), [
        "Industri telekomunikasi modern menghadapi tingkat persaingan yang sangat tinggi, di mana pelanggan memiliki keleluasaan untuk berpindah ke penyedia layanan lain dengan biaya perpindahan yang relatif rendah. Fenomena berhentinya pelanggan dari suatu layanan atau berpindahnya pelanggan ke kompetitor dikenal sebagai customer churn. Tingginya angka customer churn berdampak langsung terhadap penurunan pendapatan berulang (recurring revenue) serta meningkatkan biaya operasional perusahaan, karena biaya untuk mengakuisisi pelanggan baru umumnya jauh lebih besar dibandingkan biaya mempertahankan pelanggan yang sudah ada.",
        "Pada dataset Telco Customer Churn yang dianalisis, tercatat sebanyak 7.043 pelanggan dengan 1.869 pelanggan (26,54%) di antaranya berstatus berhenti berlangganan (Churn = Yes), sedangkan 5.174 pelanggan (73,46%) tetap bertahan (Churn = No). Kondisi ini menunjukkan bahwa sekitar seperempat basis pelanggan berisiko hilang apabila tidak dilakukan intervensi yang tepat. Secara manual, tim pemasaran dan layanan pelanggan kesulitan mengidentifikasi pelanggan yang berpotensi churn secara dini karena banyaknya variabel yang memengaruhi perilaku pelanggan, mulai dari profil demografis, jenis layanan, lama berlangganan (tenure), hingga skema kontrak dan metode pembayaran.",
        "Oleh karena itu, pendekatan Data Science—khususnya analisis data eksploratif (Exploratory Data Analysis) dan pemodelan klasifikasi Machine Learning—menjadi sangat relevan untuk menyelesaikan permasalahan ini. Melalui Data Science, pola-pola tersembunyi dari data historis pelanggan dapat diekstraksi secara objektif untuk mengidentifikasi faktor-faktor utama pendorong churn sekaligus membangun model prediktif yang mampu memproyeksikan risiko churn setiap pelanggan secara akurat.",
    ])

    clear_section_placeholders(doc, "1.2 Identifikasi dan Rumusan Masalah", "1.3 Tujuan Proyek")
    p_13 = find_paragraph_by_prefix(doc, "1.3 Tujuan Proyek")
    insert_paragraphs_before(p_13, [
        "Masalah utama yang diidentifikasi adalah tingginya proporsi customer churn (26,54%) pada layanan telekomunikasi serta perlunya identifikasi faktor pemicu dan sistem prediksi dini terhadap pelanggan yang berisiko berhenti berlangganan. Rumusan masalah yang dijawab dalam proyek ini adalah:",
    ])
    insert_bullets_before(p_13, [
        ("Rumusan Masalah 1: ", "Bagaimana karakteristik umum, distribusi data, serta kualitas data pada dataset Telco Customer Churn (termasuk keberadaan nilai kosong terselubung dan ketidakseimbangan kelas target)?"),
        ("Rumusan Masalah 2: ", "Faktor atau fitur apa saja yang memiliki keterkaitan paling kuat terhadap terjadinya customer churn pada layanan telekomunikasi?"),
        ("Rumusan Masalah 3: ", "Bagaimana performa algoritma klasifikasi Machine Learning dalam memprediksi customer churn, serta metode mana yang memberikan hasil evaluasi terbaik?"),
    ])

    clear_section_placeholders(doc, "1.3 Tujuan Proyek", "1.4 Manfaat dan Pengguna Hasil")
    p_14 = find_paragraph_by_prefix(doc, "1.4 Manfaat dan Pengguna Hasil")
    insert_bullets_before(p_14, [
        ("1. Pembersihan dan Pra-pemrosesan Data: ", "Melakukan inspeksi, pembersihan (data cleaning), dan pra-pemrosesan data pada dataset Telco Customer Churn yang berjumlah 7.043 baris dan 21 kolom."),
        ("2. Eksplorasi Faktor Pendorong Churn: ", "Mengeksplorasi dan memvisualisasikan pola serta faktor-faktor utama yang memengaruhi keputusan pelanggan untuk melakukan churn."),
        ("3. Pemodelan dan Evaluasi Klasifikasi: ", "Membangun, melatih, dan mengevaluasi model klasifikasi Machine Learning untuk memprediksi status churn pelanggan menggunakan metrik Accuracy, Precision, Recall, F1-Score, dan ROC-AUC."),
    ])

    clear_section_placeholders(doc, "1.4 Manfaat dan Pengguna Hasil", "1.5 Ruang Lingkup dan Batasan")
    p_15 = find_paragraph_by_prefix(doc, "1.5 Ruang Lingkup dan Batasan")
    insert_bullets_before(p_15, [
        ("Tim Pemasaran dan Retensi Pelanggan: ", "Memanfaatkan hasil prediksi risiko churn dan identifikasi faktor dominan untuk merancang kampanye retensi terarah, seperti penawaran diskon kontrak jangka panjang atau paket layanan pendukung bagi segmen berisiko tinggi."),
        ("Manajemen Bisnis Telekomunikasi: ", "Menggunakan temuan analisis sebagai dasar pengambilan keputusan strategis terkait evaluasi paket layanan, struktur biaya bulanan (MonthlyCharges), serta layanan dukungan teknis (TechSupport dan OnlineSecurity)."),
        ("Pengembang dan Peneliti Data Science: ", "Menjadikan dokumentasi alur kerja, skrip Python, dan hasil evaluasi eksperimen sebagai referensi studi kasus klasifikasi biner pada data tabular pelanggan."),
    ])

    clear_section_placeholders(doc, "1.5 Ruang Lingkup dan Batasan", "BAB II. DATA DAN PEMAHAMAN MASALAH")
    p_bab2 = find_paragraph_by_prefix(doc, "BAB II. DATA DAN PEMAHAMAN MASALAH")
    insert_bullets_before(p_bab2, [
        ("Batasan Data: ", "Analisis hanya menggunakan dataset publik Telco Customer Churn (WA_Fn-UseC_-Telco-Customer-Churn.csv) yang terdiri atas 7.043 observasi dan 21 atribut."),
        ("Batasan Objek dan Target: ", "Unit analisis adalah pelanggan individual layanan telekomunikasi, dengan target klasifikasi biner pada variabel Churn (Yes dan No)."),
        ("Batasan Metode: ", "Tahapan mencakup inspeksi data, preprocessing (konversi tipe data dan penanganan nilai kosong TotalCharges), EDA, serta pemodelan klasifikasi menggunakan Python (pandas, numpy, scikit-learn, matplotlib, seaborn)."),
        ("Asumsi: ", "Data historis dianggap merepresentasikan perilaku pelanggan pada periode pengamatan dan tidak mencakup faktor eksternal di luar atribut dataset (seperti promosi kompetitor atau gangguan jaringan lokal)."),
    ])

    # =========================================================
    # 5. BAB II. DATA DAN PEMAHAMAN MASALAH
    # =========================================================
    clear_section_placeholders(doc, "2.1 Deskripsi Kasus dan Target Analisis", "2.2 Sumber dan Pengumpulan Data")
    insert_paragraphs_before(find_paragraph_by_prefix(doc, "2.2 Sumber dan Pengumpulan Data"), [
        "Studi kasus dalam proyek ini berfokus pada permasalahan retensi pelanggan (customer retention) di perusahaan penyedia layanan telekomunikasi. Setiap baris data merepresentasikan satu pelanggan (unit analisis individual) yang diidentifikasi secara unik melalui atribut customerID, beserta informasi demografis, layanan telepon dan internet yang dilanggan, rincian kontrak, metode pembayaran, serta biaya tagihan.",
        "Target analisis adalah variabel kategorikal biner Churn, yang menunjukkan apakah seorang pelanggan berhenti berlangganan dalam satu bulan terakhir (Yes) atau tetap bertahan (No). Berdasarkan inspeksi awal terhadap 7.043 observasi, kelas target memiliki distribusi tidak seimbang (imbalanced), yaitu 5.174 pelanggan berstatus No (73,46%) dan 1.869 pelanggan berstatus Yes (26,54%). Dengan demikian, permasalahan dirumuskan sebagai tugas klasifikasi biner untuk memprediksi risiko churn sekaligus mengidentifikasi faktor pembeda antara pelanggan churn dan non-churn.",
    ])

    # Tabel 4: Sumber dan Pengumpulan Data
    t4_data = [
        ("Nama dataset", "Telco Customer Churn (WA_Fn-UseC_-Telco-Customer-Churn.csv)"),
        ("Platform dan URL", "Kaggle — https://www.kaggle.com/datasets/blastchar/telco-customer-churn"),
        ("Pemilik/penerbit data", "BlastChar (IBM Sample Data Sets)"),
        ("Lisensi/ketentuan penggunaan", "Data files © Original Authors / IBM Sample Data License (Public Use for Educational & Analytical Purposes)"),
        ("Tanggal akses", "2026-11-28"),
        ("Periode data", "Data historis sampel pelanggan IBM Telco (durasi langganan tenure dalam satuan bulan: 0–72 bulan)"),
        ("Jumlah observasi", "7.043 baris (observasi pelanggan) dan 21 kolom (variabel/fitur)"),
        ("Format data", "CSV (Comma-Separated Values)"),
    ]
    t4 = orig_tables[4]
    for idx, (k, v) in enumerate(t4_data, start=1):
        set_cell_text(t4.rows[idx].cells[0], k, bold=True)
        set_cell_text(t4.rows[idx].cells[1], v)

    # Tabel 5: Deskripsi Variabel / Fitur (21 kolom)
    features_21 = [
        ("1", "customerID", "str (object)", "Nomor identifikasi unik untuk setiap pelanggan.", "Identifier (dihapus)"),
        ("2", "gender", "str (object)", "Jenis kelamin pelanggan (Male, Female).", "Fitur"),
        ("3", "SeniorCitizen", "int64", "Status warga senior/lansia (1 = Ya, 0 = Tidak).", "Fitur"),
        ("4", "Partner", "str (object)", "Status apakah pelanggan memiliki pasangan (Yes, No).", "Fitur"),
        ("5", "Dependents", "str (object)", "Status apakah pelanggan memiliki tanggungan (Yes, No).", "Fitur"),
        ("6", "tenure", "int64", "Lama waktu pelanggan berlangganan (dalam bulan, 0–72).", "Fitur"),
        ("7", "PhoneService", "str (object)", "Status penggunaan layanan telepon (Yes, No).", "Fitur"),
        ("8", "MultipleLines", "str (object)", "Status saluran telepon ganda (Yes, No, No phone service).", "Fitur"),
        ("9", "InternetService", "str (object)", "Jenis layanan internet (DSL, Fiber optic, No).", "Fitur"),
        ("10", "OnlineSecurity", "str (object)", "Status layanan keamanan daring (Yes, No, No internet service).", "Fitur"),
        ("11", "OnlineBackup", "str (object)", "Status layanan pencadangan daring (Yes, No, No internet service).", "Fitur"),
        ("12", "DeviceProtection", "str (object)", "Status perlindungan perangkat (Yes, No, No internet service).", "Fitur"),
        ("13", "TechSupport", "str (object)", "Status dukungan teknis (Yes, No, No internet service).", "Fitur"),
        ("14", "StreamingTV", "str (object)", "Status layanan streaming TV (Yes, No, No internet service).", "Fitur"),
        ("15", "StreamingMovies", "str (object)", "Status layanan streaming film (Yes, No, No internet service).", "Fitur"),
        ("16", "Contract", "str (object)", "Jenis kontrak berlangganan (Month-to-month, One year, Two year).", "Fitur"),
        ("17", "PaperlessBilling", "str (object)", "Status penggunaan tagihan elektronik (Yes, No).", "Fitur"),
        ("18", "PaymentMethod", "str (object)", "Metode pembayaran (Electronic check, Mailed check, Bank transfer, Credit card).", "Fitur"),
        ("19", "MonthlyCharges", "float64", "Biaya tagihan bulanan yang dibebankan kepada pelanggan.", "Fitur"),
        ("20", "TotalCharges", "str (object)*", "Total biaya keseluruhan (*ditemukan 11 nilai kosong/spasi; dikonversi ke float64).", "Fitur"),
        ("21", "Churn", "str (object)", "Status apakah pelanggan berhenti berlangganan (Yes, No).", "Target"),
    ]
    t5 = orig_tables[5]
    while len(t5.rows) < 1 + len(features_21):
        t5.add_row()
    for idx, row_vals in enumerate(features_21, start=1):
        for c_idx, val in enumerate(row_vals):
            set_cell_text(t5.rows[idx].cells[c_idx], val, bold=(c_idx == 0))

    # 2.4 Eksplorasi Data (EDA) + Gambar 01 & Gambar 04
    clear_section_placeholders(doc, "2.4 Eksplorasi Data (EDA)", "BAB III. METODOLOGI DAN PENGEMBANGAN MODEL")
    p_bab3 = find_paragraph_by_prefix(doc, "BAB III. METODOLOGI DAN PENGEMBANGAN MODEL")
    insert_paragraphs_before(p_bab3, [
        "Eksplorasi data dijalankan melalui skrip 02_eda.py pada 7.043 observasi (dengan konversi sementara TotalCharges ke numerik yang menghasilkan 11 nilai NaN tanpa mengubah file CSV asli). Distribusi kelas target menunjukkan ketidakseimbangan kelas: 5.174 pelanggan bertahan (73,46%) dan 1.869 pelanggan melakukan churn (26,54%), atau rasio sekitar 2,77 : 1.",
    ])
    insert_figure_before(p_bab3, FIG_DIR / "01_distribusi_churn.png", "Gambar 2.1 Distribusi Kelas Target Churn pada Dataset Telco Customer Churn")
    insert_styled_table_before(
        p_bab3,
        ["Fitur Numerik", "Count", "Mean", "Std", "Min", "Q1 (25%)", "Median (50%)", "Q3 (75%)", "Max"],
        [
            ["tenure (bulan)", "7.043", "32,37", "24,56", "0,00", "9,00", "29,00", "55,00", "72,00"],
            ["MonthlyCharges", "7.043", "64,76", "30,09", "18,25", "35,50", "70,35", "89,85", "118,75"],
            ["TotalCharges", "7.032", "2.283,30", "2.266,77", "18,80", "401,45", "1.397,48", "3.794,74", "8.684,80"],
        ],
    )
    insert_paragraphs_before(p_bab3, [
        "Pemeriksaan outlier menggunakan metode Interquartile Range (IQR) menunjukkan bahwa terdapat 0 outlier pada ketiga fitur numerik (tenure batas [-60,00; 124,00], MonthlyCharges batas [-46,02; 171,38], dan TotalCharges batas [-4.688,48; 8.884,67]). Seluruh 11 observasi yang memiliki TotalCharges kosong merupakan pelanggan baru dengan nilai tenure = 0.",
        "Berdasarkan matriks korelasi Pearson, tenure dan TotalCharges memiliki korelasi positif sangat kuat (r = 0,8259), serta MonthlyCharges dan TotalCharges berkorelasi positif cukup kuat (r = 0,6511). Terhadap target Churn, tenure menunjukkan korelasi negatif terkuat (r = -0,3522), TotalCharges berkorelasi negatif (r = -0,1995), MonthlyCharges berkorelasi positif (r = 0,1934), dan SeniorCitizen berkorelasi positif lemah (r = 0,1509).",
    ])
    insert_figure_before(p_bab3, FIG_DIR / "04_heatmap_korelasi.png", "Gambar 2.2 Heatmap Korelasi Fitur Numerik dan Target Churn")

    # =========================================================
    # 6. BAB III. METODOLOGI DAN PENGEMBANGAN MODEL
    # =========================================================
    # Tabel 6: Alur Kerja Proyek
    t6_data = [
        ("1. Problem Definition", "Merumuskan masalah tingginya customer churn (26,54%), menentukan target biner Churn, serta memetakan tujuan dan batasan analisis.", "Bab I dan Bab II.1–II.3."),
        ("2. Data Preparation", "Inspeksi struktur data (01_inspect_data.py), EDA (02_eda.py), pembersihan TotalCharges, penghapusan customerID, split 80:20, feature engineering, dan ColumnTransformer (03_preprocessing.py).", "4 grafik EDA, dataset X_train/X_test (35 fitur), dan preprocessor.joblib."),
        ("3. Model Building", "Melatih LogisticRegression, RandomForestClassifier, dan HistGradientBoostingClassifier dengan class_weight='balanced', 5-Fold CV, serta GridSearchCV (04_modeling_evaluation.py).", "Kandidat model terlatih dan best_model.joblib."),
        ("4. Model Evaluation", "Evaluasi performa pada data Testing menggunakan Accuracy, Precision, Recall, F1-Score, ROC-AUC, Confusion Matrix, dan Permutation Importance.", "hasil_evaluasi.json serta 3 grafik evaluasi (05–07)."),
        ("5. Deployment", "Membangun prototipe web interaktif berbasis Streamlit yang memuat preprocessor.joblib dan best_model.joblib untuk prediksi risiko churn secara real-time.", "Aplikasi deploy/app.py dan rancangan alur sistem (Bab V.1–V.2)."),
        ("6. Monitoring & Maintenance", "Menyusun rencana pemantauan data drift, concept drift, ambang batas metrik Recall/ROC-AUC, jadwal retraining, serta mitigasi bias dan risiko.", "Strategi monitoring, maintenance, dan etika (Bab V.3–V.4)."),
    ]
    t6 = orig_tables[6]
    for idx, (a, b, c) in enumerate(t6_data, start=1):
        set_cell_text(t6.rows[idx].cells[0], a, bold=True)
        set_cell_text(t6.rows[idx].cells[1], b)
        set_cell_text(t6.rows[idx].cells[2], c)

    # 3.2 Data Preparation dan Preprocessing
    clear_section_placeholders(doc, "3.2 Data Preparation dan Preprocessing", "3.3 Feature Engineering / Seleksi Fitur")
    insert_bullets_before(find_paragraph_by_prefix(doc, "3.3 Feature Engineering / Seleksi Fitur"), [
        ("Pemeriksaan Duplikasi: ", "Hasil pengecekan df.duplicated().sum() memastikan terdapat 0 baris duplikat pada dataset."),
        ("Penanganan Nilai Kosong & Konversi Tipe Data: ", "Kolom TotalCharges dikonversi dari tipe teks ke numerik (float64) sehingga terdeteksi 11 nilai NaN. Ke-11 baris tersebut (semuanya pelanggan tenure = 0 dengan status Churn = No, hanya 0,16% dari total data) dihapus secara konsisten agar tidak menimbulkan bias tagihan buatan, menghasilkan 7.032 baris bersih (5.163 No / 73,42% dan 1.869 Yes / 26,58%). Untuk ketahanan saat inferensi, SimpleImputer(strategy='median') tetap disertakan dalam pipeline numerik."),
        ("Penanganan Outlier: ", "Merujuk pada hasil IQR pada tahap EDA (0 outlier), tidak dilakukan penghapusan maupun pemangkasan nilai ekstrem."),
        ("Transformasi & Encoding (ColumnTransformer): ", "Lima fitur numerik distandarkan dengan StandardScaler(), 16 fitur kategorikal dienkodekan dengan OneHotEncoder(drop='first', handle_unknown='ignore', sparse_output=False), SeniorCitizen diteruskan langsung (passthrough), dan target Churn dipetakan menjadi 0 (No) dan 1 (Yes)."),
    ])

    # 3.3 Feature Engineering / Seleksi Fitur
    clear_section_placeholders(doc, "3.3 Feature Engineering / Seleksi Fitur", "3.4 Pembagian Data")
    insert_bullets_before(find_paragraph_by_prefix(doc, "3.4 Pembagian Data"), [
        ("Penghapusan Identifier: ", "Kolom customerID dihapus sebelum pemodelan karena hanya merupakan pengenal unik pelanggan tanpa nilai prediktif."),
        ("Pembuatan Fitur Baru (AvgMonthlySpend): ", "Rasio TotalCharges / (tenure + 1) untuk merepresentasikan rata-rata pengeluaran efektif bulanan pelanggan secara aman tanpa pembagian nol."),
        ("Pengelompokan Durasi (tenure_group): ", "Mengelompokkan tenure ke dalam 4 segmen siklus hidup pelanggan: 0-12_bln, 13-24_bln, 25-48_bln, dan 49-72_bln."),
        ("Agregasi Layanan (TotalServices): ", "Menghitung jumlah total layanan aktif (bernilai Yes) dari 8 layanan utama (PhoneService, MultipleLines, OnlineSecurity, OnlineBackup, DeviceProtection, TechSupport, StreamingTV, StreamingMovies) untuk mengukur keterikatan layanan. Setelah encoding, dihasilkan total 35 fitur."),
    ])

    # Tabel 7: Pembagian Data
    t7_data = [
        ("Training", "80% / 5.625 observasi (79,99%; proporsi Churn=1: 26,58%)", "Melatih model serta melakukan fitting SimpleImputer, StandardScaler, dan OneHotEncoder."),
        ("Validation", "5-Fold Stratified Cross-Validation pada Training set", "Pemilihan kandidat model terbaik dan hyperparameter tuning (GridSearchCV) tanpa mengurangi data latih."),
        ("Testing", "20% / 1.407 observasi (20,01%; proporsi Churn=1: 26,58%)", "Evaluasi akhir yang objektif pada data yang tidak pernah dilihat selama pelatihan maupun fitting preprocessing."),
    ]
    t7 = orig_tables[7]
    for idx, (a, b, c) in enumerate(t7_data, start=1):
        set_cell_text(t7.rows[idx].cells[0], a, bold=True)
        set_cell_text(t7.rows[idx].cells[1], b)
        set_cell_text(t7.rows[idx].cells[2], c)

    clear_section_placeholders(doc, "3.4 Pembagian Data", "3.5 Pemilihan Metode / Algoritma dan Alasan")
    insert_paragraphs_before(find_paragraph_by_prefix(doc, "3.5 Pemilihan Metode / Algoritma dan Alasan"), [
        "Untuk mencegah kebocoran data (data leakage), pembagian data menggunakan train_test_split (test_size=0.20, stratify=y, random_state=42) dilakukan terlebih dahulu sebelum transformasi statistik apa pun. Objek ColumnTransformer hanya di-fit menggunakan data Training (fit_transform), sedangkan data Testing hanya ditransformasikan menggunakan parameter dari Training (transform).",
    ])

    # Tabel 8: Pemilihan Metode / Algoritma (3 model)
    t8_data = [
        ("LogisticRegression (Baseline & Tuned)", "Model linier yang cepat, mudah diinterpretasi, stabil terhadap overfitting pada 35 fitur, dan menghasilkan probabilitas terkalibrasi.", "Baseline: class_weight='balanced', max_iter=1000, random_state=42. Tuned: C=0.5, solver='liblinear'."),
        ("RandomForestClassifier (Bagging Ensemble)", "Mampu menangkap interaksi non-linier kompleks antarfitur melalui agregasi banyak pohon keputusan paralel.", "n_estimators=200, class_weight='balanced', random_state=42, n_jobs=-1."),
        ("HistGradientBoostingClassifier (Boosting Ensemble)", "Algoritma gradient boosting berbasis histogram yang efisien pada data tabular serta mendukung class_weight='balanced' secara native.", "class_weight='balanced', random_state=42 (konfigurasi bawaan)."),
    ]
    t8 = orig_tables[8]
    while len(t8.rows) < 1 + len(t8_data):
        t8.add_row()
    for idx, (a, b, c) in enumerate(t8_data, start=1):
        set_cell_text(t8.rows[idx].cells[0], a, bold=True)
        set_cell_text(t8.rows[idx].cells[1], b)
        set_cell_text(t8.rows[idx].cells[2], c)

    # 3.6 Proses Analisis, Pelatihan, dan Tuning
    clear_section_placeholders(doc, "3.6 Proses Analisis, Pelatihan, dan Tuning", "3.7 Perangkat dan Lingkungan Pengembangan")
    insert_paragraphs_before(find_paragraph_by_prefix(doc, "3.7 Perangkat dan Lingkungan Pengembangan"), [
        "Seluruh pelatihan dan evaluasi dilakukan melalui skrip 04_modeling_evaluation.py menggunakan dataset terproses di outputs/processed/. Ketiga model dievaluasi terlebih dahulu menggunakan 5-Fold Stratified Cross-Validation pada subset Training dengan lima metrik (Accuracy, Precision, Recall, F1-Score, ROC-AUC). Berdasarkan rata-rata CV ROC-AUC tertinggi (0,8490), LogisticRegression terpilih sebagai kandidat untuk penyetelan hyperparameter menggunakan GridSearchCV (scoring='roc_auc', cv=5) pada ruang C=[0.01, 0.05, 0.1, 0.5, 1.0, 5.0, 10.0] dan solver=['lbfgs', 'liblinear'], menghasilkan konfigurasi optimal C=0.5 dan solver='liblinear'. Model terbaik disimpan ke outputs/models/best_model.joblib.",
    ])

    # Tabel 9: Perangkat dan Lingkungan Pengembangan
    env = metrics["environment"]
    libs = env["libraries"]
    t9_data = [
        ("Bahasa pemrograman", f"Python {env['python_version']}"),
        ("Library / framework", f"pandas {libs['pandas']}, numpy {libs['numpy']}, scikit-learn {libs['scikit-learn']}, matplotlib {libs['matplotlib']}, seaborn {libs['seaborn']}, joblib {libs['joblib']}"),
        ("Lingkungan kerja", "Antigravity CLI / Visual Studio Code & PowerShell (eksekusi lokal)"),
        ("Perangkat keras", f"{env['processor']} ({env['cpu_cores_logical']} logical CPU cores), RAM {env['ram_total']}"),
        ("Sistem operasi / cloud", f"{env['os']} (eksekusi lokal)"),
    ]
    t9 = orig_tables[9]
    for idx, (k, v) in enumerate(t9_data, start=1):
        set_cell_text(t9.rows[idx].cells[0], k, bold=True)
        set_cell_text(t9.rows[idx].cells[1], v)

    # =========================================================
    # 7. BAB IV. HASIL DAN EVALUASI
    # =========================================================
    # 4.1 Hasil Eksplorasi dan Analisis + Gambar 02 & Gambar 03
    clear_section_placeholders(doc, "4.1 Hasil Eksplorasi dan Analisis", "4.2 Hasil Model / Eksperimen")
    p_42 = find_paragraph_by_prefix(doc, "4.2 Hasil Model / Eksperimen")
    insert_paragraphs_before(p_42, [
        "Hasil eksplorasi visual dan tabulasi silang pada dataset Telco Customer Churn mengungkapkan perbedaan karakteristik yang kontras antara pelanggan yang berhenti berlangganan dan pelanggan yang bertahan:",
    ])
    insert_bullets_before(p_42, [
        ("Perbedaan Fitur Numerik: ", "Pelanggan yang churn memiliki rata-rata lama berlangganan jauh lebih singkat (tenure mean = 17,98 bulan; median = 10,0 bulan) dibandingkan pelanggan bertahan (mean = 37,57 bulan; median = 38,0 bulan). Sebaliknya, rata-rata tagihan bulanan pelanggan churn lebih tinggi (MonthlyCharges mean = 74,44; median = 79,65) dibandingkan pelanggan bertahan (mean = 61,27; median = 64,43)."),
        ("Pola Kontrak dan Layanan Internet: ", "Pelanggan kontrak Month-to-month mencatat tingkat churn 42,71% (1.655 dari 3.875), jauh lebih tinggi daripada One year (11,27%) dan Two year (2,83%). Pada layanan internet, pengguna Fiber optic memiliki tingkat churn 41,89% (1.297 dari 3.096) dibandingkan DSL (18,96%) dan tanpa internet (7,40%)."),
        ("Metode Pembayaran & Layanan Tambahan: ", "Pengguna Electronic check memiliki proporsi churn tertinggi sebesar 45,29% (vs Credit card automatic 15,24%). Pelanggan tanpa TechSupport mencatat churn 41,64% (vs 15,17% dengan TechSupport) dan tanpa OnlineSecurity sebesar 41,77% (vs 14,61%). Pelanggan SeniorCitizen mencatat churn 41,68% (vs 23,61% non-lansia)."),
    ])
    insert_figure_before(p_42, FIG_DIR / "02_distribusi_numerik.png", "Gambar 4.1 Distribusi Fitur Numerik (tenure, MonthlyCharges, TotalCharges) Berdasarkan Status Churn")
    insert_figure_before(p_42, FIG_DIR / "03_churn_by_kategori.png", "Gambar 4.2 Proporsi Customer Churn Berdasarkan Jenis Kontrak dan Layanan Internet")

    # 4.2 Hasil Model / Eksperimen + Tabel Perbandingan + Gambar 06
    clear_section_placeholders(doc, "4.2 Hasil Model / Eksperimen", "4.3 Metrik Evaluasi")
    p_43 = find_paragraph_by_prefix(doc, "4.3 Metrik Evaluasi")
    insert_paragraphs_before(p_43, [
        "Perbandingan performa ketiga model dasar dan model terbaik hasil tuning (LogisticRegression_Tuned) pada 5-Fold Stratified Cross-Validation serta data Testing (n = 1.407) dirangkum pada tabel berikut:",
    ])
    comp_rows = []
    for label, key in [
        ("LogisticRegression (Baseline)", "LogisticRegression"),
        ("RandomForestClassifier", "RandomForestClassifier"),
        ("HistGradientBoostingClassifier", "HistGradientBoostingClassifier"),
        ("LogisticRegression_Tuned (Terbaik)", "LogisticRegression_Tuned"),
    ]:
        m = metrics["models"][key]
        cv_m = m["cv_5fold"]
        ts_m = m["test"]
        comp_rows.append([
            label,
            f"{cv_m['cv_roc_auc_mean']:.4f} ± {cv_m['cv_roc_auc_std']:.4f}",
            f"{ts_m['accuracy']:.4f}",
            f"{ts_m['precision']:.4f}",
            f"{ts_m['recall']:.4f}",
            f"{ts_m['f1_score']:.4f}",
            f"{ts_m['roc_auc']:.4f}",
        ])
    insert_styled_table_before(
        p_43,
        ["Model", "CV ROC-AUC", "Test Accuracy", "Test Precision", "Test Recall", "Test F1", "Test ROC-AUC"],
        comp_rows,
    )
    insert_figure_before(p_43, FIG_DIR / "06_roc_curve_comparison.png", "Gambar 4.3 Perbandingan Kurva ROC Keempat Model pada Data Testing")

    # Tabel 10: Metrik Evaluasi Model Terbaik
    best_test = metrics["models"]["LogisticRegression_Tuned"]["test"]
    t10_data = [
        ("Accuracy (jika relevan)", f"{best_test['accuracy']:.4f} (73,21%)", f"1.030 dari 1.407 pelanggan uji ({best_test['tn']} TN + {best_test['tp']} TP) diprediksi tepat."),
        ("Precision", f"{best_test['precision']:.4f} (49,75%)", f"Dari {best_test['tp'] + best_test['fp']} pelanggan yang diprediksi churn, 49,75% benar-benar churn (wajar akibat class_weight='balanced')."),
        ("Recall", f"{best_test['recall']:.4f} (78,88%)", f"Dari {best_test['tp'] + best_test['fn']} kasus churn aktual, model berhasil mendeteksi 78,88% (295 TP)."),
        ("F1-Score", f"{best_test['f1_score']:.4f}", "Keseimbangan harmonis antara Precision dan Recall pada kelas minoritas churn."),
        ("ROC-AUC / PR-AUC (jika relevan)", f"{best_test['roc_auc']:.4f} (ROC-AUC)", "Kemampuan diskriminasi model memisahkan pelanggan churn dan non-churn tergolong baik (CV ROC-AUC: 0,8490)."),
        ("MAE / MSE / RMSE / MAPE (regresi)", "Tidak relevan", "Tidak digunakan karena proyek ini adalah tugas klasifikasi biner, bukan regresi."),
        ("Metrik lain", f"TP={best_test['tp']}, TN={best_test['tn']}, FP={best_test['fp']}, FN={best_test['fn']}", "Komponen lengkap Confusion Matrix pada data Testing (n = 1.407)."),
    ]
    t10 = orig_tables[10]
    for idx, (a, b, c) in enumerate(t10_data, start=1):
        set_cell_text(t10.rows[idx].cells[0], a, bold=True)
        set_cell_text(t10.rows[idx].cells[1], b)
        set_cell_text(t10.rows[idx].cells[2], c)

    # 4.4 Confusion Matrix / Analisis Error + Gambar 05
    clear_section_placeholders(doc, "4.4 Confusion Matrix / Analisis Error", "4.5 Validasi dan Analisis Kinerja")
    p_45 = find_paragraph_by_prefix(doc, "4.5 Validasi dan Analisis Kinerja")
    insert_figure_before(p_45, FIG_DIR / "05_confusion_matrix.png", "Gambar 4.4 Confusion Matrix LogisticRegression_Tuned pada Data Testing (n = 1.407)")
    insert_bullets_before(p_45, [
        ("True Negative (TN = 735): ", "Pelanggan tidak churn yang berhasil diprediksi bertahan dengan benar."),
        ("True Positive (TP = 295): ", "Pelanggan yang benar-benar churn dan berhasil dideteksi oleh model."),
        ("False Positive (FP = 298): ", "Pelanggan loyal yang keliru diprediksi churn. Dampaknya berupa potensi biaya promosi retensi kepada pelanggan yang sebenarnya setia."),
        ("False Negative (FN = 79): ", "Pelanggan churn yang gagal terdeteksi oleh model (21,12% dari 374 kasus churn aktual), yang berhasil ditekan berkat pembobotan class_weight='balanced'."),
    ])

    # 4.5 Validasi dan Analisis Kinerja
    clear_section_placeholders(doc, "4.5 Validasi dan Analisis Kinerja", "4.6 Pembahasan dan Insight")
    p_46 = find_paragraph_by_prefix(doc, "4.6 Pembahasan dan Insight")
    insert_paragraphs_before(p_46, [
        "Perbandingan performa antara subset Training, 5-Fold Cross-Validation, dan Testing memperlihatkan perbedaan karakteristik generalisasi antaralgoritma:",
    ])
    val_rows = []
    for label, key, note in [
        ("LogisticRegression", "LogisticRegression", "Stabil (selisih Train-Test ROC-AUC: 0,0167)"),
        ("RandomForestClassifier", "RandomForestClassifier", "Overfitting kuat (Train ROC-AUC 1,0000 vs Test 0,8215)"),
        ("HistGradientBoostingClassifier", "HistGradientBoostingClassifier", "Overfitting sedang (Train ROC-AUC 0,9503 vs Test 0,8307)"),
        ("LogisticRegression_Tuned", "LogisticRegression_Tuned", "Generalisasi terbaik (selisih Train-Test ROC-AUC: 0,0164)"),
    ]:
        m = metrics["models"][key]
        val_rows.append([
            label,
            f"{m['train']['accuracy']:.4f}",
            f"{m['test']['accuracy']:.4f}",
            f"{m['train']['roc_auc']:.4f}",
            f"{m['cv_5fold']['cv_roc_auc_mean']:.4f}",
            f"{m['test']['roc_auc']:.4f}",
            note,
        ])
    insert_styled_table_before(
        p_46,
        ["Model", "Train Acc", "Test Acc", "Train AUC", "CV AUC", "Test AUC", "Indikasi Generalisasi"],
        val_rows,
    )

    # 4.6 Pembahasan dan Insight + Gambar 07
    clear_section_placeholders(doc, "4.6 Pembahasan dan Insight", "BAB V. IMPLEMENTASI, DEPLOYMENT, DAN PEMELIHARAAN")
    p_bab5 = find_paragraph_by_prefix(doc, "BAB V. IMPLEMENTASI, DEPLOYMENT, DAN PEMELIHARAAN")
    insert_figure_before(p_bab5, FIG_DIR / "07_feature_importance.png", "Gambar 4.5 Top 10 Fitur Paling Berpengaruh Berdasarkan Permutation Importance (ROC-AUC)")
    insert_paragraphs_before(p_bab5, [
        "Berdasarkan Permutation Importance pada data Testing, fitur yang paling memengaruhi penurunan ROC-AUC adalah num__tenure (0,09652), diikuti fitur hasil feature engineering num__AvgMonthlySpend (0,07252), cat__InternetService_Fiber optic (0,04313), cat__Contract_Two year (0,04185), num__MonthlyCharges (0,01610), cat__Contract_One year (0,01100), num__TotalCharges (0,00847), num__TotalServices (0,00382), cat__TechSupport_Yes (0,00368), dan cat__PaymentMethod_Electronic check (0,00365).",
        "Temuan ini menjawab rumusan masalah kedua dan memberikan implikasi strategis langsung: tim retensi dapat memfokuskan program migrasi kontrak Month-to-month ke kontrak 1–2 tahun, menawarkan bundling dukungan teknis pada pengguna Fiber optic, serta memberikan insentif pembayaran otomatis bagi pengguna Electronic check yang berada pada fase tenure awal. Keterbatasan model saat ini adalah ketiadaan data log keluhan pelanggan serta trade-off Precision (49,75%) yang masih dapat dioptimalkan melalui penyesuaian decision threshold di masa mendatang.",
    ])

    # =========================================================
    # 8. BAB V. IMPLEMENTASI, DEPLOYMENT, DAN PEMELIHARAAN
    # =========================================================
    clear_section_placeholders(doc, "5.1 Rancangan Penggunaan Hasil", "5.2 Deployment")
    p_52 = find_paragraph_by_prefix(doc, "5.2 Deployment")
    insert_paragraphs_before(p_52, [
        "Model terbaik dioperasionalkan sebagai sistem pendukung keputusan bagi Tim Customer Retention & Marketing. Staf memasukkan 19 atribut profil pelanggan pada antarmuka web, sistem menghitung otomatis fitur turunan (AvgMonthlySpend, tenure_group, TotalServices) dan memprosesnya melalui preprocessor.joblib serta best_model.joblib, lalu menghasilkan skor probabilitas churn dan segmentasi tindakan: Risiko Tinggi (>= 50%: intervensi promo kontrak/bundling proaktif), Risiko Sedang (35%–49%: survei kepuasan dan pemantauan berkala), dan Risiko Rendah (< 35%: program loyalitas reguler).",
        "Alur Sistem: [Input Profil 19 Fitur via Streamlit UI] -> [Feature Engineering Otomatis] -> [Pipeline preprocessor.joblib (35 Fitur)] -> [Prediksi best_model.joblib] -> [Skor Probabilitas + Rekomendasi Retensi].",
    ])

    # Tabel 11: Deployment
    t11_data = [
        ("Bentuk implementasi", "Aplikasi web interaktif berbasis dashboard prediksi real-time (prototipe lokal)."),
        ("Teknologi", f"Python {env['python_version']}, Streamlit, scikit-learn {libs['scikit-learn']}, pandas {libs['pandas']}, dan joblib {libs['joblib']}."),
        ("Alur input dan output", "Input: 19 atribut profil pelanggan -> sistem menghitung 3 fitur turunan dan mentransformasikan ke 35 fitur via preprocessor.joblib -> prediksi via best_model.joblib. Output: persentase probabilitas churn, status risiko (Tinggi/Sedang/Rendah), dan rekomendasi retensi spesifik."),
        ("Tautan demo / repositori", "Prototipe lokal tersedia pada berkas deploy/app.py (dijalankan dengan perintah: streamlit run deploy/app.py)."),
    ]
    t11 = orig_tables[11]
    for idx, (k, v) in enumerate(t11_data, start=1):
        set_cell_text(t11.rows[idx].cells[0], k, bold=True)
        set_cell_text(t11.rows[idx].cells[1], v)

    clear_section_placeholders(doc, "5.3 Monitoring dan Maintenance", "5.4 Etika, Privasi, dan Risiko")
    insert_bullets_before(find_paragraph_by_prefix(doc, "5.4 Etika, Privasi, dan Risiko"), [
        ("Pemantauan Data & Concept Drift: ", "Memantau pergeseran distribusi fitur kunci (tenure, MonthlyCharges, AvgMonthlySpend, proporsi Fiber optic, dan Contract) serta perubahan pola perilaku churn secara bulanan/kuartalan."),
        ("Ambang Peringatan Metrik & Retraining: ", "Menetapkan batas peringatan apabila Recall turun di bawah 0,70 atau ROC-AUC di bawah 0,78, serta menjadwalkan pelatihan ulang model setiap 3–6 bulan dengan validasi silang terstratifikasi."),
        ("Penanganan Kegagalan Sistem: ", "Menyematkan SimpleImputer(strategy='median') dan OneHotEncoder(handle_unknown='ignore') di preprocessor.joblib untuk mencegah error akibat input baru/kosong, serta menyimpan versi model sebelumnya untuk mekanisme rollback."),
    ])

    clear_section_placeholders(doc, "5.4 Etika, Privasi, dan Risiko", "BAB VI. KESIMPULAN DAN SARAN")
    insert_bullets_before(find_paragraph_by_prefix(doc, "BAB VI. KESIMPULAN DAN SARAN"), [
        ("Bias Demografis: ", "Atribut SeniorCitizen = 1 memiliki tingkat churn lebih tinggi (41,68%). Model dibatasi hanya untuk penawaran insentif retensi yang menguntungkan pelanggan, bukan pembatasan layanan atau diskriminasi harga, disertai audit keadilan berkala."),
        ("Privasi Data: ", "Pengenal unik customerID telah dihapus dari pemodelan; penerapan produksi wajib dilengkapi kontrol akses berbasis peran dan enkripsi data pelanggan."),
        ("Risiko Kesalahan Prediksi: ", "False Positive (FP = 298) berisiko menimbulkan biaya promo bagi pelanggan loyal dan dimitigasi lewat penawaran bertingkat sesuai probabilitas; False Negative (FN = 79) diminimalkan dengan class_weight='balanced' (Recall 78,88%) serta pemantauan keluhan layanan."),
    ])

    # =========================================================
    # 9. BAB VI. KESIMPULAN DAN SARAN
    # =========================================================
    clear_section_placeholders(doc, "6.1 Kesimpulan", "6.2 Keterbatasan")
    insert_bullets_before(find_paragraph_by_prefix(doc, "6.2 Keterbatasan"), [
        ("Karakteristik & Kualitas Data (RM 1): ", "Dataset Telco Customer Churn terdiri atas 7.043 baris dan 21 kolom tanpa duplikat maupun outlier IQR, dengan 11 nilai kosong pada TotalCharges (tenure = 0) yang dibersihkan menjadi 7.032 baris (73,42% No vs 26,58% Yes)."),
        ("Faktor Paling Berpengaruh (RM 2): ", "Faktor dominan berdasarkan EDA dan Permutation Importance adalah tenure (0,09652), AvgMonthlySpend (0,07252), Fiber optic (0,04313), jenis kontrak Two year (0,04185) / One year (0,01100), MonthlyCharges (0,01610), serta metode pembayaran Electronic check (churn rate 45,29%) dan ketiadaan TechSupport (41,64%)."),
        ("Performa Model Terbaik (RM 3): ", "LogisticRegression_Tuned (C=0.5, solver='liblinear', class_weight='balanced') menjadi model terbaik dengan CV ROC-AUC 0,8490 ± 0,0055 serta skor Testing ROC-AUC 0,8376, Recall 0,7888, F1-Score 0,6101, Precision 0,4975, dan Accuracy 0,7321 tanpa indikasi overfitting."),
    ])

    clear_section_placeholders(doc, "6.2 Keterbatasan", "6.3 Saran Pengembangan")
    insert_bullets_before(find_paragraph_by_prefix(doc, "6.3 Saran Pengembangan"), [
        ("Keterbatasan Atribut: ", "Dataset tidak mencakup log interaksi layanan pelanggan (call center), riwayat gangguan jaringan, maupun promosi kompetitor."),
        ("Trade-off Precision-Recall: ", "Penggunaan class_weight='balanced' menghasilkan Recall tinggi (78,88%) namun Precision masih 49,75% (FP = 298)."),
        ("Lingkup Deployment: ", "Prototipe deploy/app.py masih berjalan secara lokal dan belum terhubung ke basis data CRM produksi secara langsung."),
    ])

    clear_section_placeholders(doc, "6.3 Saran Pengembangan", "DAFTAR PUSTAKA")
    insert_bullets_before(find_paragraph_by_prefix(doc, "DAFTAR PUSTAKA"), [
        ("Kalibrasi Threshold & Biaya Bisnis: ", "Menyesuaikan ambang batas probabilitas berdasarkan perbandingan biaya promosi retensi terhadap nilai umur pelanggan (CLV)."),
        ("Eksplorasi Resampling & Fitur Lanjutan: ", "Menguji metode oversampling seperti SMOTE pada subset Training serta mengintegrasikan data log layanan pelanggan jika tersedia."),
        ("Deployment Cloud & Otomasi Monitoring: ", "Mengemas deploy/app.py ke dalam Docker atau cloud (misalnya Streamlit Community Cloud) disertai pemantauan metrik otomatis setiap 3–6 bulan."),
    ])

    # =========================================================
    # 10. DAFTAR PUSTAKA
    # =========================================================
    clear_section_placeholders(doc, "DAFTAR PUSTAKA", "LAMPIRAN")
    p_lampiran = find_paragraph_by_prefix(doc, "LAMPIRAN")
    insert_paragraphs_before(p_lampiran, [
        "1. BlastChar (IBM Sample Data Sets). (2018). Telco Customer Churn [Dataset]. Kaggle. Diakses pada 28 November 2026 dari https://www.kaggle.com/datasets/blastchar/telco-customer-churn",
        "2. Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., Blondel, M., Prettenhofer, P., Weiss, R., Dubourg, V., Vanderplas, J., Passos, A., Cournapeau, D., Brucher, M., Perrot, M., & Duchesnay, E. (2011). Scikit-learn: Machine Learning in Python. Journal of Machine Learning Research, 12, 2825–2830.",
        "3. McKinney, W. (2010). Data Structures for Statistical Computing in Python. Proceedings of the 9th Python in Science Conference (SciPy), 56–61.",
        "4. Hosmer, D. W., Lemeshow, S., & Sturdivant, R. X. (2013). Applied Logistic Regression (3rd ed.). John Wiley & Sons.",
        "5. Breiman, L. (2001). Random Forests. Machine Learning, 45(1), 5–32.",
        "6. Friedman, J. H. (2001). Greedy Function Approximation: A Gradient Boosting Machine. The Annals of Statistics, 29(5), 1189–1232.",
    ])

    # =========================================================
    # 11. LAMPIRAN A - E
    # =========================================================
    lampiran_updates = [
        (
            "Lampiran A.",
            "Lampiran A. URL dataset, dokumentasi sumber, dan informasi lisensi: "
            "Telco Customer Churn (WA_Fn-UseC_-Telco-Customer-Churn.csv), "
            "URL: https://www.kaggle.com/datasets/blastchar/telco-customer-churn, "
            "Penerbit: BlastChar (IBM Sample Data Sets), "
            "Lisensi: IBM Sample Data License (Public Use for Educational & Analytical Purposes), "
            "Diakses pada: 2026-11-28 (terdokumentasi di catatan_sumber.md).",
        ),
        (
            "Lampiran B.",
            "Lampiran B. Kode program proyek: "
            "01_inspect_data.py (inspeksi data), 02_eda.py (EDA & grafik), 03_preprocessing.py "
            "(pembersihan, feature engineering, split 80:20, dan preprocessor.joblib), "
            "04_modeling_evaluation.py (5-Fold CV, GridSearchCV, evaluasi, best_model.joblib), "
            "deploy/app.py (prototipe Streamlit), dan 05_generate_docx.py (otomasi laporan Word).",
        ),
        (
            "Lampiran C.",
            "Lampiran C. Hasil tambahan grafik dan metrik eksperimen (resolusi 300 dpi di outputs/figures/): "
            "01_distribusi_churn.png, 02_distribusi_numerik.png, 03_churn_by_kategori.png, "
            "04_heatmap_korelasi.png, 05_confusion_matrix.png, 06_roc_curve_comparison.png, "
            "07_feature_importance.png, serta rekapan metrik di outputs/metrics/hasil_evaluasi.json.",
        ),
        (
            "Lampiran D.",
            "Lampiran D. Petunjuk demonstrasi deployment (deploy/app.py): "
            "Pastikan dependensi pada requirements.txt terinstal serta preprocessor.joblib dan best_model.joblib tersedia, "
            "lalu jalankan perintah 'streamlit run deploy/app.py' pada terminal direktori proyek "
            "dan akses antarmuka prediksi di browser melalui http://localhost:8501.",
        ),
        (
            "Lampiran E.",
            "Lampiran E. Pernyataan kontribusi dan orisinalitas pekerjaan individu: "
            "Saya, Abdul Karim Algazali (NIM: 2511532029, Kelas: A, Program Studi S1 Informatika, "
            "Universitas Andalas), menyatakan bahwa seluruh kode analisis, hasil eksperimen, grafik, "
            "dan laporan proyek akhir mata kuliah Pengantar Data Science (DIF61125) ini dikerjakan "
            "secara mandiri dan orisinal pada tanggal 28 November 2026 tanpa menyalin pekerjaan mahasiswa lain.",
        ),
    ]
    for prefix, new_text in lampiran_updates:
        p_lamp = find_paragraph_by_prefix(doc, prefix)
        set_paragraph_text_preserve_format(p_lamp, new_text)

    # =========================================================
    # 12. LEMBAR UMPAN BALIK (Table 14 - Identitas Mahasiswa)
    # =========================================================
    t14 = orig_tables[14]
    set_cell_text(t14.rows[1].cells[0], "Abdul Karim Algazali")
    set_cell_text(t14.rows[1].cells[1], "2511532029")

    doc.save(str(OUTPUT_PATH))
    print(f"Laporan berhasil dibuat: {OUTPUT_PATH.resolve()}")


if __name__ == "__main__":
    main()
