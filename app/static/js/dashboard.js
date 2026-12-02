/* Admin Dashboard JS: Leads CRM, Status Updates, Re-trigger Automation, Activity Logs */

(() => {
  const leadsBody = document.getElementById("leads-table-body");
  const automationList = document.getElementById("automation-logs-list");
  const chatList = document.getElementById("chat-logs-list");
  const searchInput = document.getElementById("lead-search");
  const statusFilter = document.getElementById("lead-status-filter");
  const refreshBtn = document.getElementById("refresh-btn");
  const toastEl = document.getElementById("dashboard-toast");

  const modal = document.getElementById("lead-modal");
  const modalLeadName = document.getElementById("modal-lead-name");
  const modalLeadBody = document.getElementById("modal-lead-body");
  const modalCloseBtn = document.getElementById("modal-close-btn");
  const modalDoneBtn = document.getElementById("modal-done-btn");
  const modalTriggerBtn = document.getElementById("modal-trigger-btn");

  let currentLeads = [];
  let selectedLeadId = null;

  function escapeHtml(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function formatDate(isoStr) {
    if (!isoStr) return "-";
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return isoStr;
    return d.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function showToast(message, type = "success") {
    toastEl.textContent = message;
    toastEl.className =
      type === "error"
        ? "rounded-xl border px-4 py-3 text-sm font-medium bg-rose-50 border-rose-200 text-rose-800"
        : "rounded-xl border px-4 py-3 text-sm font-medium bg-emerald-50 border-emerald-200 text-emerald-800";
    toastEl.classList.remove("hidden");
    setTimeout(() => toastEl.classList.add("hidden"), 4500);
  }

  function priorityBadge(priority, score) {
    const styles =
      priority === "High"
        ? "bg-rose-50 text-rose-700 border-rose-200"
        : priority === "Medium"
        ? "bg-amber-50 text-amber-800 border-amber-200"
        : "bg-slate-100 text-slate-700 border-slate-200";
    return `<span class="inline-flex items-center gap-1 text-xs font-semibold px-2.5 py-0.5 rounded-full border ${styles}">${escapeHtml(priority)} &middot; ${score}</span>`;
  }

  function statusBadge(status) {
    const styles = {
      success: "bg-emerald-50 text-emerald-700 border-emerald-200",
      simulated: "bg-amber-50 text-amber-800 border-amber-200",
      failed: "bg-rose-50 text-rose-700 border-rose-200",
      gemini_live: "bg-emerald-50 text-emerald-700 border-emerald-200",
      demo_fallback: "bg-amber-50 text-amber-800 border-amber-200",
      error: "bg-rose-50 text-rose-700 border-rose-200",
    };
    const cls = styles[status] || "bg-slate-100 text-slate-700 border-slate-200";
    return `<span class="inline-flex text-[11px] font-semibold uppercase px-2 py-0.5 rounded-full border ${cls}">${escapeHtml(status)}</span>`;
  }

  function renderLeads(leads) {
    currentLeads = leads;
    if (!leads.length) {
      leadsBody.innerHTML = `
        <tr>
          <td colspan="6" class="py-12 text-center text-slate-400 text-sm">
            No matching leads yet. Submit the public Lead Capture form to see records appear here.
          </td>
        </tr>
      `;
      return;
    }

    leadsBody.innerHTML = leads
      .map(
        (lead) => `
      <tr class="hover:bg-slate-50/80 transition">
        <td class="py-3.5 px-5">
          <div class="font-semibold text-slate-900">${escapeHtml(lead.full_name)}</div>
          <div class="text-xs text-slate-500">${escapeHtml(lead.email)}</div>
          ${lead.company ? `<div class="text-[11px] text-slate-400">${escapeHtml(lead.company)}</div>` : ""}
        </td>
        <td class="py-3.5 px-4">
          <div class="text-xs font-medium text-slate-800">${escapeHtml(lead.service_interest)}</div>
          <div class="text-[11px] text-slate-500 mt-0.5">${escapeHtml(lead.budget_range)}</div>
        </td>
        <td class="py-3.5 px-4">${priorityBadge(lead.priority, lead.lead_score)}</td>
        <td class="py-3.5 px-4">
          <select data-lead-status-id="${lead.id}" class="lead-status-select rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700">
            ${["new", "contacted", "qualified", "closed"]
              .map(
                (st) =>
                  `<option value="${st}" ${lead.status === st ? "selected" : ""}>${
                    st.charAt(0).toUpperCase() + st.slice(1)
                  }</option>`
              )
              .join("")}
          </select>
        </td>
        <td class="py-3.5 px-4 text-xs text-slate-500 whitespace-nowrap">${formatDate(lead.created_at)}</td>
        <td class="py-3.5 px-5 text-right whitespace-nowrap space-x-2">
          <button data-inspect-id="${lead.id}" class="inspect-lead-btn text-xs font-semibold text-indigo-600 hover:text-indigo-800">
            Inspect
          </button>
          <button data-trigger-id="${lead.id}" class="trigger-auto-btn text-xs font-semibold px-2.5 py-1 rounded-md bg-slate-100 hover:bg-indigo-50 hover:text-indigo-700 text-slate-700 transition">
            Run Follow-up
          </button>
        </td>
      </tr>
    `
      )
      .join("");

    // Bind status updates
    document.querySelectorAll(".lead-status-select").forEach((sel) => {
      sel.addEventListener("change", async (e) => {
        const id = e.target.getAttribute("data-lead-status-id");
        const status = e.target.value;
        try {
          const res = await fetch(`/api/admin/leads/${id}/status`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ status }),
          });
          if (!res.ok) throw new Error();
          showToast(`Lead #${id} status updated to "${status}".`);
          loadDashboard();
        } catch {
          showToast("Failed to update lead status.", "error");
        }
      });
    });

    // Bind inspect modal
    document.querySelectorAll(".inspect-lead-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = Number(btn.getAttribute("data-inspect-id"));
        const lead = currentLeads.find((l) => l.id === id);
        if (lead) openLeadModal(lead);
      });
    });

    // Bind manual automation trigger
    document.querySelectorAll(".trigger-auto-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = Number(btn.getAttribute("data-trigger-id"));
        triggerAutomation(id);
      });
    });
  }

  function renderAutomationLogs(logs) {
    if (!logs.length) {
      automationList.innerHTML = `<div class="p-8 text-center text-slate-400 text-sm">No automation runs recorded yet.</div>`;
      return;
    }
    automationList.innerHTML = logs
      .map(
        (log) => `
      <div class="p-4 sm:px-6 flex flex-col sm:flex-row sm:items-center justify-between gap-2 hover:bg-slate-50/70">
        <div class="space-y-1">
          <div class="flex flex-wrap items-center gap-2">
            <span class="font-semibold text-sm text-slate-900">${escapeHtml(log.workflow_name)}</span>
            ${statusBadge(log.status)}
            <span class="text-[11px] font-mono text-slate-500 bg-slate-100 px-2 py-0.5 rounded">${escapeHtml(log.trigger_event)}</span>
          </div>
          <p class="text-xs text-slate-600">${escapeHtml(log.summary)}</p>
        </div>
        <div class="text-xs text-slate-400 whitespace-nowrap">${formatDate(log.created_at)}</div>
      </div>
    `
      )
      .join("");
  }

  function renderChatLogs(chats) {
    if (!chats.length) {
      chatList.innerHTML = `<div class="p-8 text-center text-slate-400 text-sm">No AI assistant conversations recorded yet.</div>`;
      return;
    }
    chatList.innerHTML = chats
      .map(
        (chat) => `
      <div class="p-4 sm:px-6 space-y-2 hover:bg-slate-50/70">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            ${statusBadge(chat.provider_mode)}
            <span class="text-xs text-slate-500">${escapeHtml(chat.model_name)} &middot; ${chat.latency_ms}ms</span>
          </div>
          <span class="text-xs text-slate-400">${formatDate(chat.created_at)}</span>
        </div>
        <div class="text-xs"><span class="font-semibold text-slate-800">Visitor:</span> ${escapeHtml(chat.user_message)}</div>
        <div class="text-xs text-slate-600 whitespace-pre-wrap bg-slate-50 border border-slate-200/80 rounded-lg p-2.5">${escapeHtml(chat.assistant_reply)}</div>
      </div>
    `
      )
      .join("");
  }

  function openLeadModal(lead) {
    selectedLeadId = lead.id;
    modalLeadName.textContent = `${lead.full_name} (#${lead.id})`;
    modalLeadBody.innerHTML = `
      <div class="grid grid-cols-2 gap-3 text-xs">
        <div><span class="text-slate-400 block">Email</span><span class="font-medium text-slate-900">${escapeHtml(lead.email)}</span></div>
        <div><span class="text-slate-400 block">Phone</span><span class="font-medium text-slate-900">${escapeHtml(lead.phone || "—")}</span></div>
        <div><span class="text-slate-400 block">Company</span><span class="font-medium text-slate-900">${escapeHtml(lead.company || "—")}</span></div>
        <div><span class="text-slate-400 block">Priority / Score</span><span class="font-medium text-slate-900">${escapeHtml(lead.priority)} (${lead.lead_score}/100)</span></div>
        <div><span class="text-slate-400 block">Interest</span><span class="font-medium text-slate-900">${escapeHtml(lead.service_interest)}</span></div>
        <div><span class="text-slate-400 block">Budget</span><span class="font-medium text-slate-900">${escapeHtml(lead.budget_range)}</span></div>
      </div>
      <div class="pt-3 border-t border-slate-200">
        <span class="text-xs text-slate-400 block mb-1">Inquiry Message</span>
        <p class="text-sm text-slate-800 bg-slate-50 rounded-lg p-3 border border-slate-200 whitespace-pre-wrap">${escapeHtml(lead.message)}</p>
      </div>
    `;
    modal.classList.remove("hidden");
  }

  function closeModal() {
    modal.classList.add("hidden");
    selectedLeadId = null;
  }

  async function triggerAutomation(leadId) {
    try {
      const res = await fetch(`/api/admin/leads/${leadId}/trigger-automation`, {
        method: "POST",
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Trigger failed");
      showToast(`${data.message} (${data.steps_count} workflow steps logged).`);
      closeModal();
      loadDashboard();
    } catch (err) {
      showToast(err.message || "Could not execute automation.", "error");
    }
  }

  async function loadDashboard() {
    const params = new URLSearchParams({
      status: statusFilter.value,
      search: searchInput.value.trim(),
    });
    try {
      const res = await fetch(`/api/admin/overview?${params.toString()}`);
      if (res.status === 401) {
        window.location.href = "/admin/login";
        return;
      }
      const data = await res.json();

      document.getElementById("kpi-total-leads").textContent = data.metrics.total_leads;
      document.getElementById("kpi-high-priority").textContent = data.metrics.high_priority_leads;
      document.getElementById("kpi-automations").textContent = data.metrics.total_automations;
      document.getElementById("kpi-success-rate").textContent = `${data.metrics.automation_success_rate}% completion rate`;
      document.getElementById("kpi-chats").textContent = data.metrics.total_chats;

      const navLeads = document.getElementById("nav-leads-badge");
      const navAuto = document.getElementById("nav-auto-badge");
      const navChat = document.getElementById("nav-chat-badge");
      if (navLeads) navLeads.textContent = data.metrics.total_leads;
      if (navAuto) navAuto.textContent = data.metrics.total_automations;
      if (navChat) navChat.textContent = data.metrics.total_chats;

      renderLeads(data.leads);
      renderAutomationLogs(data.automation_logs);
      renderChatLogs(data.chat_logs);
    } catch {
      showToast("Failed to load dashboard data.", "error");
    }
  }

  // Tab switching
  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.getAttribute("data-tab");
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
      document.getElementById(`tab-${target}`).classList.remove("hidden");

      document.querySelectorAll(".nav-tab").forEach((b) => {
        const isActive = b.getAttribute("data-tab") === target;
        if (b.closest("aside")) {
          b.className = isActive
            ? "nav-tab w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl bg-indigo-600 text-white font-medium transition"
            : "nav-tab w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-slate-300 hover:bg-slate-800/80 font-medium transition";
        } else {
          b.className = isActive
            ? "nav-tab text-xs font-semibold px-3 py-1.5 rounded-lg bg-indigo-600 text-white"
            : "nav-tab text-xs font-semibold px-3 py-1.5 rounded-lg bg-slate-100 text-slate-700";
        }
      });
    });
  });

  async function logout() {
    await fetch("/api/admin/logout", { method: "POST" });
    window.location.href = "/admin/login";
  }

  document.getElementById("logout-btn")?.addEventListener("click", logout);
  document.getElementById("mobile-logout-btn")?.addEventListener("click", logout);
  refreshBtn.addEventListener("click", loadDashboard);
  statusFilter.addEventListener("change", loadDashboard);
  searchInput.addEventListener("input", () => {
    clearTimeout(searchInput._timer);
    searchInput._timer = setTimeout(loadDashboard, 250);
  });

  modalCloseBtn.addEventListener("click", closeModal);
  modalDoneBtn.addEventListener("click", closeModal);
  modalTriggerBtn.addEventListener("click", () => {
    if (selectedLeadId) triggerAutomation(selectedLeadId);
  });

  loadDashboard();
})();
