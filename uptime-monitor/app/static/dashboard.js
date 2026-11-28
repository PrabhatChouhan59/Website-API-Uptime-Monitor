const monitorList = document.querySelector("#monitor-list");
const form = document.querySelector("#monitor-form");
const formMessage = document.querySelector("#form-message");
const historyPanel = document.querySelector("#history-panel");

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => {
    const replacements = {
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#039;",
    };
    return replacements[character];
  });
}

function formatDate(value) {
  if (!value) return "Not checked yet";
  return new Date(value).toLocaleString();
}

function statusClass(status) {
  if (status === "UP") return "status-up";
  if (status === "DOWN") return "status-down";
  return "status-unknown";
}

async function apiRequest(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || `Request failed (${response.status})`);
  }

  if (response.status === 204) return null;
  return response.json();
}

async function loadMetrics() {
  const metrics = await apiRequest("/api/metrics");
  document.querySelector("#total-monitors").textContent = metrics.total_monitors;
  document.querySelector("#up-monitors").textContent = metrics.up_monitors;
  document.querySelector("#down-monitors").textContent = metrics.down_monitors;
  document.querySelector("#uptime-rate").textContent =
    metrics.uptime_percentage_last_24_hours === null
      ? "—"
      : `${metrics.uptime_percentage_last_24_hours}%`;
}

async function loadMonitors() {
  try {
    const monitors = await apiRequest("/api/monitors");
    if (monitors.length === 0) {
      monitorList.innerHTML = '<tr><td colspan="5" class="empty-state">No monitors yet. Add your first endpoint above.</td></tr>';
      return;
    }

    monitorList.innerHTML = monitors.map((monitor) => `
      <tr>
        <td>
          <span class="endpoint-name">${escapeHtml(monitor.name)}</span>
          <span class="endpoint-url">${escapeHtml(monitor.url)}</span>
        </td>
        <td><span class="status-pill ${statusClass(monitor.current_status)}">${escapeHtml(monitor.current_status)}</span></td>
        <td>${monitor.last_response_time_ms === null ? "—" : `${monitor.last_response_time_ms} ms`}</td>
        <td>${escapeHtml(formatDate(monitor.last_checked_at))}</td>
        <td>
          <div class="action-group">
            <button class="small-button" data-action="history" data-id="${monitor.id}">History</button>
            <button class="small-button" data-action="toggle" data-id="${monitor.id}" data-active="${monitor.is_active}">
              ${monitor.is_active ? "Pause" : "Resume"}
            </button>
            <button class="small-button" data-action="delete" data-id="${monitor.id}">Delete</button>
          </div>
        </td>
      </tr>
    `).join("");
  } catch (error) {
    monitorList.innerHTML = `<tr><td colspan="5" class="empty-state">${escapeHtml(error.message)}</td></tr>`;
  }
}

async function refreshDashboard() {
  await Promise.all([loadMetrics(), loadMonitors()]);
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  formMessage.className = "message";
  formMessage.textContent = "Adding monitor…";

  const payload = {
    name: document.querySelector("#monitor-name").value.trim(),
    url: document.querySelector("#monitor-url").value.trim(),
    check_interval_seconds: Number(document.querySelector("#monitor-interval").value),
  };

  try {
    await apiRequest("/api/monitors", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    form.reset();
    formMessage.textContent = "Monitor added. Its first check will run shortly.";
    formMessage.classList.add("success");
    await refreshDashboard();
  } catch (error) {
    formMessage.textContent = error.message;
    formMessage.classList.add("error");
  }
});

monitorList.addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-action]");
  if (!button) return;

  const monitorId = button.dataset.id;
  try {
    if (button.dataset.action === "history") {
      await showHistory(monitorId);
    } else if (button.dataset.action === "toggle") {
      await apiRequest(`/api/monitors/${monitorId}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: button.dataset.active !== "true" }),
      });
      await refreshDashboard();
    } else if (button.dataset.action === "delete") {
      if (!window.confirm("Delete this monitor and its check history?")) return;
      await apiRequest(`/api/monitors/${monitorId}`, { method: "DELETE" });
      await refreshDashboard();
    }
  } catch (error) {
    window.alert(error.message);
  }
});

async function showHistory(monitorId) {
  const [monitor, checks] = await Promise.all([
    apiRequest(`/api/monitors/${monitorId}`),
    apiRequest(`/api/monitors/${monitorId}/checks?limit=15`),
  ]);

  document.querySelector("#history-title").textContent = `${monitor.name} — recent checks`;
  const historyList = document.querySelector("#history-list");
  if (checks.length === 0) {
    historyList.innerHTML = '<p class="empty-state">No checks have been recorded yet.</p>';
  } else {
    historyList.innerHTML = checks.map((check) => `
      <div class="history-row">
        <span><strong class="${check.status === "UP" ? "text-up" : "text-down"}">${check.status}</strong>
          ${check.status_code ? ` · HTTP ${check.status_code}` : ""}
          ${check.response_time_ms === null ? "" : ` · ${check.response_time_ms} ms`}</span>
        <span>${escapeHtml(formatDate(check.checked_at))}${check.error_message ? ` · ${escapeHtml(check.error_message)}` : ""}</span>
      </div>
    `).join("");
  }

  historyPanel.hidden = false;
  historyPanel.scrollIntoView({ behavior: "smooth", block: "start" });
}

document.querySelector("#refresh-button").addEventListener("click", refreshDashboard);
document.querySelector("#close-history").addEventListener("click", () => {
  historyPanel.hidden = true;
});

refreshDashboard();
window.setInterval(refreshDashboard, 30000);
