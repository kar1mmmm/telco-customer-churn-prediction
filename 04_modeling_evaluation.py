import ctypes
import json
import os
import platform
import joblib
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_validate

PROCESSED_DIR = os.path.join("outputs", "processed")
METRICS_DIR = os.path.join("outputs", "metrics")
MODELS_DIR = os.path.join("outputs", "models")
FIG_DIR = os.path.join("outputs", "figures")


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def get_total_ram_gb() -> str:
    try:
        mem = MEMORYSTATUSEX()
        mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))
        return f"{mem.ullTotalPhys / (1024 ** 3):.2f} GB"
    except Exception:
        return "Tidak terdeteksi"


def compute_metrics(y_true, y_pred, y_prob) -> dict:
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "tp": int(tp),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
    }


def main():
    os.makedirs(METRICS_DIR, exist_ok=True)
    os.makedirs(MODELS_DIR, exist_ok=True)
    os.makedirs(FIG_DIR, exist_ok=True)
    sns.set_theme(style="whitegrid")

    # 1. Informasi Lingkungan Pengembangan
    env_info = {
        "python_version": platform.python_version(),
        "os": platform.platform(),
        "processor": platform.processor(),
        "cpu_cores_logical": os.cpu_count(),
        "ram_total": get_total_ram_gb(),
        "libraries": {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "scikit-learn": sklearn.__version__,
            "matplotlib": matplotlib.__version__,
            "seaborn": sns.__version__,
            "joblib": joblib.__version__,
        },
    }
    print("=== SPESIFIKASI LINGKUNGAN PENGEMBANGAN ===")
    print(json.dumps(env_info, indent=2))

    # 2. Load data hasil preprocessing
    X_train = pd.read_csv(os.path.join(PROCESSED_DIR, "X_train.csv"))
    X_test = pd.read_csv(os.path.join(PROCESSED_DIR, "X_test.csv"))
    y_train = pd.read_csv(os.path.join(PROCESSED_DIR, "y_train.csv"))["Churn"]
    y_test = pd.read_csv(os.path.join(PROCESSED_DIR, "y_test.csv"))["Churn"]
    print(f"\nData dimuat -> X_train: {X_train.shape}, X_test: {X_test.shape}")

    # 3. Definisi 3 Kandidat Model
    models = {
        "LogisticRegression": LogisticRegression(
            class_weight="balanced", max_iter=1000, random_state=42
        ),
        "RandomForestClassifier": RandomForestClassifier(
            class_weight="balanced", n_estimators=200, random_state=42, n_jobs=-1
        ),
        "HistGradientBoostingClassifier": HistGradientBoostingClassifier(
            class_weight="balanced", random_state=42
        ),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    scoring = ["accuracy", "precision", "recall", "f1", "roc_auc"]

    print("\n=== HASIL 5-FOLD STRATIFIED CROSS-VALIDATION (TRAINING) ===")
    cv_results_summary = {}
    trained_models = {}
    eval_results = {}

    for name, model in models.items():
        cv_res = cross_validate(model, X_train, y_train, cv=cv, scoring=scoring, n_jobs=-1)
        cv_summary = {
            f"cv_{m}_mean": round(float(cv_res[f"test_{m}"].mean()), 4)
            for m in scoring
        }
        cv_summary.update({
            f"cv_{m}_std": round(float(cv_res[f"test_{m}"].std()), 4)
            for m in scoring
        })
        cv_results_summary[name] = cv_summary

        # Fit penuh pada X_train untuk evaluasi Training & Testing
        model.fit(X_train, y_train)
        trained_models[name] = model

        y_train_pred = model.predict(X_train)
        y_train_prob = model.predict_proba(X_train)[:, 1]
        y_test_pred = model.predict(X_test)
        y_test_prob = model.predict_proba(X_test)[:, 1]

        eval_results[name] = {
            "cv_5fold": cv_summary,
            "train": compute_metrics(y_train, y_train_pred, y_train_prob),
            "test": compute_metrics(y_test, y_test_pred, y_test_prob),
        }
        print(
            f"{name:32s} | CV ROC-AUC: {cv_summary['cv_roc_auc_mean']:.4f} (+/- {cv_summary['cv_roc_auc_std']:.4f}) "
            f"| Test ROC-AUC: {eval_results[name]['test']['roc_auc']:.4f} "
            f"| Test F1: {eval_results[name]['test']['f1_score']:.4f} "
            f"| Test Recall: {eval_results[name]['test']['recall']:.4f}"
        )

    # 4. Pilih kandidat model terbaik berdasarkan CV ROC-AUC dan lakukan Hyperparameter Tuning
    best_candidate_name = max(
        cv_results_summary.keys(), key=lambda k: cv_results_summary[k]["cv_roc_auc_mean"]
    )
    print(f"\nKandidat terbaik berdasarkan CV ROC-AUC: {best_candidate_name}")

    param_grids = {
        "LogisticRegression": {
            "C": [0.01, 0.05, 0.1, 0.5, 1.0, 5.0, 10.0],
            "solver": ["lbfgs", "liblinear"],
        },
        "RandomForestClassifier": {
            "n_estimators": [200, 300],
            "max_depth": [6, 10, 14, None],
            "min_samples_split": [2, 5, 10],
            "min_samples_leaf": [1, 2, 4],
        },
        "HistGradientBoostingClassifier": {
            "learning_rate": [0.03, 0.05, 0.1],
            "max_iter": [100, 200, 300],
            "max_leaf_nodes": [15, 31, 63],
            "min_samples_leaf": [20, 40, 60],
            "l2_regularization": [0.0, 0.5, 1.0],
        },
    }

    base_estimators = {
        "LogisticRegression": LogisticRegression(class_weight="balanced", max_iter=1000, random_state=42),
        "RandomForestClassifier": RandomForestClassifier(class_weight="balanced", random_state=42, n_jobs=-1),
        "HistGradientBoostingClassifier": HistGradientBoostingClassifier(class_weight="balanced", random_state=42),
    }

    grid = GridSearchCV(
        estimator=base_estimators[best_candidate_name],
        param_grid=param_grids[best_candidate_name],
        cv=cv,
        scoring="roc_auc",
        n_jobs=-1,
        refit=True,
    )
    grid.fit(X_train, y_train)
    best_model = grid.best_estimator_
    tuned_name = f"{best_candidate_name}_Tuned"

    y_train_pred_t = best_model.predict(X_train)
    y_train_prob_t = best_model.predict_proba(X_train)[:, 1]
    y_test_pred_t = best_model.predict(X_test)
    y_test_prob_t = best_model.predict_proba(X_test)[:, 1]

    # CV lengkap untuk model hasil tuning
    cv_tuned = cross_validate(best_model, X_train, y_train, cv=cv, scoring=scoring, n_jobs=-1)
    cv_tuned_summary = {f"cv_{m}_mean": round(float(cv_tuned[f"test_{m}"].mean()), 4) for m in scoring}
    cv_tuned_summary.update({f"cv_{m}_std": round(float(cv_tuned[f"test_{m}"].std()), 4) for m in scoring})

    eval_results[tuned_name] = {
        "best_params": grid.best_params_,
        "cv_best_roc_auc": round(float(grid.best_score_), 4),
        "cv_5fold": cv_tuned_summary,
        "train": compute_metrics(y_train, y_train_pred_t, y_train_prob_t),
        "test": compute_metrics(y_test, y_test_pred_t, y_test_prob_t),
    }

    print(f"\n=== HASIL HYPERPARAMETER TUNING ({tuned_name}) ===")
    print("Best Params:", grid.best_params_)
    print("Best CV ROC-AUC:", round(float(grid.best_score_), 4))
    print("Train Metrics:", eval_results[tuned_name]["train"])
    print("Test Metrics :", eval_results[tuned_name]["test"])

    # Simpan model terbaik
    best_model_path = os.path.join(MODELS_DIR, "best_model.joblib")
    joblib.dump(best_model, best_model_path)
    print(f"\nModel terbaik disimpan di: {os.path.abspath(best_model_path)}")

    # 5. Top-10 Fitur Paling Berpengaruh (Permutation Importance pada Testing set)
    perm = permutation_importance(
        best_model, X_test, y_test, n_repeats=15, random_state=42, scoring="roc_auc", n_jobs=-1
    )
    feat_imp_df = pd.DataFrame({
        "feature": X_test.columns,
        "importance_mean": perm.importances_mean,
        "importance_std": perm.importances_std,
    }).sort_values("importance_mean", ascending=False)
    top10_features = feat_imp_df.head(10).round(5).to_dict(orient="records")

    print("\n=== TOP 10 FITUR PALING BERPENGARUH (PERMUTATION IMPORTANCE - ROC AUC) ===")
    print(feat_imp_df.head(10).to_string(index=False))

    # 6. Simpan seluruh hasil evaluasi ke JSON
    final_output = {
        "environment": env_info,
        "best_candidate": best_candidate_name,
        "tuned_model_name": tuned_name,
        "models": eval_results,
        "top_10_features": top10_features,
    }
    metrics_path = os.path.join(METRICS_DIR, "hasil_evaluasi.json")
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(final_output, f, indent=2)
    print(f"Hasil evaluasi disimpan di: {os.path.abspath(metrics_path)}")

    # 7. GRAFIK 05: Confusion Matrix Model Terbaik pada Testing Set
    cm = confusion_matrix(y_test, y_test_pred_t)
    fig, ax = plt.subplots(figsize=(6.5, 5.5))
    disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=["No (0)", "Yes (1)"])
    disp.plot(ax=ax, cmap="Blues", values_format="d", colorbar=False)
    ax.grid(False)
    ax.set_title(f"Confusion Matrix - {tuned_name}\n(Testing Set, n={len(y_test)})", fontsize=12, fontweight="bold", pad=12)
    ax.set_xlabel("Prediksi Model", fontsize=11)
    ax.set_ylabel("Label Aktual", fontsize=11)
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "05_confusion_matrix.png"), dpi=300)
    plt.close()

    # 8. GRAFIK 06: Perbandingan Kurva ROC Ketiga Model (+ Tuned)
    fig, ax = plt.subplots(figsize=(8, 6))
    plot_candidates = {
        "LogisticRegression": trained_models["LogisticRegression"],
        "RandomForestClassifier": trained_models["RandomForestClassifier"],
        "HistGradientBoostingClassifier": trained_models["HistGradientBoostingClassifier"],
        tuned_name: best_model,
    }
    for label, mdl in plot_candidates.items():
        y_prob = mdl.predict_proba(X_test)[:, 1]
        fpr, tpr, _ = roc_curve(y_test, y_prob)
        auc_val = roc_auc_score(y_test, y_prob)
        ls = "--" if label == best_candidate_name else "-"
        lw = 2.5 if label == tuned_name else 1.8
        ax.plot(fpr, tpr, linestyle=ls, linewidth=lw, label=f"{label} (AUC = {auc_val:.4f})")

    ax.plot([0, 1], [0, 1], "k:", linewidth=1.2, label="Random Classifier (AUC = 0.5000)")
    ax.set_title("Perbandingan Kurva ROC pada Data Testing", fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel("False Positive Rate (1 - Specificity)", fontsize=11)
    ax.set_ylabel("True Positive Rate (Recall / Sensitivity)", fontsize=11)
    ax.legend(loc="lower right", fontsize=9.5)
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "06_roc_curve_comparison.png"), dpi=300)
    plt.close()

    # 9. GRAFIK 07: Top 10 Fitur Paling Berpengaruh
    top10_df = feat_imp_df.head(10).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 6))
    clean_names = [n.replace("num__", "").replace("cat__", "").replace("bin__", "") for n in top10_df["feature"]]
    ax.barh(clean_names, top10_df["importance_mean"], xerr=top10_df["importance_std"], color="#4C72B0", capsize=3)
    ax.set_title(f"Top 10 Fitur Paling Berpengaruh ({tuned_name})\nBerdasarkan Permutation Importance (ROC-AUC)",
                 fontsize=12, fontweight="bold", pad=12)
    ax.set_xlabel("Penurunan Rata-Rata ROC-AUC", fontsize=11)
    ax.set_ylabel("Fitur", fontsize=11)
    plt.tight_layout()
    plt.savefig(os.path.join(FIG_DIR, "07_feature_importance.png"), dpi=300)
    plt.close()

    print("\nSemua grafik evaluasi berhasil disimpan di:", os.path.abspath(FIG_DIR))


if __name__ == "__main__":
    main()
