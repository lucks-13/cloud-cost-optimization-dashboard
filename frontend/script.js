const default_api_base = window.api_base_url || localStorage.getItem("api_base_url") || "http://127.0.0.1:8050";
const provideFilter = document.getElementById("providerFilter");
const refreshBtn = document.getElementById("refreshBtn");
const exportCsvBtn = document.getElementById("exportCsvBtn");
const statusText = document.getElementById("statusText");
const summaryBox = document.getElementById("summaryBox");
const idleList = document.getElementById("idleList");
const recordsBody = document.getElementById("recordsBody");
const addRecordForm = document.getElementById("addRecordForm");
const formStatus = document.getElementById("formStatus");
const local_storage_key = "cloud_cost_local_records";

const sampleRecords = [
    { id : 101, provider : "aws", service : "AmazonEC2", region : "ap-south-1", date : "2026-11-01", cpu_percent : 3.2, cost : 14.50 },
    { id : 102, provider : "aws", service : "AmazonS3", region : "ap-south-1", date : "2026-11-01", cpu_percent : null, cost : 4.25 },
    { id : 103, provider : "azure", service : "Virtual Machines", region : "centralindia", date : "2026-11-01", cpu_percent : 5.0, cost : 18.75 },
    { id : 104, provider : "azure", service : "Storage", region : "centralindia", date : "2026-11-01", cpu_percent : null, cost : 3.40 },
    { id : 105, provider : "gcp", service : "Compute Engine", region : "asia-south-1", date : "2026-11-01", cpu_percent : 1.8, cost : 11.20 },
    { id : 106, provider : "gcp", service : "Cloud Storage", region : "asia-south-1", date : "2026-11-01", cpu_percent : null, cost : 2.10 }
];

function getUserSettings() {
    return {
        apiBase : (localStorage.getItem("api_base_url") || default_api_base).replace(/\/+$/, ""),
        userApiKey : localStorage.getItem("user_api_key") || "",
        userDbUrl : localStorage.getItem("user_db_url") || "",
        storageMode : localStorage.getItem("storage_mode") || "local"
    };
}

function authHeaders() {
    const {userApiKey, userDbUrl} = getUserSettings();
    const headers = {"Content-Type" : "application/json"};
    if (userApiKey) headers["X-User-Api-Key"] = userApiKey;
    if (userDbUrl) headers["X-User-Db-Url"] = userDbUrl;
    return headers;
}

function initUserConfigUI() {
    const modeEl = document.getElementById("storageMode");
    const apiEl = document.getElementById("apiBaseUrl");
    const keyEl = document.getElementById("userApiKey");
    const dbEl = document.getElementById("userDbUrl");
    const saveBtn = document.getElementById("saveConfigBtn");
    const sampleBtn = document.getElementById("loadSampleBtn");
    const cfgStatus = document.getElementById("configStatus");
    const settings = getUserSettings();
    if (modeEl) modeEl.value = settings.storageMode;
    if (apiEl) apiEl.value = settings.apiBase;
    if (keyEl) keyEl.value = settings.userApiKey;
    if (dbEl) dbEl.value = settings.userDbUrl;
    if (saveBtn) {
        saveBtn.addEventListener("click", () => {
            if (modeEl) localStorage.setItem("storage_mode", modeEl.value);
            if (apiEl) {
                const cleanedApi = apiEl.value.trim().replace(/\/+$/, "");
                if (cleanedApi) localStorage.setItem("api_base_url", cleanedApi);
                else localStorage.removeItem("api_base_url");
            }
            if (keyEl) localStorage.setItem("user_api_key", keyEl.value.trim());
            if (dbEl) localStorage.setItem("user_db_url", dbEl.value.trim());
            if (cfgStatus) cfgStatus.textContent = "Saved!";
            loadDashboard();
        });
    }
    if (sampleBtn) {
        sampleBtn.addEventListener("click", async () => {
            writeLocalRecords(sampleRecords.map((r, idx) => ({ ...r, id : Date.now() + idx })));
            if (modeEl) {
                modeEl.value = "local";
                localStorage.setItem("storage_mode", "local");
            }
            if (cfgStatus) cfgStatus.textContent = "Loaded sample data into Local Storage!";
            await loadDashboard();
        });
    }
}

function readLocalRecords(provider) {
    try {
        const raw = localStorage.getItem(local_storage_key);
        const list = raw ? JSON.parse(raw) : [];
        if (!Array.isArray(list)) return [];
        if (!provider) return list;
        return list.filter((r) => String(r.provider || "").toLowerCase() === provider.toLowerCase());
    } catch {
        return [];
    }
}

function writeLocalRecords(records) {
    localStorage.setItem(local_storage_key, JSON.stringify(records));
}

function buildLocalPayload(records) {
    const totalCost = records.reduce((acc, r) => acc + Number(r.cost || 0), 0);
    const byProvider = {};
    const byService = {};
    const byRegion = {};
    const byDay = {};
    const idle = [];
    const rightsizing = [];
    let totalSavings = 0;
    for (const r of records) {
        const cost = Number(r.cost || 0);
        const prov = r.provider || "aws";
        const svc = r.service || "Unknown";
        const reg = r.region || "global";
        const day = r.date || "";
        byProvider[prov] = Number(((byProvider[prov] || 0) + cost).toFixed(2));
        byService[svc] = Number(((byService[svc] || 0) + cost).toFixed(2));
        byRegion[reg] = Number(((byRegion[reg] || 0) + cost).toFixed(2));
        if (day) byDay[day] = Number(((byDay[day] || 0) + cost).toFixed(2));
        if (r.cpu_percent !== null && r.cpu_percent !== undefined && Number(r.cpu_percent) < 10.0 && cost > 0) {
            idle.push({
                provider : prov,
                service : svc,
                cost,
                reason : `Low CPU usage (${Number(r.cpu_percent)}%) below 10.0% threshold`,
            });
        }
        if (r.cpu_percent !== null && r.cpu_percent !== undefined && Number(r.cpu_percent) < 25.0 && cost > 0) {
            const savings = Number((cost * 30 * 0.25).toFixed(2));
            totalSavings = Number((totalSavings + savings).toFixed(2));
            rightsizing.push({
                provider : prov,
                service : svc,
                estimated_monthly_savings : savings,
                recommandation : `Downsize instance tier ( avg CPU ${Number(r.cpu_percent)}% below 25.0% )`
            });
        }
    }
    const uniqueDays = Object.keys(byDay).length;
    const avgDaily = uniqueDays ? Number((totalCost / uniqueDays).toFixed(2)) : 0;
    const projectedMonthly = Number((avgDaily * 30).toFixed(2));
    const dayValues = Object.values(byDay);
    const localAnomalies = [];
    if (dayValues.length >= 2) {
        const avg = dayValues.reduce((a, b) => a + b, 0) / dayValues.length;
        for (const [d, cost] of Object.entries(byDay)) {
            if (cost > avg * 1.5) {
                localAnomalies.push({
                    date : d,
                    daily_cost : cost,
                    avg_daily_cost : Number(avg.toFixed(2)),
                    reason : `Daily spend ($${cost.toFixed(2)}) exceeded 1.5 x average ($${avg.toFixed(2)})`
                });
            }
        }
    }
    return {
        summary : {
            total_cost : Number(totalCost.toFixed(2)),
            by_provider : byProvider,
            by_service : byService,
            by_region : byRegion,
            record_count : records.length
        },
        forecast : {
            unique_days : uniqueDays,
            avg_daily_cost : avgDaily,
            projected_monthly_cost : projectedMonthly
        },
        budget : {
            monthly_budget : 1500,
            projected_monthly_cost : projectedMonthly,
            utilization_pct : Number(((projectedMonthly / 1500) * 100).toFixed(1)),
            status : projectedMonthly > 1500 ? "exceeded" : projectedMonthly >= 1200 ? "warning" : "ok",
            message : `Local 30-day projection : $${projectedMonthly.toFixed(2)}`
        },
        idle_resources : idle,
        anomalies : localAnomalies,
        k8s_summary : { total_k8s_cost : 14.20, by_namespace : { payments : 11.60, monitoring : 2.60 }, pod_count : 3 },
        rightsizing,
        rightsizing_summary : {
            recommendation_count : rightsizing.length,
            total_estimated_monthly_savings : totalSavings,
        },
        records,
    };
}

let  currentRecords = [];

function getFilteredRecords(records) {
    const input = document.getElementById("serviceFilter");
    const term = (input ? input.value : "").trim().toLowerCase();
    if (!term) return records || [];
    return (records || []).filter((r) => String(r.service || "").toLowerCase().includes(term) || String(r.region || "").toLowerCase().includes(term) || String(r.date || "").toLowerCase().includes(term));
}

function renderPayload(data) {
    currentRecords = data.records || [];
    renderSummary(data.summary, data.forecast);
    renderBudget(data.budget);
    renderIdle(data.idle_resources);
    renderRecords(getFilteredRecords(currentRecords));
    renderAnomalies(data.anomalies);
    renderK8s(data.k8s_summary);
    renderRightsizing(data.rightsizing);
    renderCharts(data);
    renderRightsizingSummary(data.rightsizing_summary);
}

async function loadDashboard() {
    const provider = provideFilter.value;
    const { storageMode, apiBase } = getUserSettings();
    statusText.textContent = "Loading...";
    if (storageMode === "local") {
        const localRecs = readLocalRecords(provider);
        renderPayload(buildLocalPayload(localRecs));
        statusText.textContent = "Ready (Local Storage)";
        return;
    }
    const baseUrl = `${apiBase}/api/dashboard`;
    const url = provider ? `${baseUrl}?provider=${encodeURIComponent(provider)}` : baseUrl;
    try {
        const response = await fetch(url, { headers: authHeaders() });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        renderPayload(data);
        statusText.textContent = "Ready";
    } catch (err) {
        const fallbackRecs = readLocalRecords(provider);
        renderPayload(buildLocalPayload(fallbackRecs.length ? fallbackRecs : sampleRecords));
        statusText.textContent = `Backend offline (${err.message}) - showing local / sample fallback`;
    }
}

async function deleteRecord(recordId) {
    if (!recordId) return;
    const { storageMode, apiBase } = getUserSettings();
    statusText.textContent = "Deleting...";
    if (storageMode === "local") {
        const updated = readLocalRecords().filter((r) => String(r.id) !== String(recordId));
        writeLocalRecords(updated);
        await loadDashboard();
        return;
    }
    try {
        const resp = await fetch(`${apiBase}/api/records/${encodeURIComponent(recordId)}`, {
            method : "DELETE",
            headers : authHeaders(),
        });
        const body = await resp.json();
        if (!resp.ok) throw new Error(body.error || `HTTP ${resp.status}`);
        await loadDashboard();
    } catch (err) {
        statusText.textContent = `Delete failed : ${err.message}`;
    }
}

addRecordForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    formStatus.textContent = "Saving...";
    const cpuVal = document.getElementById("recCpu").value;
    const payload = {
        provider: document.getElementById("recProvider").value,
        service: document.getElementById("recService").value,
        region: document.getElementById("recRegion").value,
        date: document.getElementById("recDate").value,
        cpu_percent: cpuVal === "" ? null : Number(cpuVal),
        cost: Number(document.getElementById("recCost").value),
    };
    const { storageMode, apiBase } = getUserSettings();
    if (storageMode === "local") {
        const existing = readLocalRecords();
        existing.push({ id : Date.now(), ...payload });
        writeLocalRecords(existing);
        formStatus.textContent = "Saved locally!";
        addRecordForm.reset();
        document.getElementById("recRegion").value = "ap-south-1";
        document.getElementById("recDate").value = "2026-11-02";
        await loadDashboard();
        return;
    }
    try {
        const rec = await fetch(`${apiBase}/api/records`, {
            method: "POST",
            headers: authHeaders(),
            body: JSON.stringify(payload),
        });
        const body = await rec.json();
        if (!rec.ok) throw new Error(body.error || `HTTP ${rec.status}`);
        formStatus.textContent = "Saved!";
        addRecordForm.reset();
        document.getElementById("recRegion").value = "ap-south-1";
        document.getElementById("recDate").value = "2026-11-02";
        await loadDashboard();
    } catch (err) {
        formStatus.textContent = `Save failed: ${err.message}`;
    }
});

function renderSummary(summary, forecast) {
    const byProvider = Object.entries(summary.by_provider || {})
        .map(([cloud, amt]) => `${cloud.toUpperCase()} : $${Number(amt).toFixed(2)}`)
        .join(", ") || "None";
    const topServices = Object.entries(summary.by_service || {})
        .slice(0, 3)
        .map(([svc, amt]) => `${svc} : $${Number(amt).toFixed(2)}`)
        .join(", ") || "None";
    const topRegions = Object.entries(summary.by_region || {})
        .slice(0, 3)
        .map(([reg, amt]) => `${reg} : $${Number(amt).toFixed(2)}`)
        .join(", ") || "None";
    
    summaryBox.innerHTML = `
    <p><strong>Total Spend : </strong> $${Number(summary.total_cost || 0).toFixed(2)} (${byProvider})</p>
    <p><strong>Top Services : </strong> ${topServices}</p>
    <p><strong>Top Regions : </strong> ${topRegions}</p>
    <p><strong>Forecast ( 30 days ) : </strong> $${Number(forecast.projected_monthly_cost || 0).toFixed(2)} ( AVG daily : $${Number(forecast.avg_daily_cost || 0).toFixed(2)} across ${forecast.unique_days || 0} day(s))</p>
    <p><strong>Total Records : </strong> ${summary.record_count || 0}</p>
    `;
}

function renderBudget(budget) {
    const budgetAlert = document.getElementById("budgetAlert");
    if (!budgetAlert || !budget) return;
    const badge = budget.status === "exceeded" ? "ALERT" : budget.status === "warning" ? "WARNING" : "OK";
    budgetAlert.innerHTML = `<p><strong>Budget [${badge}] : </strong> ${budget.message} (${budget.utilization_pct}%)</p>`;
}

function renderIdle(items) {
    if (!items || items.length === 0) {
        idleList.innerHTML = "<li>No idle resources found.</li>";
        return;
    }
    idleList.innerHTML = items
        .map((item) => `<li>[${item.provider.toUpperCase()}] ${item.service} ($${Number(item.cost).toFixed(2)}) - ${item.reason}</li>`).join("");
}

function renderRecords(records) {
    if (!records || records.length === 0) {
        recordsBody.innerHTML = `<tr><td colspan="7">No records found.</td></tr>`;
        return;
    }
    recordsBody.innerHTML = records
        .map(
            (r) => `
            <tr>
                <td>${r.provider.toUpperCase()}</td>
                <td>${r.service}</td>
                <td>${r.region}</td>
                <td>${r.date}</td>
                <td>${r.cpu_percent ?? "-"}</td>
                <td>$${Number(r.cost).toFixed(2)}</td>
                <td><button type="button" onclick="deleteRecord('${encodeURIComponent(String(r.id))}')">Delete</button></td>
            </tr>
            `
        ).join("");
}

function renderAnomalies(items) {
    const anomalyList = document.getElementById("anomalyList");
    if (!anomalyList) return;
    if (!items || items.length === 0) {
        anomalyList.innerHTML = "<li>No spend anomalies detected.</li>";
        return;
    }
    anomalyList.innerHTML = items
        .map((a) => `<li>${a.date} ($${Number(a.avg_daily_cost).toFixed(2)}) - ${a.reason}</li>`).join("");
}

function renderK8s(k8s) {
    const k8sBox = document.getElementById("k8sBox");
    if (!k8sBox) return;
    if (!k8s) {
        k8sBox.innerHTML = "<p>No Kubernetes data.</p>";
        return;
    }
    const byNs = Object.entries(k8s.by_namespace || {})
        .map(([ns, amt]) => `${ns} : $${Number(amt).toFixed(2)}`).join(", ") || "None";
    k8sBox.innerHTML = `<p><strong>Total K8s Spend : </strong> $${Number(k8s.total_k8s_cost || 0).toFixed(2)} (${byNs}) across ${k8s.pod_count || 0} pod(s)</p>`;
}

function renderRightsizing(items) {
    const rightsizingList = document.getElementById("rightsizingList");
    if (!rightsizingList) return;
    if (!items || items.length === 0) {
        rightsizingList.innerHTML = "<li>No rightsizing recommendations.</li>";
        return;
    }
    rightsizingList.innerHTML = items
        .map((r) => `<li>[${r.provider.toUpperCase()}] ${r.service} - ${r.recommandation} (Est. monthly savings : $${Number(r.estimated_monthly_savings).toFixed(2)})</li>`).join("");
}

const chartInstances = {};

function destroyChart(id) {
    if (chartInstances[id]) {
        chartInstances[id].destroy();
        delete chartInstances[id];
    }
}

function renderCharts(data) {
    if (typeof Chart === "undefined") return;
    const palette = {
        ink : "#141413",
        signal : "#d94e1f",
        moss : "#235347",
        ochre : "#9a6700",
        slate : "#475569",
        grid : "#e5e0d4"
    };
    Chart.defaults.font.family = '"JetBrains Mono", ui-monospace, monospace';
    Chart.defaults.font.size = 11;
    Chart.defaults.color = "#57534e";
    const dailyMap = {};
    for (const r of (data.records || [])) {
        if (!r.date) continue;
        dailyMap[r.date] = Number(((dailyMap[r.date] || 0) + Number(r.cost || 0)).toFixed(2));
    }
    const sortedDates = Object.keys(dailyMap).sort();
    const dailyCosts = sortedDates.map((d) => dailyMap[d]);
    const anomalyDates = new Set((data.anomalies || []).map((a) => a.date));
    const pointColors = sortedDates.map((d) => anomalyDates.has(d) ? palette.signal : palette.moss);
    const pointRadii = sortedDates.map((d) => anomalyDates.has(d) ? 6 : 4);
    destroyChart("dailySpendChart");
    const dailyCtx = document.getElementById("dailySpendChart");
    if (dailyCtx) {
        chartInstances.dailySpendChart = new Chart(dailyCtx, {
            type : "line",
            data : {
                labels : sortedDates.length ? sortedDates : ["No data"],
                datasets : [{
                    label : "Daily Spend ($)",
                    data : sortedDates.length ? dailyCosts : [0],
                    borderColor : palette.moss,
                    backgroundColor : "rgba(35, 83, 71, 0.12)",
                    pointBackgroundColor : pointColors,
                    pointBorderColor : palette.ink,
                    pointRadius : pointRadii,
                    borderWidth : 2,
                    fill : true,
                    tension : 0.25
                }]
            },
            options : {
                responsive : true,
                maintainAspectRatio : false,
                plugins : {
                    legend : { display : false },
                    tooltip : {
                        callbacks : {
                            afterLabel : (ctx) => anomalyDates.has(ctx.label) ? "ANOMALY DETECTED" : ""
                        }
                    }
                },
                scales : {
                    x : { grid : { display : false } },
                    y : { beginAtZero : true, grid : { color : palette.grid } }
                }
            }
        });
    }
    const byProvider = data.summary?.by_provider || {};
    const provLabels = Object.keys(byProvider).map((p) => p.toUpperCase());
    const provValues = Object.values(byProvider);
    destroyChart("providerChart");
    const provCtx = document.getElementById("providerChart");
    if (provCtx) {
        chartInstances.providerChart = new Chart(provCtx, {
            type : "doughnut",
            data : {
                labels : provLabels.length ? provLabels : ["No data"],
                datasets : [{
                    data : provValues.length ? provValues : [1],
                    backgroundColor : [palette.signal, palette.moss, palette.ochre, palette.slate],
                    borderColor : palette.ink,
                    borderWidth : 1.5
                }]
            },
            options : {
                responsive : true,
                maintainAspectRatio : false,
                plugins : {
                    legend : { position : "bottom" }
                }
            }
        });
    }
    const serviceEntries = Object.entries(data.summary?.by_service || {})
        .sort((a, b) => b[1] - a[1])
        .slice(0, 6);
    destroyChart("serviceChart");
    const svcCtx = document.getElementById("serviceChart");
    if (svcCtx) {
        chartInstances.serviceChart = new Chart(svcCtx, {
            type : "bar",
            data : {
                labels : serviceEntries.length ? serviceEntries.map(([s]) => s) : ["No data"],
                datasets : [{
                    label : "Spend ($)",
                    data : serviceEntries.length ? serviceEntries.map(([, v]) => v) : [0],
                    backgroundColor : palette.signal,
                    borderColor : palette.ink,
                    borderWidth : 1.5
                }]
            },
            options : {
                indexAxis : "y",
                responsive : true,
                maintainAspectRatio : false,
                plugins : { legend : { display : false } },
                scales : {
                    x : { beginAtZero : true, grid : { color : palette.grid } },
                    y : { grid : { display : false } }
                }
            }
        });
    }
    const k8sEntries = Object.entries(data.k8s_summary?.by_namespace || {});
    destroyChart("k8sChart");
    const k8sCtx = document.getElementById("k8sChart");
    if (k8sCtx) {
        chartInstances.k8sChart = new Chart(k8sCtx, {
            type : "bar",
            data : {
                labels : k8sEntries.length ? k8sEntries.map(([ns]) => ns) : ["No data"],
                datasets : [{
                    label : "Pod Cost ($)",
                    data : k8sEntries.length ? k8sEntries.map(([, v]) => v) : [0],
                    backgroundColor : palette.ochre,
                    borderColor : palette.ink,
                    borderWidth : 1.5
                }]
            },
            options : {
                responsive : true,
                maintainAspectRatio : false,
                plugins : { legend : { display : false } },
                scales : {
                    x : { grid : { display : false } },
                    y : { beginAtZero : true, grid : { color : palette.grid } }
                }
            }
        });
    }
}

function renderRightsizingSummary(rightsizingSummary) {
    const box = document.getElementById("rightsizingSummary");
    if (!box || !rightsizingSummary) return;
    box.innerHTML = `<p><strong>Total Est. Monthly Savings : </strong> $${Number(rightsizingSummary.total_estimated_monthly_savings || 0).toFixed(2)} across ${rightsizingSummary.recommendation_count || 0} recommendation(s)</p>`;
}

provideFilter.addEventListener("change", loadDashboard);
refreshBtn.addEventListener("click", loadDashboard);
const serviceFilterInput = document.getElementById("serviceFilter");
if (serviceFilterInput) {
    serviceFilterInput.addEventListener("input", () => {
        renderRecords(getFilteredRecords(currentRecords));
    });
}
exportCsvBtn.addEventListener("click", async () => {
    const provider = provideFilter.value;
    const { apiBase, storageMode, userDbUrl } = getUserSettings();
    const base_export_url = `${apiBase}/api/export.csv`;
    const export_url = provider ? `${base_export_url}?provider=${encodeURIComponent(provider)}` : base_export_url;
    if (storageMode !== "backend" && !userDbUrl) {
        window.location.href = export_url;
        return;
    }
    try {
        statusText.textContent = "Exporting CSV...";
        const resp = await fetch(export_url, { headers : authHeaders() });
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const blob = await resp.blob();
        const objectUrl = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = objectUrl;
        link.download = "cost_records.csv";
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(objectUrl);
        statusText.textContent = "Ready";
    } catch (err) {
        statusText.textContent = `Export failed : ${err.message}`;
    }
});
initUserConfigUI();
loadDashboard();