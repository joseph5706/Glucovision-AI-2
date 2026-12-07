(() => {
  const API_BASE = (window.GLUCO_API_BASE || "").replace(/\/$/, "") ||
    ((location.hostname === "localhost" || location.hostname === "127.0.0.1" || location.protocol === "file:") ? "http://127.0.0.1:8000" : "");
  const $ = (id) => document.getElementById(id);
  const state = { source: "sample", file: null, columns: [], lastResult: null, busy: false, entered: false, phone: "", dexcomDemo: false };
  let toastTimer;


  function enterWorkspace(label) {
    state.entered = true; $("authScreen").classList.add("auth-hidden"); $("accountChip").textContent = `${label} · Exit`;
    if (API_BASE) fetch(`${API_BASE}/api/health`).then(r => { if (!r.ok) throw new Error(); return r.json(); }).then(() => runAnalysis()).catch(() => toast("API not reachable yet. Check the backend deployment."));
    else toast("Demo workspace opened. Configure the API URL to run analysis.");
  }
  $("phoneForm").addEventListener("submit", e => { e.preventDefault(); const phone=$("phoneNumber").value.trim(); if(!/^\d{10}$/.test(phone)){toast("Enter a valid 10-digit mobile number.");return;} state.phone=phone; $("phoneForm").hidden=true; $("otpForm").hidden=false; $("authTitle").innerHTML="One quick demo<br>verification step."; $("authIntro").textContent=`A real SMS will not be sent to +91 ${phone}. Enter any six digits to continue.`; $("otpCode").focus(); });
  $("otpForm").addEventListener("submit", e => { e.preventDefault(); if(!/^\d{6}$/.test($("otpCode").value.trim())){toast("Enter any six digits for this demo.");return;} enterWorkspace(`+91 ${state.phone}`); });
  $("backToPhone").addEventListener("click",()=>{$("otpForm").hidden=true;$("phoneForm").hidden=false;$("authTitle").innerHTML="Your glucose journey,<br>made clearer.";$("authIntro").textContent="Sign in with a phone number or continue as a guest to explore the research dashboard.";});
  $("guestLogin").addEventListener("click",()=>enterWorkspace("Guest session"));
  $("accountChip").addEventListener("click",()=>{state.entered=false;$("authScreen").classList.remove("auth-hidden");$("phoneForm").hidden=false;$("otpForm").hidden=true;$("phoneNumber").value="";$("otpCode").value="";$("authTitle").innerHTML="Your glucose journey,<br>made clearer.";$("authIntro").textContent="Sign in with a phone number or continue as a guest to explore the research dashboard.";});
  $("dexcomConnect").addEventListener("click",()=>{state.dexcomDemo=true;$("dexcomDot").classList.add("connected");$("dexcomStatus").textContent="Demo connected";$("dexcomSync").textContent=`Demo connection preview · ${new Date().toLocaleString()}`;$("dexcomConnect").textContent="Demo connection active";$("dexcomDisconnect").hidden=false;toast("Demo only: no Dexcom account or live CGM data was accessed.");});
  $("dexcomDisconnect").addEventListener("click",()=>{state.dexcomDemo=false;$("dexcomDot").classList.remove("connected");$("dexcomStatus").textContent="Not connected";$("dexcomSync").textContent="No device data has been synchronized.";$("dexcomConnect").textContent="Preview connection";$("dexcomDisconnect").hidden=true;});

  function toast(message) {
    const el = $("toast");
    el.textContent = message;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 3800);
  }
  function setBusy(busy) {
    state.busy = busy;
    $("loadingOverlay").hidden = !busy;
  }
  function setSource(source) {
    state.source = source;
    document.querySelectorAll(".source-option").forEach((button) => {
      const active = button.dataset.source === source;
      button.classList.toggle("active", active);
      button.setAttribute("aria-pressed", String(active));
    });
    $("uploadArea").hidden = source !== "upload";
    if (source === "sample") runAnalysis();
    else if (!state.file) toast("Choose a CGM CSV file to continue.");
  }
  function fillSelect(selectId, columns, selected, optional = false, noTime = false) {
    const select = $(selectId);
    select.innerHTML = "";
    if (optional) {
      const opt = document.createElement("option");
      opt.value = ""; opt.textContent = "Not available"; select.appendChild(opt);
    }
    if (noTime) {
      const opt = document.createElement("option");
      opt.value = ""; opt.textContent = "No timestamp (use row order)"; select.appendChild(opt);
    }
    columns.forEach((column) => {
      const opt = document.createElement("option");
      opt.value = column; opt.textContent = column;
      if (column === selected) opt.selected = true;
      select.appendChild(opt);
    });
    if (!selected && (optional || noTime)) select.value = "";
  }
  async function inspectFile(file) {
    state.file = file;
    $("fileName").textContent = file ? file.name : "No file selected";
    if (!file) { $("mappingFields").hidden = true; return; }
    if (!API_BASE) { toast("Set your Python API URL in config.js before uploading a CSV."); return; }
    const body = new FormData(); body.append("file", file);
    try {
      const response = await fetch(`${API_BASE}/api/columns`, { method: "POST", body });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not inspect CSV.");
      state.columns = data.columns || [];
      const s = data.suggestions || {};
      fillSelect("timeCol", state.columns, s.timestamp, false, true);
      fillSelect("glucoseCol", state.columns, s.glucose || state.columns[0]);
      fillSelect("insulinCol", state.columns, s.insulin, true);
      fillSelect("carbsCol", state.columns, s.carbs, true);
      $("mappingFields").hidden = false;
      toast("CSV loaded. Confirm the column mapping, then run analysis.");
    } catch (error) { toast(error.message); }
  }
  function getRangeValues() {
    const range = $("rangeSelect").value;
    return { range_name: range, custom_low: $("customLow").value || 70, custom_high: $("customHigh").value || 180 };
  }
  async function runAnalysis() {
    if (state.busy) return;
    if (state.source === "upload" && !state.file) { toast("Please choose a CSV file first."); return; }
    if (!API_BASE) { toast("Python API URL is not configured. See config.js and README.md."); return; }
    const form = new FormData();
    form.append("source", state.source);
    form.append("interval", $("interval").value);
    form.append("model_name", $("model").value);
    Object.entries(getRangeValues()).forEach(([key, value]) => form.append(key, value));
    if (state.source === "upload") {
      form.append("file", state.file);
      form.append("time_col", $("timeCol").value);
      form.append("glucose_col", $("glucoseCol").value);
      form.append("insulin_col", $("insulinCol").value);
      form.append("carbs_col", $("carbsCol").value);
    }
    setBusy(true);
    try {
      const response = await fetch(`${API_BASE}/api/analyze`, { method: "POST", body: form });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Analysis failed.");
      state.lastResult = data;
      render(data);
      toast("Analysis completed successfully.");
    } catch (error) {
      toast(error.message || "Could not connect to the GlucoVision API.");
    } finally { setBusy(false); }
  }
  function setText(id, value) { $(id).textContent = value == null ? "—" : value; }
  function statusClass(key) { return key === "low" ? "low" : key === "high" ? "high" : "normal"; }
  function render(data) {
    const o = data.overview, f30 = data.forecasts["30"], f60 = data.forecasts["60"], meta = data.meta;
    setText("currentValue", o.latest.toFixed(1));
    setText("currentStatus", o.status);
    $("currentStatus").className = `status-chip ${statusClass(o.statusKey)}`;
    setText("timeInRange", o.timeInRange.toFixed(1));
    $("tirProgress").style.width = `${Math.max(0, Math.min(100, o.timeInRange))}%`;
    setText("meanGlucose", `${o.mean.toFixed(1)}`);
    setText("gmi", o.gmi.toFixed(2));
    setText("rangeCount", o.rangeCount.toLocaleString());
    setText("rangePercent", `${o.rangePercent.toFixed(1)}%`);
    setText("updatedAt", `Updated ${meta.updated}`);
    setText("modelTag", `${meta.model.toUpperCase()} · ${meta.interval}-MIN CGM`);
    setText("readingCount", meta.count.toLocaleString());
    setText("forecast30", f30.value.toFixed(1));
    setText("forecast60", f60.value.toFixed(1));
    setText("forecast30Status", f30.status.label);
    setText("forecast60Status", f60.status.label);
    setText("rmse30", f30.rmse.toFixed(2)); setText("mae30", f30.mae.toFixed(2));
    setText("rmse60", f60.rmse.toFixed(2)); setText("mae60", f60.mae.toFixed(2));
    setText("modeLine", meta.demoMode ? "DEMO MODE · Generated sample data, not a real patient's CGM record." : `UPLOADED DATA · ${meta.count.toLocaleString()} cleaned readings · ${meta.timestampStart} to ${meta.timestampEnd}`);
    drawChart(data.trend || []);
    renderFeatures(data.features || []);
    renderMetrics(data.metrics || []);
    renderRecent(data.recent || []);
    renderAlerts(f30, f60);
    if (meta.warnings && meta.warnings.length) toast(meta.warnings.join(" "));
  }
  function drawChart(points) {
    const host = $("glucoseChart");
    if (!points.length) { host.innerHTML = '<div class="chart-placeholder">No trend data available.</div>'; return; }
    const width = 820, height = 250, left = 42, right = 12, top = 13, bottom = 25;
    const values = points.map(p => p.value);
    const min = Math.min(40, Math.floor(Math.min(...values) / 10) * 10 - 10);
    const max = Math.max(210, Math.ceil(Math.max(...values) / 10) * 10 + 10);
    const x = i => left + (i / Math.max(1, points.length - 1)) * (width - left - right);
    const y = v => top + ((max - v) / (max - min)) * (height - top - bottom);
    const polyline = points.map((p, i) => `${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join(" ");
    const area = `${left},${height-bottom} ${polyline} ${width-right},${height-bottom}`;
    const gridValues = [70, 100, 140, 180].filter(v => v >= min && v <= max);
    const grid = gridValues.map(v => `<line x1="${left}" y1="${y(v)}" x2="${width-right}" y2="${y(v)}" stroke="rgba(220,225,255,.12)" stroke-dasharray="4 6"/><text x="${left-9}" y="${y(v)+4}" fill="#85899b" text-anchor="end" font-size="10">${v}</text>`).join("");
    const bandY = y(180), bandH = y(70) - y(180);
    const xLabels = [0, Math.floor((points.length - 1) / 2), points.length - 1].map(i => `<text x="${x(i)}" y="${height-5}" fill="#85899b" text-anchor="${i===0?'start':i===points.length-1?'end':'middle'}" font-size="10">${escapeHtml(points[i].timestamp)}</text>`).join("");
    host.innerHTML = `<svg viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" aria-label="Glucose history line chart"><defs><linearGradient id="glucoseFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stop-color="#8ce4cf" stop-opacity=".22"/><stop offset="100%" stop-color="#8ce4cf" stop-opacity="0"/></linearGradient></defs><rect x="${left}" y="${bandY}" width="${width-left-right}" height="${bandH}" fill="rgba(154,133,255,.075)"/>${grid}<polygon points="${area}" fill="url(#glucoseFill)"/><polyline points="${polyline}" fill="none" stroke="#8ce4cf" stroke-width="2.7" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>${xLabels}</svg>`;
  }
  function renderFeatures(features) {
    const host = $("featureList");
    if (!features.length) { host.innerHTML = '<div class="empty-state">Feature importance is unavailable for this estimator.</div>'; return; }
    const max = Math.max(...features.map(f => f.value), 0.000001);
    host.innerHTML = features.map(f => `<div class="feature-row"><span class="feature-label" title="${escapeHtml(f.label)}">${escapeHtml(f.label)}</span><div class="feature-track"><div class="feature-fill" style="width:${Math.max(2, f.value/max*100)}%"></div></div><span class="feature-value">${f.value.toFixed(3)}</span></div>`).join("");
  }
  function renderMetrics(metrics) {
    $("metricsBody").innerHTML = metrics.map(m => `<tr><td>${escapeHtml(m.horizon)}</td><td>${m.rmse.toFixed(2)}</td><td>${m.mae.toFixed(2)}</td><td>${m.precision.toFixed(3)}</td><td>${m.sensitivity.toFixed(3)}</td><td>${m.f1.toFixed(3)}</td></tr>`).join("");
  }
  function renderRecent(rows) {
    $("recordsBody").innerHTML = rows.map(r => `<tr><td>${escapeHtml(r.timestamp)}</td><td>${r.glucose.toFixed(1)} mg/dL</td><td>${r.insulin.toFixed(3)}</td><td>${r.carbs.toFixed(2)}</td></tr>`).join("");
  }
  function renderAlerts(a, b) {
    const flags = [a, b].filter(f => f.status.key !== "normal");
    const host = $("alertStrip");
    if (!flags.length) {
      host.innerHTML = `<span class="alert-mark">✓</span><span>Both forecast values are within the project's 70–180 mg/dL reference band. This is a model output, not a clinical safety guarantee.</span>`;
    } else {
      const labels = flags.map(f => `${f.value.toFixed(1)} mg/dL (${f.status.label.toLowerCase()})`).join(" and ");
      host.innerHTML = `<span class="alert-mark">!</span><span>Research flag: ${labels}. Confirm readings using the prescribed monitoring method; do not use this prototype to make treatment decisions.</span>`;
    }
  }
  function escapeHtml(value) { return String(value).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }

  document.querySelectorAll(".source-option").forEach(btn => btn.addEventListener("click", () => setSource(btn.dataset.source)));
  $("csvFile").addEventListener("change", e => inspectFile(e.target.files[0]));
  ["interval", "model", "rangeSelect", "customLow", "customHigh"].forEach(id => $(id).addEventListener("change", () => {
    if (id === "rangeSelect") $("customRange").hidden = $("rangeSelect").value !== "Custom range";
    if (state.lastResult || state.source === "sample") runAnalysis();
  }));
  ["timeCol", "glucoseCol", "insulinCol", "carbsCol"].forEach(id => $(id).addEventListener("change", () => { if (state.file) runAnalysis(); }));
  $("toggleRecords").addEventListener("click", () => {
    const panel = $("recordsPanel"); panel.hidden = !panel.hidden;
    $("toggleRecords").innerHTML = panel.hidden ? 'View records <span>＋</span>' : 'Hide records <span>−</span>';
  });
  $("menuButton").addEventListener("click", () => {
    const sidebar = $("sidebar"); const open = sidebar.classList.toggle("open");
    $("menuButton").setAttribute("aria-expanded", String(open));
  });
  document.addEventListener("click", e => {
    if (window.innerWidth <= 850 && !e.target.closest(".sidebar") && !e.target.closest("#menuButton")) $("sidebar").classList.remove("open");
  });
  // Dashboard API initialization occurs after demo sign-in or guest access.
})();
