/* Public Portal JS: AI Chat Assistant + Lead Capture & Live Automation Display */

(() => {
  const chatForm = document.getElementById("chat-form");
  const chatInput = document.getElementById("chat-input");
  const chatMessages = document.getElementById("chat-messages");
  const chatSubmitBtn = document.getElementById("chat-submit-btn");
  const chatNotice = document.getElementById("chat-notice");
  const clearChatBtn = document.getElementById("clear-chat-btn");
  const quickPromptBtns = document.querySelectorAll(".quick-prompt");

  const leadForm = document.getElementById("lead-form");
  const leadSubmitBtn = document.getElementById("lead-submit-btn");
  const leadFormAlert = document.getElementById("lead-form-alert");
  const automationBox = document.getElementById("automation-result-box");
  const automationPriorityBadge = document.getElementById("automation-priority-badge");
  const automationWelcomeText = document.getElementById("automation-welcome-text");
  const automationStepsList = document.getElementById("automation-steps-list");

  const sessionId = `sess-${Math.random().toString(36).slice(2, 10)}`;
  let chatHistory = [];

  function escapeHtml(str) {
    return String(str)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function appendMessage(role, text, meta = null) {
    const wrapper = document.createElement("div");
    wrapper.className = role === "user" ? "flex justify-end" : "flex items-start gap-3";

    if (role === "user") {
      wrapper.innerHTML = `
        <div class="bg-indigo-600 text-white rounded-2xl rounded-tr-sm px-4 py-2.5 text-sm shadow-xs max-w-[85%] whitespace-pre-wrap">${escapeHtml(text)}</div>
      `;
    } else {
      const badgeHtml =
        meta && meta.provider_mode === "gemini_live"
          ? `<span class="inline-flex items-center gap-1 text-[10px] font-semibold text-emerald-700 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded-full">Gemini Live &middot; ${meta.latency_ms}ms</span>`
          : meta && meta.provider_mode === "demo_fallback"
          ? `<span class="inline-flex items-center gap-1 text-[10px] font-semibold text-amber-800 bg-amber-50 border border-amber-200 px-2 py-0.5 rounded-full">Demo Fallback (Not LLM)</span>`
          : meta && meta.provider_mode === "error"
          ? `<span class="inline-flex items-center gap-1 text-[10px] font-semibold text-rose-700 bg-rose-50 border border-rose-200 px-2 py-0.5 rounded-full">Provider Error</span>`
          : "";

      wrapper.innerHTML = `
        <div class="w-8 h-8 rounded-full bg-indigo-600 text-white flex items-center justify-center text-xs font-semibold shrink-0">AI</div>
        <div class="bg-white border border-slate-200 rounded-2xl rounded-tl-sm px-4 py-3 text-sm text-slate-700 shadow-xs max-w-[85%] space-y-2">
          <div class="whitespace-pre-wrap leading-relaxed">${escapeHtml(text)}</div>
          ${badgeHtml ? `<div class="pt-1">${badgeHtml}</div>` : ""}
        </div>
      `;
    }

    chatMessages.appendChild(wrapper);
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }

  function appendTypingIndicator() {
    const el = document.createElement("div");
    el.id = "typing-indicator";
    el.className = "flex items-start gap-3";
    el.innerHTML = `
      <div class="w-8 h-8 rounded-full bg-indigo-600 text-white flex items-center justify-center text-xs font-semibold shrink-0">AI</div>
      <div class="bg-white border border-slate-200 rounded-2xl rounded-tl-sm px-4 py-3 flex items-center gap-1.5">
        <span class="typing-dot"></span>
        <span class="typing-dot"></span>
        <span class="typing-dot"></span>
      </div>
    `;
    chatMessages.appendChild(el);
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }

  function removeTypingIndicator() {
    const el = document.getElementById("typing-indicator");
    if (el) el.remove();
  }

  async function sendChatMessage(messageText) {
    const trimmed = messageText.trim();
    if (!trimmed) return;

    appendMessage("user", trimmed);
    chatInput.value = "";
    chatSubmitBtn.disabled = true;
    chatNotice.classList.add("hidden");
    appendTypingIndicator();

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: trimmed,
          session_id: sessionId,
          history: chatHistory,
        }),
      });
      const data = await res.json();
      removeTypingIndicator();

      if (!res.ok) {
        appendMessage("assistant", data.detail || "Unable to process your question right now.", {
          provider_mode: "error",
        });
        return;
      }

      appendMessage("assistant", data.reply, data);
      chatHistory.push({ role: "user", content: trimmed });
      chatHistory.push({ role: "assistant", content: data.reply });

      if (data.notice) {
        chatNotice.textContent = data.notice;
        chatNotice.classList.remove("hidden");
      }
    } catch {
      removeTypingIndicator();
      appendMessage("assistant", "Network error while contacting the assistant. Please try again.", {
        provider_mode: "error",
      });
    } finally {
      chatSubmitBtn.disabled = false;
      chatInput.focus();
    }
  }

  chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    sendChatMessage(chatInput.value);
  });

  quickPromptBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      sendChatMessage(btn.textContent.trim());
    });
  });

  clearChatBtn.addEventListener("click", () => {
    chatHistory = [];
    chatNotice.classList.add("hidden");
    chatMessages.innerHTML = "";
    appendMessage(
      "assistant",
      "Chat reset! Ask me anything about Codenixia's AI chatbots, workflow automation, or engineering courses."
    );
  });

  // -------------------------------------------------------------------------
  // Lead Capture Form & Live Automation Display
  // -------------------------------------------------------------------------

  function clearFieldErrors() {
    document.querySelectorAll(".field-error").forEach((el) => {
      el.textContent = "";
      el.classList.add("hidden");
    });
    leadFormAlert.classList.add("hidden");
  }

  function showFormAlert(message, type = "error") {
    leadFormAlert.textContent = message;
    leadFormAlert.className =
      type === "error"
        ? "rounded-lg px-4 py-3 text-sm bg-rose-50 text-rose-700 border border-rose-200"
        : "rounded-lg px-4 py-3 text-sm bg-emerald-50 text-emerald-800 border border-emerald-200";
    leadFormAlert.classList.remove("hidden");
  }

  leadForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearFieldErrors();
    automationBox.classList.add("hidden");

    const formData = new FormData(leadForm);
    const payload = {
      full_name: String(formData.get("full_name") || "").trim(),
      email: String(formData.get("email") || "").trim(),
      phone: String(formData.get("phone") || "").trim(),
      company: String(formData.get("company") || "").trim(),
      service_interest: String(formData.get("service_interest") || "").trim(),
      budget_range: String(formData.get("budget_range") || "").trim(),
      message: String(formData.get("message") || "").trim(),
      source: "web_form",
    };

    leadSubmitBtn.disabled = true;
    leadSubmitBtn.textContent = "Submitting & Running Automation...";

    try {
      const res = await fetch("/api/leads", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();

      if (!res.ok) {
        if (data.detail && data.detail.fields) {
          Object.entries(data.detail.fields).forEach(([field, msg]) => {
            const errEl = document.querySelector(`[data-error-for="${field}"]`);
            if (errEl) {
              errEl.textContent = msg;
              errEl.classList.remove("hidden");
            }
          });
          showFormAlert(data.detail.message || "Please review the highlighted fields.", "error");
        } else if (data.detail && data.detail.message) {
          showFormAlert(data.detail.message, "error");
        } else {
          showFormAlert("Please verify all required fields (message must be at least 10 characters).", "error");
        }
        return;
      }

      // Show live automation output
      automationPriorityBadge.textContent = `${data.lead.priority} Priority · Score ${data.lead.lead_score}/100`;
      automationWelcomeText.textContent = data.automation.welcome_message;
      automationStepsList.innerHTML = data.automation.steps_executed
        .map((step) => {
          const pillColor =
            step.status === "success"
              ? "bg-emerald-100 text-emerald-800"
              : step.status === "simulated"
              ? "bg-amber-100 text-amber-800"
              : "bg-rose-100 text-rose-800";
          return `
            <li class="flex items-start justify-between gap-2">
              <span><strong>${escapeHtml(step.workflow_name)}:</strong> ${escapeHtml(step.summary)}</span>
              <span class="shrink-0 uppercase text-[10px] font-bold px-2 py-0.5 rounded-full ${pillColor}">${escapeHtml(step.status)}</span>
            </li>
          `;
        })
        .join("");

      automationBox.classList.remove("hidden");
      leadForm.reset();

      // Also mirror the automatic confirmation inside the chat window for a unified UX
      appendMessage(
        "assistant",
        `Lead #${data.lead.id} received! ${data.automation.welcome_message}`
      );
    } catch {
      showFormAlert("Network error submitting your inquiry. Please try again.", "error");
    } finally {
      leadSubmitBtn.disabled = false;
      leadSubmitBtn.textContent = "Submit Inquiry & Trigger Automation";
    }
  });
})();
