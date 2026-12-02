(() => {
  "use strict";

  const TOKEN_KEY = "homiva_jwt_token";

  const STATUS_LABELS = {
    pendente: "Aguardando proposta",
    proposta_enviada: "Proposta enviada",
    aceito: "Aceito / Em andamento",
    concluido: "Concluído",
    recusado: "Recusado",
    cancelado: "Cancelado",
  };

  const state = {
    token: localStorage.getItem(TOKEN_KEY) || "",
    user: null,
    categories: [],
    services: [],
    activeView: "explore",
    activeTab: "clientQuotes",
    filters: {
      q: "",
      city: "",
      category_id: "",
      min_price: "",
      max_price: "",
      min_rating: "",
      sort: "compatibility",
    },
  };

  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatMoney(value) {
    return Number(value || 0).toLocaleString("pt-BR", {
      style: "currency",
      currency: "BRL",
    });
  }

  function formatRating(avg, count) {
    if (!count) return "Novo profissional";
    return `★ ${Number(avg).toFixed(1)} (${count})`;
  }

  function showToast(message, type = "info") {
    const container = document.getElementById("toastContainer");
    const el = document.createElement("div");
    el.className = `toast toast-${type}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => el.remove(), 3800);
  }

  async function apiFetch(path, options = {}) {
    const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
    if (state.token) {
      headers.Authorization = `Bearer ${state.token}`;
    }

    const res = await fetch(path, { ...options, headers });
    let data = {};
    try {
      data = await res.json();
    } catch {
      data = {};
    }

    if (!res.ok) {
      const detail = typeof data.detail === "string"
        ? data.detail
        : "Não foi possível concluir a operação.";
      throw new Error(detail);
    }
    return data;
  }

  function saveToken(token) {
    state.token = token || "";
    if (state.token) {
      localStorage.setItem(TOKEN_KEY, state.token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  }

  function openModal(title, htmlContent) {
    document.getElementById("modalTitle").textContent = title;
    document.getElementById("modalBody").innerHTML = htmlContent;
    document.getElementById("modalBackdrop").classList.remove("hidden");
  }

  function closeModal() {
    document.getElementById("modalBackdrop").classList.add("hidden");
    document.getElementById("modalBody").innerHTML = "";
  }

  function switchView(viewName) {
    state.activeView = viewName;
    document.querySelectorAll(".view-section").forEach((sec) => sec.classList.remove("active"));
    document.getElementById(viewName === "explore" ? "viewExplore" : "viewAccount").classList.add("active");

    document.querySelectorAll(".main-nav .nav-link[data-view]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === viewName);
    });

    if (viewName === "account") {
      renderAccountArea();
    }
  }

  function switchAccountTab(tabName) {
    state.activeTab = tabName;
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.tab === tabName);
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.id === `tab-${tabName}`);
    });
    loadActiveTabData();
  }

  function renderAuthHeader() {
    const container = document.getElementById("authActions");
    if (!state.user) {
      container.innerHTML = `
        <button type="button" class="btn btn-outline btn-sm" id="headerLoginBtn">Entrar</button>
        <button type="button" class="btn btn-primary btn-sm" id="headerRegisterBtn">Criar conta</button>
      `;
      document.getElementById("headerLoginBtn").addEventListener("click", () => openAuthModal("login"));
      document.getElementById("headerRegisterBtn").addEventListener("click", () => openAuthModal("register"));
      return;
    }

    container.innerHTML = `
      <span class="user-pill">${escapeHtml(state.user.name)}</span>
      <button type="button" class="btn btn-outline btn-sm" id="logoutBtn">Sair</button>
    `;
    document.getElementById("logoutBtn").addEventListener("click", () => {
      saveToken("");
      state.user = null;
      renderAuthHeader();
      if (state.activeView === "account") renderAccountArea();
      showToast("Sessão encerrada.");
    });
  }

  async function refreshCurrentUser() {
    if (!state.token) {
      state.user = null;
      renderAuthHeader();
      return;
    }
    try {
      state.user = await apiFetch("/api/auth/me");
    } catch {
      saveToken("");
      state.user = null;
    }
    renderAuthHeader();
  }

  async function loadCategories() {
    const data = await apiFetch("/api/categories");
    state.categories = data.categories || [];
    renderCategories();
  }

  function renderCategories() {
    const chipsContainer = document.getElementById("categoryChips");
    const select = document.getElementById("filterCategory");
    const currentCat = state.filters.category_id;

    chipsContainer.innerHTML = `
      <button type="button" class="chip ${!currentCat ? "active" : ""}" data-cat="">
        Todas
      </button>
      ${state.categories
        .map(
          (cat) => `
        <button type="button" class="chip ${String(cat.id) === String(currentCat) ? "active" : ""}"
                data-cat="${cat.id}">
          <span>${escapeHtml(cat.icon)}</span>
          <span>${escapeHtml(cat.name)}</span>
        </button>`
        )
        .join("")}
    `;

    chipsContainer.querySelectorAll(".chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        state.filters.category_id = chip.dataset.cat;
        document.getElementById("filterCategory").value = chip.dataset.cat;
        renderCategories();
        loadServices();
      });
    });

    select.innerHTML = `<option value="">Todas as categorias</option>` +
      state.categories
        .map((c) => `<option value="${c.id}">${escapeHtml(c.icon)} ${escapeHtml(c.name)}</option>`)
        .join("");
    select.value = currentCat;
  }

  async function loadServices() {
    const params = new URLSearchParams();
    Object.entries(state.filters).forEach(([key, val]) => {
      if (val !== "" && val !== null && val !== undefined) {
        params.set(key, val);
      }
    });

    const data = await apiFetch(`/api/services?${params.toString()}`);
    state.services = data.services || [];
    renderServices();
  }

  function renderServices() {
    const grid = document.getElementById("servicesGrid");
    const meta = document.getElementById("resultsMeta");
    meta.textContent = `${state.services.length} serviço(s) encontrado(s)`;

    if (!state.services.length) {
      grid.innerHTML = `
        <div class="empty-card" style="grid-column: 1 / -1;">
          <h3>Nenhum serviço encontrado para estes filtros</h3>
          <p class="muted">Tente ampliar a faixa de preço ou limpar os filtros de cidade.</p>
        </div>
      `;
      return;
    }

    grid.innerHTML = state.services
      .map(
        (s) => `
      <article class="service-card">
        <div>
          <div class="service-card-top">
            <span class="cat-badge">${escapeHtml(s.category_icon)} ${escapeHtml(s.category_name)}</span>
            <span class="compat-badge">${s.compatibility_score}% compatível</span>
          </div>
          <h3 class="service-title">${escapeHtml(s.title)}</h3>
          <p class="service-desc">${escapeHtml(s.description)}</p>
        </div>

        <div>
          <div class="provider-line">
            <button type="button" class="btn-link view-provider-btn" data-provider-id="${s.provider_id}">
              ${escapeHtml(s.provider_name)}
            </button>
            <span class="rating-pill">${formatRating(s.avg_rating, s.review_count)}</span>
          </div>
          <p class="muted" style="margin: 6px 0 12px; font-size: 0.85rem;">
            📍 ${escapeHtml(s.city)}${s.neighborhood ? ` • ${escapeHtml(s.neighborhood)}` : ""}
          </p>
          <div class="service-card-footer">
            <div>
              <span class="price-tag">${formatMoney(s.base_price)}</span>
              <span class="price-unit">/ ${escapeHtml(s.price_unit)}</span>
            </div>
            <button type="button" class="btn btn-primary btn-sm open-service-btn" data-service-id="${s.id}">
              Ver / Orçamento
            </button>
          </div>
        </div>
      </article>`
      )
      .join("");

    grid.querySelectorAll(".open-service-btn").forEach((btn) => {
      btn.addEventListener("click", () => openServiceDetailModal(Number(btn.dataset.serviceId)));
    });
    grid.querySelectorAll(".view-provider-btn").forEach((btn) => {
      btn.addEventListener("click", () => openProfessionalModal(Number(btn.dataset.providerId)));
    });
  }

  async function openServiceDetailModal(serviceId) {
    try {
      const data = await apiFetch(`/api/services/${serviceId}`);
      const s = data.service;
      const reviews = data.reviews || [];
      const isOwner = state.user && Number(state.user.id) === Number(s.provider_id);

      const reviewsHtml = reviews.length
        ? reviews
            .map(
              (r) => `
          <div class="review-item">
            <strong>${escapeHtml(r.client_name)}</strong>
            <span class="rating-pill"> • ${"★".repeat(r.rating)}</span>
            <p style="margin: 4px 0 0;">${escapeHtml(r.comment)}</p>
          </div>`
            )
            .join("")
        : `<p class="muted">Ainda sem avaliações registradas.</p>`;

      const quoteActionHtml = !state.user
        ? `<div class="demo-box">
             <p>Entre na sua conta para solicitar um orçamento para este serviço.</p>
             <button type="button" class="btn btn-primary btn-sm" id="modalGoLoginBtn">Entrar ou criar conta</button>
           </div>`
        : isOwner
        ? `<div class="alert-warm">Este anúncio pertence à sua conta profissional.</div>`
        : `<form id="quoteRequestForm">
             <div class="form-group">
               <label for="quoteDesc">Descreva o que você precisa *</label>
               <textarea id="quoteDesc" rows="3" required minlength="8"
                 placeholder="Ex.: Detalhes do serviço, tamanho do cômodo ou problema encontrado..."></textarea>
             </div>
             <div class="form-grid">
               <div class="form-group">
                 <label for="quoteDate">Data/horário pretendido *</label>
                 <input type="text" id="quoteDate" required minlength="4" placeholder="Ex.: 10/12 às 09h" />
               </div>
               <div class="form-group">
                 <label for="quoteLocation">Cidade e bairro *</label>
                 <input type="text" id="quoteLocation" required minlength="3"
                        value="${escapeHtml(s.city)}" />
               </div>
             </div>
             <button type="submit" class="btn btn-primary btn-block">Enviar solicitação de orçamento</button>
           </form>`;

      openModal(
        s.title,
        `
        <div class="service-card-top">
          <span class="cat-badge">${escapeHtml(s.category_icon)} ${escapeHtml(s.category_name)}</span>
          <span class="rating-pill">${formatRating(s.avg_rating, s.review_count)} • ${s.completed_jobs} concluído(s)</span>
        </div>
        <p style="margin-top: 12px;">${escapeHtml(s.description)}</p>
        <p class="muted">
          📍 ${escapeHtml(s.city)}${s.neighborhood ? ` - ${escapeHtml(s.neighborhood)}` : ""} •
          🕒 ${escapeHtml(s.availability)}
        </p>
        <p><strong>Valor de referência:</strong> ${formatMoney(s.base_price)} / ${escapeHtml(s.price_unit)}</p>

        <div class="modal-section">
          <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
            <strong>Profissional: ${escapeHtml(s.provider_name)}</strong>
            <button type="button" class="btn-link" id="modalViewProBtn">Ver perfil completo</button>
          </div>
          <p class="muted" style="margin:6px 0 0;">${escapeHtml(s.provider_bio)}</p>
        </div>

        <div class="modal-section">
          <h3 style="margin-top:0;">Solicitar orçamento</h3>
          ${quoteActionHtml}
        </div>

        <div class="modal-section">
          <h3 style="margin-top:0;">Avaliações recentes</h3>
          ${reviewsHtml}
        </div>
        `
      );

      document.getElementById("modalViewProBtn").addEventListener("click", () => {
        openProfessionalModal(Number(s.provider_id));
      });

      const loginBtn = document.getElementById("modalGoLoginBtn");
      if (loginBtn) {
        loginBtn.addEventListener("click", () => openAuthModal("login"));
      }

      const quoteForm = document.getElementById("quoteRequestForm");
      if (quoteForm) {
        quoteForm.addEventListener("submit", async (e) => {
          e.preventDefault();
          try {
            await apiFetch("/api/quotes", {
              method: "POST",
              body: JSON.stringify({
                service_id: serviceId,
                description: document.getElementById("quoteDesc").value,
                preferred_date: document.getElementById("quoteDate").value,
                location: document.getElementById("quoteLocation").value,
              }),
            });
            closeModal();
            showToast("Solicitação de orçamento enviada!", "success");
            switchView("account");
            switchAccountTab("clientQuotes");
          } catch (err) {
            showToast(err.message, "error");
          }
        });
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function openProfessionalModal(userId) {
    try {
      const data = await apiFetch(`/api/professionals/${userId}`);
      const p = data.professional;
      const services = data.services || [];
      const reviews = data.reviews || [];

      openModal(
        p.display_name,
        `
        <p class="rating-pill">${formatRating(p.avg_rating, p.review_count)} • ${p.completed_jobs} serviço(s) concluído(s)</p>
        <p>${escapeHtml(p.bio)}</p>
        <p class="muted">
          📍 ${escapeHtml(p.city)}${p.neighborhoods ? ` (${escapeHtml(p.neighborhoods)})` : ""}
          ${p.specialties ? `<br/>🛠️ ${escapeHtml(p.specialties)}` : ""}
        </p>

        <div class="modal-section">
          <h3 style="margin-top:0;">Anúncios ativos (${services.length})</h3>
          ${
            services.length
              ? services
                  .map(
                    (s) => `
              <div class="review-item" style="display:flex; justify-content:space-between; align-items:center; gap:10px;">
                <div>
                  <strong>${escapeHtml(s.category_icon)} ${escapeHtml(s.title)}</strong>
                  <div class="muted">${formatMoney(s.base_price)} / ${escapeHtml(s.price_unit)}</div>
                </div>
                <button type="button" class="btn btn-outline btn-sm pro-svc-btn" data-id="${s.id}">Abrir</button>
              </div>`
                  )
                  .join("")
              : `<p class="muted">Nenhum anúncio ativo no momento.</p>`
          }
        </div>

        <div class="modal-section">
          <h3 style="margin-top:0;">Avaliações de clientes</h3>
          ${
            reviews.length
              ? reviews
                  .map(
                    (r) => `
              <div class="review-item">
                <strong>${escapeHtml(r.client_name)}</strong>
                <span class="rating-pill"> • ${"★".repeat(r.rating)}</span>
                <div class="muted" style="font-size:0.82rem;">${escapeHtml(r.service_title)}</div>
                <p style="margin:4px 0 0;">${escapeHtml(r.comment)}</p>
              </div>`
                  )
                  .join("")
              : `<p class="muted">Sem avaliações ainda.</p>`
          }
        </div>
        `
      );

      document.querySelectorAll(".pro-svc-btn").forEach((btn) => {
        btn.addEventListener("click", () => openServiceDetailModal(Number(btn.dataset.id)));
      });
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function openAuthModal(mode = "login") {
    const isRegister = mode === "register";
    openModal(
      isRegister ? "Criar conta única HOMIVA" : "Entrar no HOMIVA",
      `
      <div style="display:flex; gap:8px; margin-bottom:16px;">
        <button type="button" class="tab-btn ${!isRegister ? "active" : ""}" id="switchToLogin">Entrar</button>
        <button type="button" class="tab-btn ${isRegister ? "active" : ""}" id="switchToRegister">Criar conta</button>
      </div>

      <form id="authForm">
        ${
          isRegister
            ? `<div class="form-group">
                 <label for="authName">Nome completo *</label>
                 <input type="text" id="authName" required minlength="2" placeholder="Seu nome" />
               </div>`
            : ""
        }
        <div class="form-group">
          <label for="authEmail">E-mail *</label>
          <input type="email" id="authEmail" required placeholder="voce@exemplo.com" />
        </div>
        <div class="form-group">
          <label for="authPassword">Senha *</label>
          <input type="password" id="authPassword" required minlength="6" placeholder="Mínimo 6 caracteres" />
        </div>
        <button type="submit" class="btn btn-primary btn-block">
          ${isRegister ? "Criar conta" : "Entrar"}
        </button>
      </form>

      ${
        !isRegister
          ? `<div class="demo-box">
               <p><strong>Acesso rápido de demonstração (senha: homiva123):</strong></p>
               <div class="demo-buttons">
                 <button type="button" class="btn btn-outline btn-sm demo-login" data-email="cliente@homiva.com">
                   Cliente (Ana Clara)
                 </button>
                 <button type="button" class="btn btn-outline btn-sm demo-login" data-email="mariana@homiva.com">
                   Profissional (Mariana)
                 </button>
                 <button type="button" class="btn btn-outline btn-sm demo-login" data-email="carlos@homiva.com">
                   Profissional (Carlos)
                 </button>
               </div>
             </div>`
          : ""
      }
      `
    );

    document.getElementById("switchToLogin").addEventListener("click", () => openAuthModal("login"));
    document.getElementById("switchToRegister").addEventListener("click", () => openAuthModal("register"));

    document.querySelectorAll(".demo-login").forEach((btn) => {
      btn.addEventListener("click", async () => {
        document.getElementById("authEmail").value = btn.dataset.email;
        document.getElementById("authPassword").value = "homiva123";
        document.getElementById("authForm").requestSubmit();
      });
    });

    document.getElementById("authForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const endpoint = isRegister ? "/api/auth/register" : "/api/auth/login";
      const payload = {
        email: document.getElementById("authEmail").value,
        password: document.getElementById("authPassword").value,
      };
      if (isRegister) {
        payload.name = document.getElementById("authName").value;
      }

      try {
        const res = await apiFetch(endpoint, {
          method: "POST",
          body: JSON.stringify(payload),
        });
        saveToken(res.access_token);
        state.user = res.user;
        renderAuthHeader();
        closeModal();
        showToast(isRegister ? "Conta criada com sucesso!" : "Bem-vindo(a) de volta!", "success");
        if (state.activeView === "account") {
          renderAccountArea();
        }
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  }

  function renderAccountArea() {
    const guest = document.getElementById("accountGuestNotice");
    const workspace = document.getElementById("accountWorkspace");

    if (!state.user) {
      guest.classList.remove("hidden");
      workspace.classList.add("hidden");
      return;
    }

    guest.classList.add("hidden");
    workspace.classList.remove("hidden");
    document.getElementById("accountGreeting").textContent = `Olá, ${state.user.name}`;
    document.getElementById("accountRoleSummary").textContent = state.user.has_professional_profile
      ? "Conta única ativa • Você pode contratar serviços e gerenciar seus anúncios."
      : "Conta única ativa • Você pode contratar serviços e ativar seu perfil profissional quando quiser.";

    loadActiveTabData();
  }

  function loadActiveTabData() {
    if (!state.user) return;
    if (state.activeTab === "clientQuotes") loadQuotes("client");
    if (state.activeTab === "providerQuotes") loadQuotes("provider");
    if (state.activeTab === "myServices") loadMyServices();
    if (state.activeTab === "proProfile") loadMyProfile();
  }

  async function loadQuotes(role) {
    const targetId = role === "client" ? "clientQuotesList" : "providerQuotesList";
    const container = document.getElementById(targetId);
    container.innerHTML = `<div class="card">Carregando...</div>`;

    try {
      const data = await apiFetch(`/api/quotes?role=${role}`);
      const quotes = data.quotes || [];

      if (!quotes.length) {
        container.innerHTML = `
          <div class="empty-card">
            <p class="muted">
              ${
                role === "client"
                  ? "Você ainda não enviou solicitações de orçamento."
                  : "Você ainda não recebeu solicitações de orçamento."
              }
            </p>
          </div>
        `;
        return;
      }

      container.innerHTML = quotes
        .map((q) => renderQuoteCard(q, role))
        .join("");

      bindQuoteActions(container, role);
    } catch (err) {
      container.innerHTML = `<div class="card">${escapeHtml(err.message)}</div>`;
    }
  }

  function renderQuoteCard(q, role) {
    const statusLabel = STATUS_LABELS[q.status] || q.status;
    const counterparty = role === "client" ? `Profissional: ${q.provider_name}` : `Cliente: ${q.client_name}`;

    const proposalBlock = q.proposed_price
      ? `<div class="proposal-box">
           <strong>Proposta: ${formatMoney(q.proposed_price)}</strong>
           <span> • Prazo estimado: ${escapeHtml(q.estimated_duration)}</span>
           <p style="margin: 6px 0 0;">${escapeHtml(q.proposal_notes)}</p>
         </div>`
      : "";

    const actions = [];
    if (role === "provider" && q.status === "pendente") {
      actions.push(`<button type="button" class="btn btn-primary btn-sm q-propose" data-id="${q.id}">Enviar proposta</button>`);
      actions.push(`<button type="button" class="btn btn-danger btn-sm q-action" data-action="reject" data-id="${q.id}">Recusar</button>`);
    }
    if (role === "client" && q.status === "proposta_enviada") {
      actions.push(`<button type="button" class="btn btn-success btn-sm q-action" data-action="accept" data-id="${q.id}">Aceitar proposta</button>`);
      actions.push(`<button type="button" class="btn btn-danger btn-sm q-action" data-action="reject" data-id="${q.id}">Recusar</button>`);
    }
    if (q.status === "aceito") {
      actions.push(`<button type="button" class="btn btn-success btn-sm q-action" data-action="complete" data-id="${q.id}">Marcar como concluído</button>`);
    }
    if (["pendente", "proposta_enviada", "aceito"].includes(q.status)) {
      actions.push(`<button type="button" class="btn btn-outline btn-sm q-action" data-action="cancel" data-id="${q.id}">Cancelar</button>`);
    }
    if (role === "client" && q.status === "concluido" && !q.has_review) {
      actions.push(`<button type="button" class="btn btn-primary btn-sm q-review" data-id="${q.id}">Avaliar serviço</button>`);
    }
    if (q.has_review) {
      actions.push(`<span class="cat-badge">✓ Avaliado</span>`);
    }

    return `
      <article class="card">
        <div class="quote-card-head">
          <div>
            <strong>${escapeHtml(q.service_title)}</strong>
            <div class="muted" style="font-size:0.86rem;">
              ${escapeHtml(counterparty)} • ${escapeHtml(q.category_name)}
            </div>
          </div>
          <span class="status-badge status-${escapeHtml(q.status)}">${escapeHtml(statusLabel)}</span>
        </div>
        <p style="margin: 6px 0;">${escapeHtml(q.description)}</p>
        <p class="muted" style="margin: 0; font-size:0.86rem;">
          📅 ${escapeHtml(q.preferred_date)} • 📍 ${escapeHtml(q.location)}
        </p>
        ${proposalBlock}
        <div class="card-actions">${actions.join("")}</div>
      </article>
    `;
  }

  function bindQuoteActions(container, role) {
    container.querySelectorAll(".q-action").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await apiFetch(`/api/quotes/${btn.dataset.id}/${btn.dataset.action}`, { method: "POST" });
          showToast("Status do orçamento atualizado!", "success");
          loadQuotes(role);
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });

    container.querySelectorAll(".q-propose").forEach((btn) => {
      btn.addEventListener("click", () => openProposalModal(Number(btn.dataset.id)));
    });

    container.querySelectorAll(".q-review").forEach((btn) => {
      btn.addEventListener("click", () => openReviewModal(Number(btn.dataset.id)));
    });
  }

  function openProposalModal(quoteId) {
    openModal(
      "Enviar proposta de orçamento",
      `
      <form id="proposalForm">
        <div class="form-group">
          <label for="propPrice">Valor proposto (R$) *</label>
          <input type="number" id="propPrice" required min="1" step="0.01" placeholder="Ex.: 220.00" />
        </div>
        <div class="form-group">
          <label for="propDuration">Prazo / duração estimada *</label>
          <input type="text" id="propDuration" required minlength="2" placeholder="Ex.: 3 horas ou 1 dia útil" />
        </div>
        <div class="form-group">
          <label for="propNotes">O que está incluso / observações *</label>
          <textarea id="propNotes" rows="3" required minlength="4"
                    placeholder="Ex.: Inclui ferramentas e deslocamento."></textarea>
        </div>
        <button type="submit" class="btn btn-primary btn-block">Enviar proposta</button>
      </form>
      `
    );

    document.getElementById("proposalForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await apiFetch(`/api/quotes/${quoteId}/proposal`, {
          method: "POST",
          body: JSON.stringify({
            proposed_price: Number(document.getElementById("propPrice").value),
            estimated_duration: document.getElementById("propDuration").value,
            proposal_notes: document.getElementById("propNotes").value,
          }),
        });
        closeModal();
        showToast("Proposta enviada ao cliente!", "success");
        loadQuotes("provider");
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  }

  function openReviewModal(quoteId) {
    openModal(
      "Avaliar serviço concluído",
      `
      <form id="reviewForm">
        <div class="form-group">
          <label for="revRating">Nota (1 a 5 estrelas) *</label>
          <select id="revRating" required>
            <option value="5">5 ★ — Excelente</option>
            <option value="4">4 ★ — Muito bom</option>
            <option value="3">3 ★ — Bom</option>
            <option value="2">2 ★ — Regular</option>
            <option value="1">1 ★ — Insatisfatório</option>
          </select>
        </div>
        <div class="form-group">
          <label for="revComment">Comentário *</label>
          <textarea id="revComment" rows="3" required minlength="4"
                    placeholder="Conte como foi o atendimento e a qualidade do serviço..."></textarea>
        </div>
        <button type="submit" class="btn btn-primary btn-block">Publicar avaliação</button>
      </form>
      `
    );

    document.getElementById("reviewForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await apiFetch("/api/reviews", {
          method: "POST",
          body: JSON.stringify({
            quote_id: quoteId,
            rating: Number(document.getElementById("revRating").value),
            comment: document.getElementById("revComment").value,
          }),
        });
        closeModal();
        showToast("Avaliação registrada! Obrigado.", "success");
        loadQuotes("client");
        loadServices();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  }

  async function loadMyProfile() {
    try {
      const data = await apiFetch("/api/profile");
      const p = data.profile;
      document.getElementById("profDisplayName").value = p ? p.display_name : state.user.name;
      document.getElementById("profCity").value = p ? p.city : "";
      document.getElementById("profNeighborhoods").value = p ? p.neighborhoods : "";
      document.getElementById("profPhone").value = p ? p.phone : "";
      document.getElementById("profSpecialties").value = p ? p.specialties : "";
      document.getElementById("profBio").value = p ? p.bio : "";
      document.getElementById("profIsActive").checked = p ? Boolean(p.is_active) : true;
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function loadMyServices() {
    const container = document.getElementById("myServicesList");
    const banner = document.getElementById("proRequiredBanner");
    banner.classList.toggle("hidden", Boolean(state.user.has_professional_profile));

    try {
      const data = await apiFetch("/api/my/services");
      const list = data.services || [];
      if (!list.length) {
        container.innerHTML = `
          <div class="empty-card">
            <p class="muted">Você ainda não publicou nenhum anúncio.</p>
          </div>
        `;
        return;
      }

      container.innerHTML = list
        .map(
          (s) => `
        <article class="card">
          <div class="quote-card-head">
            <div>
              <strong>${escapeHtml(s.category_icon)} ${escapeHtml(s.title)}</strong>
              <div class="muted" style="font-size:0.86rem;">
                ${escapeHtml(s.category_name)} • ${escapeHtml(s.city)} • ${formatMoney(s.base_price)} / ${escapeHtml(s.price_unit)}
              </div>
            </div>
            <span class="status-badge ${s.is_active ? "status-concluido" : "status-cancelado"}">
              ${s.is_active ? "Ativo" : "Pausado"}
            </span>
          </div>
          <p style="margin:6px 0 0;">${escapeHtml(s.description)}</p>
          <div class="card-actions">
            <button type="button" class="btn btn-outline btn-sm svc-edit" data-id="${s.id}">Editar</button>
            <button type="button" class="btn btn-outline btn-sm svc-toggle" data-id="${s.id}" data-active="${s.is_active}">
              ${s.is_active ? "Pausar" : "Ativar"}
            </button>
            <button type="button" class="btn btn-danger btn-sm svc-delete" data-id="${s.id}">Excluir</button>
          </div>
        </article>`
        )
        .join("");

      container.querySelectorAll(".svc-edit").forEach((btn) => {
        const svc = list.find((item) => item.id === Number(btn.dataset.id));
        btn.addEventListener("click", () => openServiceFormModal(svc));
      });

      container.querySelectorAll(".svc-toggle").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const nextActive = btn.dataset.active !== "true";
          try {
            await apiFetch(`/api/services/${btn.dataset.id}`, {
              method: "PATCH",
              body: JSON.stringify({ is_active: nextActive }),
            });
            showToast(nextActive ? "Anúncio ativado." : "Anúncio pausado.", "success");
            loadMyServices();
            loadServices();
          } catch (err) {
            showToast(err.message, "error");
          }
        });
      });

      container.querySelectorAll(".svc-delete").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await apiFetch(`/api/services/${btn.dataset.id}`, { method: "DELETE" });
            showToast("Anúncio removido.", "success");
            loadMyServices();
            loadServices();
          } catch (err) {
            showToast(err.message, "error");
          }
        });
      });
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function openServiceFormModal(existing = null) {
    if (!state.user || !state.user.has_professional_profile) {
      showToast("Ative seu perfil profissional primeiro.", "error");
      switchAccountTab("proProfile");
      return;
    }

    const catOptions = state.categories
      .map(
        (c) => `<option value="${c.id}" ${existing && existing.category_id === c.id ? "selected" : ""}>
          ${escapeHtml(c.icon)} ${escapeHtml(c.name)}
        </option>`
      )
      .join("");

    openModal(
      existing ? "Editar anúncio" : "Publicar novo serviço",
      `
      <form id="serviceEditorForm">
        <div class="form-group">
          <label for="svcTitle">Título do anúncio *</label>
          <input type="text" id="svcTitle" required minlength="4" maxlength="120"
                 value="${existing ? escapeHtml(existing.title) : ""}"
                 placeholder="Ex.: Instalação de tomadas e disjuntores" />
        </div>
        <div class="form-grid">
          <div class="form-group">
            <label for="svcCategory">Categoria *</label>
            <select id="svcCategory" required>${catOptions}</select>
          </div>
          <div class="form-group">
            <label for="svcPrice">Preço de referência (R$) *</label>
            <input type="number" id="svcPrice" required min="1" step="0.01"
                   value="${existing ? existing.base_price : ""}" placeholder="150" />
          </div>
          <div class="form-group">
            <label for="svcUnit">Unidade de cobrança *</label>
            <input type="text" id="svcUnit" required minlength="2" maxlength="30"
                   value="${existing ? escapeHtml(existing.price_unit) : "serviço"}" />
          </div>
          <div class="form-group">
            <label for="svcAvail">Disponibilidade *</label>
            <input type="text" id="svcAvail" required minlength="2" maxlength="100"
                   value="${existing ? escapeHtml(existing.availability) : "Seg a Sáb • 08h às 18h"}" />
          </div>
          <div class="form-group">
            <label for="svcCity">Cidade *</label>
            <input type="text" id="svcCity" required minlength="2" maxlength="80"
                   value="${existing ? escapeHtml(existing.city) : ""}" placeholder="Ex.: São Paulo" />
          </div>
          <div class="form-group">
            <label for="svcNeighborhood">Bairro</label>
            <input type="text" id="svcNeighborhood" maxlength="80"
                   value="${existing ? escapeHtml(existing.neighborhood) : ""}" placeholder="Ex.: Moema" />
          </div>
        </div>
        <div class="form-group">
          <label for="svcDesc">Descrição do serviço *</label>
          <textarea id="svcDesc" rows="3" required minlength="10" maxlength="1500"
                    placeholder="Explique o que está incluso e diferenciais do seu trabalho...">${existing ? escapeHtml(existing.description) : ""}</textarea>
        </div>
        <button type="submit" class="btn btn-primary btn-block">
          ${existing ? "Salvar alterações" : "Publicar anúncio"}
        </button>
      </form>
      `
    );

    document.getElementById("serviceEditorForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        title: document.getElementById("svcTitle").value,
        category_id: Number(document.getElementById("svcCategory").value),
        base_price: Number(document.getElementById("svcPrice").value),
        price_unit: document.getElementById("svcUnit").value,
        availability: document.getElementById("svcAvail").value,
        city: document.getElementById("svcCity").value,
        neighborhood: document.getElementById("svcNeighborhood").value,
        description: document.getElementById("svcDesc").value,
      };
      try {
        if (existing) {
          await apiFetch(`/api/services/${existing.id}`, {
            method: "PUT",
            body: JSON.stringify(payload),
          });
        } else {
          await apiFetch("/api/services", {
            method: "POST",
            body: JSON.stringify(payload),
          });
        }
        closeModal();
        showToast(existing ? "Anúncio atualizado!" : "Serviço publicado!", "success");
        loadMyServices();
        loadServices();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  }

  function bindGlobalEvents() {
    document.getElementById("brandLink").addEventListener("click", (e) => {
      e.preventDefault();
      switchView("explore");
    });

    document.querySelectorAll(".main-nav .nav-link[data-view]").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });

    document.getElementById("navAdvertiseBtn").addEventListener("click", () => {
      if (!state.user) {
        openAuthModal("login");
        return;
      }
      switchView("account");
      switchAccountTab(state.user.has_professional_profile ? "myServices" : "proProfile");
    });

    document.getElementById("accountLoginCta").addEventListener("click", () => openAuthModal("login"));
    document.getElementById("goExploreBtn").addEventListener("click", () => switchView("explore"));
    document.getElementById("newServiceBtn").addEventListener("click", () => openServiceFormModal(null));

    document.querySelectorAll(".account-tabs .tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchAccountTab(btn.dataset.tab));
    });

    document.getElementById("searchForm").addEventListener("submit", (e) => {
      e.preventDefault();
      state.filters.q = document.getElementById("searchQuery").value.trim();
      state.filters.city = document.getElementById("searchCity").value.trim();
      loadServices();
    });

    document.getElementById("sortSelect").addEventListener("change", (e) => {
      state.filters.sort = e.target.value;
      loadServices();
    });

    document.getElementById("toggleFiltersBtn").addEventListener("click", () => {
      document.getElementById("filtersPanel").classList.toggle("open");
    });

    document.getElementById("applyFiltersBtn").addEventListener("click", () => {
      state.filters.category_id = document.getElementById("filterCategory").value;
      state.filters.min_price = document.getElementById("filterMinPrice").value;
      state.filters.max_price = document.getElementById("filterMaxPrice").value;
      state.filters.min_rating = document.getElementById("filterMinRating").value;
      renderCategories();
      loadServices();
    });

    document.getElementById("clearFiltersBtn").addEventListener("click", () => {
      state.filters = {
        q: "",
        city: "",
        category_id: "",
        min_price: "",
        max_price: "",
        min_rating: "",
        sort: "compatibility",
      };
      document.getElementById("searchQuery").value = "";
      document.getElementById("searchCity").value = "";
      document.getElementById("filterCategory").value = "";
      document.getElementById("filterMinPrice").value = "";
      document.getElementById("filterMaxPrice").value = "";
      document.getElementById("filterMinRating").value = "";
      document.getElementById("sortSelect").value = "compatibility";
      renderCategories();
      loadServices();
    });

    document.getElementById("profileForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await apiFetch("/api/profile", {
          method: "PUT",
          body: JSON.stringify({
            display_name: document.getElementById("profDisplayName").value,
            city: document.getElementById("profCity").value,
            neighborhoods: document.getElementById("profNeighborhoods").value,
            phone: document.getElementById("profPhone").value,
            specialties: document.getElementById("profSpecialties").value,
            bio: document.getElementById("profBio").value,
            is_active: document.getElementById("profIsActive").checked,
          }),
        });
        await refreshCurrentUser();
        document.getElementById("accountRoleSummary").textContent = res.profile.is_active
          ? "Conta única ativa • Você pode contratar serviços e gerenciar seus anúncios."
          : "Conta única ativa • Perfil profissional pausado.";
        showToast("Perfil profissional salvo com sucesso!", "success");
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    document.getElementById("modalCloseBtn").addEventListener("click", closeModal);
    document.getElementById("modalBackdrop").addEventListener("click", (e) => {
      if (e.target.id === "modalBackdrop") closeModal();
    });
  }

  async function init() {
    bindGlobalEvents();
    await refreshCurrentUser();
    await Promise.all([loadCategories(), loadServices()]);
  }

  init();
})();
