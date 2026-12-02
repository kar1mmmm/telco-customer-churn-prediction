(() => {
  "use strict";

  const VPS_BASE_URL = "http://103.87.67.115:8090/karim";
  const IS_LOCAL = ["localhost", "127.0.0.1", ""].includes(window.location.hostname);
  const API_BASE = IS_LOCAL ? `${VPS_BASE_URL}/` : "";

  const STATE = {
    info: null,
    currentSample: null, // { customerID, actual_churn }
    batchRows: [],
    filteredRows: [],
    batchPage: 1,
    batchPageSize: 25,
    selectedCsvFile: null,
  };

  const $ = (id) => document.getElementById(id);

  function showToast(msg, duration = 2600) {
    const el = $("toast");
    el.textContent = stripEmoji(msg);
    el.classList.remove("hidden");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => el.classList.add("hidden"), duration);
  }

  function stripEmoji(str) {
    return String(str ?? "")
      .replace(/(?![\x00-\x7F])[\p{Extended_Pictographic}\u2600-\u27BF\uFE0F\u200D]+/gu, "")
      .replace(/\s+[\u2014\u2013]\s+/g, " - ")
      .replace(/\s{2,}/g, " ")
      .trim();
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function cleanHtml(str) {
    return escapeHtml(stripEmoji(str));
  }

  function pct(val) {
    return val == null ? "-" : `${(val * 100).toFixed(2)}%`;
  }

  function renderConfusionMatrix(containerEl, m) {
    containerEl.innerHTML = `
      <div class="cm-grid">
        <div></div>
        <div class="cm-head">Pred: Tidak Churn</div>
        <div class="cm-head">Pred: Churn</div>

        <div class="cm-head">Aktual:<br/>Tidak Churn</div>
        <div class="cm-cell cm-tn">
          <strong>${m.tn}</strong>
          <span>True Neg (TN)</span>
        </div>
        <div class="cm-cell cm-fp">
          <strong>${m.fp}</strong>
          <span>False Pos (FP)</span>
        </div>

        <div class="cm-head">Aktual:<br/>Churn</div>
        <div class="cm-cell cm-fn">
          <strong>${m.fn}</strong>
          <span>False Neg (FN)</span>
        </div>
        <div class="cm-cell cm-tp">
          <strong>${m.tp}</strong>
          <span>True Pos (TP)</span>
        </div>
      </div>
    `;
  }

  function renderMetricsStrip(containerEl, m) {
    const items = [
      { label: "Accuracy", val: pct(m.accuracy) },
      { label: "Precision", val: pct(m.precision) },
      { label: "Recall (Churn)", val: pct(m.recall) },
      { label: "F1-Score", val: pct(m.f1_score) },
      { label: "ROC-AUC", val: m.roc_auc != null ? m.roc_auc.toFixed(4) : "-" },
      { label: "Total Diuji", val: m.total.toLocaleString("id-ID") },
    ];
    containerEl.innerHTML = items
      .map(
        (it) => `
      <div class="metric-box">
        <div class="metric-box-label">${it.label}</div>
        <div class="metric-box-val">${it.val}</div>
      </div>
    `
      )
      .join("");
  }

  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      document.querySelectorAll(".nav-tab").forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-selected", b === btn ? "true" : "false");
      });
      document.querySelectorAll(".tab-panel").forEach((p) => {
        p.classList.toggle("active", p.id === `tab-${target}`);
      });
    });
  });

  function syncServiceDependencies() {
    const phone = $("PhoneService").value;
    const multi = $("MultipleLines");
    if (phone === "No") {
      multi.value = "No phone service";
      multi.disabled = true;
    } else {
      multi.disabled = false;
      if (multi.value === "No phone service") multi.value = "No";
    }

    const internet = $("InternetService").value;
    document.querySelectorAll(".internet-addon").forEach((sel) => {
      if (internet === "No") {
        sel.value = "No internet service";
        sel.disabled = true;
      } else {
        sel.disabled = false;
        if (sel.value === "No internet service") sel.value = "No";
      }
    });
  }

  function syncTotalCharges() {
    if (!$("autoTotal").checked) return;
    const tenure = Math.max(parseInt($("tenure").value, 10) || 0, 1);
    const monthly = parseFloat($("MonthlyCharges").value) || 0;
    $("TotalCharges").value = (tenure * monthly).toFixed(2);
  }

  function setFormData(data) {
    $("autoTotal").checked = false;
    Object.entries(data).forEach(([key, val]) => {
      const el = $(key);
      if (el) el.value = String(val);
    });
    $("tenureVal").textContent = $("tenure").value;
    syncServiceDependencies();
  }

  function getFormPayload() {
    const fields = [
      "gender", "SeniorCitizen", "Partner", "Dependents", "tenure",
      "PhoneService", "MultipleLines", "InternetService",
      "OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport",
      "StreamingTV", "StreamingMovies", "Contract", "PaperlessBilling",
      "PaymentMethod", "MonthlyCharges", "TotalCharges",
    ];
    const payload = {};
    fields.forEach((f) => {
      const el = $(f);
      let val = el.value;
      if (f === "SeniorCitizen" || f === "tenure") val = parseInt(val, 10);
      if (f === "MonthlyCharges" || f === "TotalCharges") val = parseFloat(val);
      payload[f] = val;
    });
    payload.threshold = parseFloat($("singleThreshold").value);
    return payload;
  }

  $("PhoneService").addEventListener("change", syncServiceDependencies);
  $("InternetService").addEventListener("change", syncServiceDependencies);
  $("tenure").addEventListener("input", () => {
    $("tenureVal").textContent = $("tenure").value;
    syncTotalCharges();
  });
  $("MonthlyCharges").addEventListener("input", syncTotalCharges);
  $("autoTotal").addEventListener("change", syncTotalCharges);
  $("singleThreshold").addEventListener("input", () => {
    const th = parseFloat($("singleThreshold").value);
    $("singleThresholdVal").textContent = th.toFixed(2);
    updateThresholdTick(th);
  });

  $("btnResetForm").addEventListener("click", () => {
    clearSampleInfo();
    $("singleForm").reset();
    $("tenureVal").textContent = "6";
    $("singleThresholdVal").textContent = "0.50";
    $("autoTotal").checked = true;
    syncServiceDependencies();
    syncTotalCharges();
    updateThresholdTick(0.5);
    runSinglePrediction();
  });

  function updateThresholdTick(threshold) {
    const clamped = Math.max(0, Math.min(1, threshold));
    const tick = $("thresholdMarker");
    if (tick) {
      tick.style.left = `${(clamped * 100).toFixed(1)}%`;
      tick.title = `Decision Threshold: ${clamped.toFixed(2)}`;
    }
  }

  function renderSingleResult(res) {
    const prob = Math.max(0, Math.min(1, res.probability));
    const colorMap = {
      high: "var(--danger)",
      medium: "var(--warning)",
      low: "var(--success)",
    };
    const activeColor = colorMap[res.risk_code] || "var(--accent)";

    const barFill = $("probBarFill");
    barFill.style.width = `${(prob * 100).toFixed(2)}%`;
    barFill.style.backgroundColor = activeColor;
    updateThresholdTick(res.threshold);

    $("probPct").textContent = `${res.probability_pct.toFixed(2)}%`;
    $("probPct").style.color = activeColor;
    $("predLabel").textContent = `Prediksi: ${stripEmoji(res.prediction_label)}`;

    const badge = $("riskBadge");
    badge.className = `badge badge-${res.risk_code}`;
    badge.textContent = `Risiko ${stripEmoji(res.risk_level)}`;

    // Ground truth comparison if testing a dataset sample
    const gtEl = $("groundTruthCompare");
    if (STATE.currentSample) {
      const actualIsChurn = STATE.currentSample.actual_churn === "Yes";
      const predIsChurn = res.prediction === 1;
      const isMatch = actualIsChurn === predIsChurn;
      gtEl.className = `gt-compare ${isMatch ? "match" : "mismatch"}`;
      gtEl.innerHTML = isMatch
        ? `Sesuai label aktual (${actualIsChurn ? "Churn" : "Tidak Churn"})`
        : `Tidak sesuai label aktual (data aktual: <strong>${actualIsChurn ? "Churn" : "Tidak Churn"}</strong>)`;
    } else {
      gtEl.className = "gt-compare hidden";
    }

    // Engineered features
    const fe = res.engineered_features;
    $("feAvgSpend").textContent = `$${fe.AvgMonthlySpend.toFixed(2)}`;
    $("feTenureGroup").textContent = fe.tenure_group.replace("_bln", " bln");
    $("feTotalServices").textContent = `${fe.TotalServices} aktif`;

    // Local feature contributions
    const contribEl = $("contribList");
    if (!res.contributions || res.contributions.length === 0) {
      contribEl.innerHTML = `<p class="empty-note">Tidak ada kontribusi fitur signifikan.</p>`;
    } else {
      const maxAbs = Math.max(...res.contributions.map((c) => Math.abs(c.contribution)), 0.01);
      contribEl.innerHTML = res.contributions
        .slice(0, 8)
        .map((c) => {
          const widthPct = Math.min(100, (Math.abs(c.contribution) / maxAbs) * 100);
          const dir = c.contribution > 0 ? "up" : "down";
          const sign = c.contribution > 0 ? "+" : "";
          return `
            <div class="contrib-item" title="${cleanHtml(c.feature)}">
              <span class="contrib-name">${cleanHtml(c.label)}</span>
              <div class="contrib-bar-track">
                <div class="contrib-bar-fill ${dir}" style="width: ${widthPct.toFixed(1)}%"></div>
              </div>
              <span class="contrib-val ${dir}">${sign}${c.contribution.toFixed(3)}</span>
            </div>
          `;
        })
        .join("");
    }

    const recEl = $("recList");
    recEl.innerHTML = res.recommendations
      .map(
        (r) => `
      <div class="rec-item ${escapeHtml(r.priority)}">
        <strong>${cleanHtml(r.title)}</strong>
        <span>${cleanHtml(r.detail)}</span>
      </div>
    `
      )
      .join("");
  }

  async function runSinglePrediction() {
    const btn = $("btnPredict");
    btn.disabled = true;
    try {
      const payload = getFormPayload();
      const resp = await fetch(`${API_BASE}api/predict`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!resp.ok) {
        const err = await resp.json();
        throw new Error(err.detail || "Gagal menjalankan prediksi");
      }
      const data = await resp.json();
      renderSingleResult(data);
    } catch (err) {
      showToast(`Gagal: ${err.message}`);
    } finally {
      btn.disabled = false;
    }
  }

  $("singleForm").addEventListener("submit", (e) => {
    e.preventDefault();
    runSinglePrediction();
  });

  function clearSampleInfo() {
    STATE.currentSample = null;
    $("sampleBanner").classList.add("hidden");
    $("groundTruthCompare").classList.add("hidden");
  }

  $("btnClearSample").addEventListener("click", clearSampleInfo);

  $("btnRandomSample").addEventListener("click", async () => {
    const filter = $("sampleFilter").value;
    try {
      const resp = await fetch(`${API_BASE}api/sample?actual_churn=${encodeURIComponent(filter)}&source=test`);
      if (!resp.ok) throw new Error("Gagal mengambil sampel");
      const sample = await resp.json();
      STATE.currentSample = {
        customerID: sample.customerID,
        actual_churn: sample.actual_churn,
      };
      setFormData(sample.data);
      $("sampleCustomerId").textContent = sample.customerID;
      $("sampleActualLabel").textContent = sample.actual_churn === "Yes" ? "Churn (Yes)" : "Tidak Churn (No)";
      $("sampleBanner").classList.remove("hidden");
      showToast(`Sampel ${sample.customerID} dimuat dari Testing Set`);
      await runSinglePrediction();
    } catch (err) {
      showToast(`Gagal: ${err.message}`);
    }
  });

  $("batchThreshold").addEventListener("input", () => {
    $("batchThresholdVal").textContent = parseFloat($("batchThreshold").value).toFixed(2);
  });

  function renderBatchResponse(data) {
    $("batchResultsArea").classList.remove("hidden");
    const s = data.summary;

    $("batchKpiGrid").innerHTML = `
      <div class="kpi-card">
        <div class="kpi-label">Total Pelanggan Diuji</div>
        <div class="kpi-value">${s.total_tested.toLocaleString("id-ID")}</div>
        <div class="kpi-sub">Threshold: ${s.threshold.toFixed(2)}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Prediksi Churn</div>
        <div class="kpi-value kpi-value-danger">${s.predicted_churn.toLocaleString("id-ID")}</div>
        <div class="kpi-sub">${s.churn_rate_pct.toFixed(2)}% dari total</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Prediksi Tidak Churn</div>
        <div class="kpi-value kpi-value-success">${s.predicted_stay.toLocaleString("id-ID")}</div>
        <div class="kpi-sub">${(100 - s.churn_rate_pct).toFixed(2)}% dari total</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Rata-rata Probabilitas</div>
        <div class="kpi-value">${s.avg_probability_pct.toFixed(2)}%</div>
        <div class="kpi-sub">Probabilitas churn rata-rata</div>
      </div>
    `;

    const evalCard = $("batchEvalCard");
    if (data.evaluation) {
      evalCard.classList.remove("hidden");
      renderMetricsStrip($("batchMetricsStrip"), data.evaluation);
      renderConfusionMatrix($("batchConfusionMatrix"), data.evaluation);
    } else {
      evalCard.classList.add("hidden");
    }

    STATE.batchRows = data.rows || [];
    STATE.batchPage = 1;
    applyBatchTableFilters();
  }

  function applyBatchTableFilters() {
    const q = $("tableSearch").value.trim().toLowerCase();
    const filter = $("tableFilter").value;

    STATE.filteredRows = STATE.batchRows.filter((r) => {
      if (filter === "churn" && r.prediction !== "Churn") return false;
      if (filter === "stay" && r.prediction !== "Tidak Churn") return false;
      if (filter === "wrong" && r.is_correct !== false) return false;
      if (q) {
        const hay = `${r.customerID} ${r.Contract} ${r.InternetService}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    STATE.batchPage = 1;
    renderBatchTablePage();
  }

  function renderBatchTablePage() {
    const total = STATE.filteredRows.length;
    const totalPages = Math.max(1, Math.ceil(total / STATE.batchPageSize));
    STATE.batchPage = Math.min(STATE.batchPage, totalPages);

    const start = (STATE.batchPage - 1) * STATE.batchPageSize;
    const slice = STATE.filteredRows.slice(start, start + STATE.batchPageSize);

    $("tableCountInfo").textContent = `Menampilkan ${slice.length} dari ${total.toLocaleString("id-ID")} baris`;

    const tbody = $("batchTableBody");
    if (slice.length === 0) {
      tbody.innerHTML = `<tr><td colspan="10" style="text-align:center; padding: 24px; color: var(--text-muted);">Tidak ada data yang cocok dengan filter.</td></tr>`;
    } else {
      tbody.innerHTML = slice
        .map((r) => {
          const isChurn = r.prediction === "Churn";
          const barColor = isChurn ? "var(--danger)" : "var(--success)";
          const actualCell = r.actual ? cleanHtml(r.actual) : `<span class="muted-xs">-</span>`;
          let statusCell = `<span class="muted-xs">-</span>`;
          if (typeof r.is_correct === "boolean") {
            statusCell = r.is_correct
              ? `<span class="badge badge-low">Sesuai</span>`
              : `<span class="badge badge-high">Meleset</span>`;
          }
          return `
            <tr>
              <td class="mono">${r.row_index}</td>
              <td class="mono"><strong>${cleanHtml(r.customerID)}</strong></td>
              <td class="mono">${r.tenure} bln</td>
              <td>${cleanHtml(r.Contract)}</td>
              <td>${cleanHtml(r.InternetService)}</td>
              <td class="mono">$${r.MonthlyCharges.toFixed(2)}</td>
              <td>
                <div class="prob-cell">
                  <div class="prob-mini-track">
                    <div class="prob-mini-fill" style="width:${r.probability_pct}%; background:${barColor};"></div>
                  </div>
                  <span class="mono">${r.probability_pct.toFixed(1)}%</span>
                </div>
              </td>
              <td><span class="badge ${isChurn ? "badge-high" : "badge-low"}">${cleanHtml(r.prediction)}</span></td>
              <td>${actualCell}</td>
              <td>${statusCell}</td>
            </tr>
          `;
        })
        .join("");
    }

    $("paginationBar").innerHTML = `
      <span>Halaman ${STATE.batchPage} dari ${totalPages}</span>
      <div class="pagination-btns">
        <button type="button" class="btn btn-secondary btn-sm" id="btnPrevPage" ${STATE.batchPage <= 1 ? "disabled" : ""}>Sebelumnya</button>
        <button type="button" class="btn btn-secondary btn-sm" id="btnNextPage" ${STATE.batchPage >= totalPages ? "disabled" : ""}>Berikutnya</button>
      </div>
    `;

    $("btnPrevPage").addEventListener("click", () => {
      if (STATE.batchPage > 1) {
        STATE.batchPage--;
        renderBatchTablePage();
      }
    });
    $("btnNextPage").addEventListener("click", () => {
      if (STATE.batchPage < totalPages) {
        STATE.batchPage++;
        renderBatchTablePage();
      }
    });
  }

  $("tableSearch").addEventListener("input", applyBatchTableFilters);
  $("tableFilter").addEventListener("change", applyBatchTableFilters);

  $("btnRunDatasetTest").addEventListener("click", async () => {
    const btn = $("btnRunDatasetTest");
    btn.disabled = true;
    btn.textContent = "Memproses pengujian...";
    try {
      const payload = {
        mode: $("batchMode").value,
        sample_size: parseInt($("batchSampleSize").value, 10),
        threshold: parseFloat($("batchThreshold").value),
        seed: 42,
      };
      const resp = await fetch(`${API_BASE}api/test-dataset`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!resp.ok) {
        const err = await resp.json();
        throw new Error(err.detail || "Gagal menjalankan pengujian dataset");
      }
      const data = await resp.json();
      renderBatchResponse(data);
      showToast(`Pengujian selesai (${data.summary.total_tested} pelanggan)`);
    } catch (err) {
      showToast(`Gagal: ${err.message}`);
    } finally {
      btn.disabled = false;
      btn.textContent = "Jalankan Pengujian Dataset";
    }
  });

  // CSV Dropzone & Upload
  const csvInput = $("csvFileInput");
  const dropzone = $("csvDropzone");

  function setCsvFile(file) {
    if (!file) return;
    STATE.selectedCsvFile = file;
    $("csvFileName").textContent = `${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
    $("btnUploadCsv").disabled = false;
  }

  csvInput.addEventListener("change", () => setCsvFile(csvInput.files[0]));
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    if (e.dataTransfer.files.length > 0) setCsvFile(e.dataTransfer.files[0]);
  });

  $("btnUploadCsv").addEventListener("click", async () => {
    if (!STATE.selectedCsvFile) return;
    const btn = $("btnUploadCsv");
    btn.disabled = true;
    btn.textContent = "Memproses berkas CSV...";
    try {
      const formData = new FormData();
      formData.append("file", STATE.selectedCsvFile);
      formData.append("threshold", $("batchThreshold").value);
      const resp = await fetch(`${API_BASE}api/predict-batch`, { method: "POST", body: formData });
      if (!resp.ok) {
        const err = await resp.json();
        throw new Error(err.detail || "Gagal memproses CSV");
      }
      const data = await resp.json();
      renderBatchResponse(data);
      showToast(`Berkas CSV selesai diproses (${data.summary.total_tested} baris)`);
    } catch (err) {
      showToast(`Gagal: ${err.message}`);
    } finally {
      btn.disabled = false;
      btn.textContent = "Proses Berkas CSV";
    }
  });

  $("btnDownloadCsv").addEventListener("click", () => {
    if (STATE.filteredRows.length === 0) return;
    const headers = [
      "customerID", "tenure", "Contract", "InternetService",
      "MonthlyCharges", "TotalCharges", "probability_pct",
      "prediction", "risk_level", "actual", "is_correct",
    ];
    const lines = [headers.join(",")];
    STATE.filteredRows.forEach((r) => {
      const vals = headers.map((h) => {
        const v = r[h] == null ? "" : String(r[h]);
        return v.includes(",") ? `"${v}"` : v;
      });
      lines.push(vals.join(","));
    });
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "hasil_prediksi_churn.csv";
    a.click();
    URL.revokeObjectURL(url);
  });

  let labDebounce = null;
  async function updateThresholdLab(th) {
    $("labThresholdDisplay").textContent = th.toFixed(2);
    try {
      const resp = await fetch(`${API_BASE}api/threshold-eval?threshold=${th.toFixed(2)}`);
      if (!resp.ok) return;
      const data = await resp.json();
      renderMetricsStrip($("labMetricsStrip"), data);
      renderConfusionMatrix($("labConfusionMatrix"), data);
    } catch (err) {
      console.error(err);
    }
  }

  $("labThresholdSlider").addEventListener("input", () => {
    const th = parseFloat($("labThresholdSlider").value);
    $("labThresholdDisplay").textContent = th.toFixed(2);
    clearTimeout(labDebounce);
    labDebounce = setTimeout(() => updateThresholdLab(th), 75);
  });

  function renderEvalOverview(info) {
    const metrics = info.metrics || {};
    const models = metrics.models || {};
    const tunedName = metrics.tuned_model_name || "";

    const tbody = $("modelCompBody");
    tbody.innerHTML = Object.entries(models)
      .map(([name, m]) => {
        const isBest = name === tunedName;
        const cvAuc = m.cv_5fold?.cv_roc_auc_mean;
        const t = m.test || {};
        return `
          <tr class="${isBest ? "row-highlight" : ""}">
            <td>
              ${cleanHtml(name)}
              ${isBest ? `<span class="badge badge-info" style="margin-left:6px;">Terpilih</span>` : ""}
            </td>
            <td class="mono">${cvAuc != null ? cvAuc.toFixed(4) : "-"}</td>
            <td class="mono"><strong>${t.roc_auc != null ? t.roc_auc.toFixed(4) : "-"}</strong></td>
            <td class="mono">${t.f1_score != null ? t.f1_score.toFixed(4) : "-"}</td>
            <td class="mono">${t.recall != null ? t.recall.toFixed(4) : "-"}</td>
            <td class="mono">${t.accuracy != null ? t.accuracy.toFixed(4) : "-"}</td>
          </tr>
        `;
      })
      .join("");

    const top10 = metrics.top_10_features || [];
    const maxImp = Math.max(...top10.map((f) => f.importance_mean), 0.01);
    $("featImpList").innerHTML = top10
      .map((f) => {
        const clean = f.feature.replace(/^num__|^cat__|^bin__/, "");
        const w = (f.importance_mean / maxImp) * 100;
        return `
          <div class="feat-imp-row">
            <span class="contrib-name" title="${cleanHtml(clean)}">${cleanHtml(clean)}</span>
            <div class="feat-imp-bar-track">
              <div class="feat-imp-bar-fill" style="width:${w.toFixed(1)}%"></div>
            </div>
            <span class="mono" style="text-align:right; font-size:0.75rem;">${f.importance_mean.toFixed(4)}</span>
          </div>
        `;
      })
      .join("");

    const gallery = $("figuresGallery");
    gallery.innerHTML = (info.figures || [])
      .map(
        (fig) => `
      <div class="figure-card" data-url="${escapeHtml(API_BASE + fig.url)}" data-title="${cleanHtml(fig.title)}">
        <img src="${escapeHtml(API_BASE + fig.url)}" alt="${cleanHtml(fig.title)}" loading="lazy" />
        <div class="figure-caption">${cleanHtml(fig.title)}</div>
      </div>
    `
      )
      .join("");

    gallery.querySelectorAll(".figure-card").forEach((card) => {
      card.addEventListener("click", () => {
        $("lightboxImg").src = card.dataset.url;
        $("lightboxTitle").textContent = card.dataset.title;
        $("lightboxModal").classList.remove("hidden");
      });
    });
  }

  function closeLightbox() {
    $("lightboxModal").classList.add("hidden");
  }
  $("lightboxClose").addEventListener("click", closeLightbox);
  $("lightboxBackdrop").addEventListener("click", closeLightbox);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeLightbox();
  });

  async function init() {
    syncServiceDependencies();
    syncTotalCharges();
    updateThresholdTick(0.5);

    try {
      const resp = await fetch(`${API_BASE}api/info`);
      if (!resp.ok) throw new Error("Gagal memuat info model");
      const info = await resp.json();
      STATE.info = info;

      const proj = info.project || {};
      $("projectSubtitle").textContent = [stripEmoji(proj.title), stripEmoji(proj.author)]
        .filter(Boolean)
        .join(" | ");
      $("modelBadge").textContent = `Model: ${stripEmoji(proj.model_name)}`;
      const tunedMetrics = info.metrics?.models?.[proj.model_name]?.test;
      if (tunedMetrics) {
        $("aucBadge").textContent = `ROC-AUC: ${tunedMetrics.roc_auc.toFixed(4)} | Recall: ${(tunedMetrics.recall * 100).toFixed(1)}%`;
      }

      const presetWrap = $("presetButtons");
      presetWrap.innerHTML = (info.presets || [])
        .map(
          (p) => `
        <button type="button" class="preset-btn ${escapeHtml(p.badge || "")}" data-preset="${escapeHtml(p.id)}" title="${cleanHtml(p.description)}">
          ${cleanHtml(p.name)}
        </button>
      `
        )
        .join("");

      presetWrap.querySelectorAll(".preset-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const preset = info.presets.find((p) => p.id === btn.dataset.preset);
          if (!preset) return;
          clearSampleInfo();
          setFormData(preset.data);
          showToast(`Skenario dimuat: ${stripEmoji(preset.name)}`);
          runSinglePrediction();
        });
      });

      renderEvalOverview(info);
      await Promise.all([runSinglePrediction(), updateThresholdLab(0.5)]);
    } catch (err) {
      showToast(`Gagal menginisialisasi: ${err.message}`);
    }
  }

  init();
})();
