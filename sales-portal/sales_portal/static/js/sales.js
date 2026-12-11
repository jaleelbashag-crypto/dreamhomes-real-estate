/* DreamHomes Sales Portal - front-end logic for every page.
   Each page template sets <body data-page="...">; the matching init function below runs. */
(() => {
  "use strict";

  const BASE = "/portal/sales";
  const API = BASE + "/api";
  const LOGIN_URL = "/login";          // login page of the auth module
  const ROLE = document.body.dataset.role;
  const IS_MANAGER = ROLE === "manager" || ROLE === "admin";

  /* ---------------------------------------------------------- helpers */
  const $ = (sel, el = document) => el.querySelector(sel);
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const slug = (v) => String(v).toLowerCase().replace(/\s+/g, "-");
  const badge = (v) => (v ? `<span class="badge b-${esc(slug(v))}">${esc(v)}</span>` : "");
  const money = (n) => (n == null || n === "" ? "–" : "₹" + Number(n).toLocaleString("en-IN", { maximumFractionDigits: 0 }));
  const moneyShort = (n) => {
    n = Number(n || 0);
    if (n >= 1e7) return "₹" + (n / 1e7).toFixed(2) + " Cr";
    if (n >= 1e5) return "₹" + (n / 1e5).toFixed(1) + " L";
    return "₹" + n.toLocaleString("en-IN");
  };
  const toDate = (iso) => new Date(iso.length === 10 ? iso + "T00:00" : iso);
  const fmtDateTime = (iso) => (iso ? toDate(iso).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) : "–");
  const fmtDate = (iso) => (iso ? toDate(iso).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "–");

  async function api(method, path, body) {
    const res = await fetch(API + path, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
    let data = {};
    try { data = await res.json(); } catch (e) { /* empty body */ }
    if (res.status === 401) { location.href = LOGIN_URL; throw new Error("Please log in again."); }
    if (!res.ok) throw new Error(data.error || "Something went wrong. Please try again.");
    return data;
  }

  let toastTimer;
  function toast(message, isError = false) {
    const el = $("#toast");
    el.textContent = message;
    el.classList.toggle("error", isError);
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 3200);
  }

  const debounce = (fn, ms = 300) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

  /* ---------------------------------------------------------- layout: menu + logout */
  function initShell() {
    const sidebar = $("#sidebar"), scrim = $("#scrim");
    const toggle = (open) => { sidebar.classList.toggle("open", open); scrim.classList.toggle("show", open); };
    $("#menuBtn").addEventListener("click", () => toggle(!sidebar.classList.contains("open")));
    scrim.addEventListener("click", () => toggle(false));
    $("#logoutBtn").addEventListener("click", async () => {
      try {
        const res = await fetch("/api/logout", { method: "POST" });   // endpoint from the auth module
        const data = await res.json().catch(() => ({}));
        location.href = data.redirect || LOGIN_URL;
      } catch (e) { location.href = LOGIN_URL; }
    });
  }

  /* ---------------------------------------------------------- list pages (config driven) */
  let OPT = {};
  let AGENTS = [];
  let LEADS_CACHE = null;

  const assignedCol = { label: "Assigned to", render: (r) => esc(r.assigned_name || "Unassigned"), managerOnly: true };

  function pageConfigs() {
    const text = (name, label, extra = {}) => ({ name, label, type: "text", ...extra });
    return {
      leads: {
        title: "lead", endpoint: "leads", searchHint: "Search name, phone, property",
        filters: [["status", "All stages", OPT.lead_status], ["priority", "Any priority", OPT.priority], ["source", "Any source", OPT.source]],
        columns: [
          { label: "Lead", render: (r) => `<div class="cell-main"><strong>${esc(r.full_name)}</strong><span>${esc(r.phone)}${r.city ? " · " + esc(r.city) : ""}</span></div>` },
          { label: "Property interest", render: (r) => esc(r.property_interest || "–") },
          { label: "Budget", render: (r) => money(r.budget) },
          { label: "Source", render: (r) => esc(r.source) },
          { label: "Priority", render: (r) => badge(r.priority) },
          { label: "Stage", render: (r) => badge(r.status) },
          assignedCol,
        ],
        fields: [
          text("full_name", "Full name", { required: true }),
          { name: "phone", label: "Mobile number", type: "tel", required: true, placeholder: "10-digit number" },
          { name: "email", label: "Email", type: "email" },
          text("city", "City"),
          { name: "source", label: "Source", type: "select", options: OPT.source },
          { name: "priority", label: "Priority", type: "select", options: OPT.priority, default: "Warm" },
          { name: "status", label: "Stage", type: "select", options: OPT.lead_status },
          { name: "budget", label: "Budget (₹)", type: "number" },
          text("property_interest", "Property interest", { full: true }),
          { name: "assigned_to", label: "Assign to", type: "agent", managerOnly: true, full: true },
          { name: "notes", label: "Notes", type: "textarea", full: true },
        ],
      },
      enquiries: {
        title: "enquiry", endpoint: "enquiries", searchHint: "Search name, phone, property",
        filters: [["status", "All statuses", OPT.enquiry_status], ["source", "Any source", OPT.source]],
        columns: [
          { label: "Customer", render: (r) => `<div class="cell-main"><strong>${esc(r.customer_name)}</strong><span>${esc(r.phone)}</span></div>` },
          { label: "Property", render: (r) => esc(r.property_interest || "–") },
          { label: "Message", render: (r) => esc((r.message || "–").slice(0, 70)) },
          { label: "Source", render: (r) => esc(r.source) },
          { label: "Received", render: (r) => fmtDate(r.created_at) },
          { label: "Status", render: (r) => badge(r.status) },
          assignedCol,
        ],
        fields: [
          text("customer_name", "Customer name", { required: true }),
          { name: "phone", label: "Mobile number", type: "tel", required: true, placeholder: "10-digit number" },
          { name: "email", label: "Email", type: "email" },
          { name: "source", label: "Source", type: "select", options: OPT.source },
          text("property_interest", "Property they asked about", { full: true }),
          { name: "status", label: "Status", type: "select", options: OPT.enquiry_status },
          { name: "assigned_to", label: "Assign to", type: "agent", managerOnly: true },
          { name: "message", label: "Message", type: "textarea", full: true },
        ],
        rowActions: (r) => (r.lead_id ? "" : `<button class="btn btn-ghost btn-small" data-act="convert" data-id="${r.id}">Convert to lead</button>`),
      },
      followups: {
        title: "follow-up", endpoint: "followups", searchHint: "Search lead or notes",
        filters: [["when", "Any time", [["today", "Due today"], ["overdue", "Overdue"], ["upcoming", "Upcoming"]]], ["status", "All statuses", OPT.followup_status], ["type", "Any type", OPT.followup_type]],
        columns: [
          { label: "Lead", render: (r) => `<div class="cell-main"><strong>${esc(r.lead_name)}</strong><span>${esc(r.lead_phone)}</span></div>` },
          { label: "Due", render: (r) => `<span class="${r.status === "Pending" && toDate(r.due_at) < new Date() ? "overdue" : ""}">${fmtDateTime(r.due_at)}</span>` },
          { label: "Type", render: (r) => esc(r.type) },
          { label: "Notes", render: (r) => esc((r.notes || "–").slice(0, 80)) },
          { label: "Status", render: (r) => badge(r.status) },
          assignedCol,
        ],
        fields: [
          { name: "lead_id", label: "Lead", type: "lead", required: true, full: true },
          { name: "due_at", label: "Due date and time", type: "datetime-local", required: true },
          { name: "type", label: "Type", type: "select", options: OPT.followup_type },
          { name: "status", label: "Status", type: "select", options: OPT.followup_status },
          { name: "notes", label: "Notes", type: "textarea", full: true },
        ],
        rowActions: (r) => (r.status === "Pending" ? `<button class="btn btn-good btn-small" data-act="done" data-id="${r.id}">Mark done</button>` : ""),
      },
      visits: {
        title: "site visit", endpoint: "visits", searchHint: "Search lead or property",
        filters: [["when", "Any time", [["today", "Today"], ["upcoming", "Upcoming"], ["overdue", "Past, not updated"]]], ["status", "All statuses", OPT.visit_status]],
        columns: [
          { label: "Lead", render: (r) => `<div class="cell-main"><strong>${esc(r.lead_name)}</strong><span>${esc(r.lead_phone)}</span></div>` },
          { label: "Property", render: (r) => esc(r.property_title) },
          { label: "Visit", render: (r) => fmtDateTime(r.visit_at) },
          { label: "Status", render: (r) => badge(r.status) },
          { label: "Feedback", render: (r) => esc((r.feedback || "–").slice(0, 70)) },
          assignedCol,
        ],
        fields: [
          { name: "lead_id", label: "Lead", type: "lead", required: true, full: true },
          text("property_title", "Property", { required: true, full: true }),
          { name: "visit_at", label: "Visit date and time", type: "datetime-local", required: true },
          { name: "status", label: "Status", type: "select", options: OPT.visit_status },
          { name: "feedback", label: "Visit feedback", type: "textarea", full: true },
        ],
        rowActions: (r) => (r.status === "Scheduled" ? `<button class="btn btn-good btn-small" data-act="complete" data-id="${r.id}">Mark completed</button>` : ""),
      },
      quotations: {
        title: "quotation", endpoint: "quotations", searchHint: "Search lead, property, quote no.",
        filters: [["status", "All statuses", OPT.quote_status]],
        columns: [
          { label: "Quote", render: (r) => `<div class="cell-main"><strong>${esc(r.quote_no || "–")}</strong><span>${esc(r.lead_name)}</span></div>` },
          { label: "Property", render: (r) => esc(r.property_title) },
          { label: "Base price", render: (r) => money(r.base_price) },
          { label: "Discount", render: (r) => money(r.discount) },
          { label: "Total with GST", render: (r) => `<strong>${money(r.total_amount)}</strong>` },
          { label: "Valid until", render: (r) => fmtDate(r.valid_until) },
          { label: "Status", render: (r) => badge(r.status) },
          assignedCol,
        ],
        fields: [
          { name: "lead_id", label: "Lead", type: "lead", required: true, full: true },
          text("property_title", "Property", { required: true, full: true }),
          { name: "base_price", label: "Base price (₹)", type: "number", required: true },
          { name: "discount", label: "Discount (₹)", type: "number", default: 0 },
          { name: "gst_percent", label: "GST (%)", type: "number", default: 5 },
          { name: "valid_until", label: "Valid until", type: "date" },
          { name: "status", label: "Status", type: "select", options: OPT.quote_status },
          { name: "notes", label: "Notes", type: "textarea", full: true },
        ],
        liveTotal: true,
      },
      bookings: {
        title: "booking request", endpoint: "bookings", searchHint: "Search lead, property, booking no.",
        filters: [["status", "All statuses", OPT.booking_status], ["payment_mode", "Any payment mode", OPT.payment_mode]],
        columns: [
          { label: "Booking", render: (r) => `<div class="cell-main"><strong>${esc(r.booking_no || "–")}</strong><span>${esc(r.lead_name)}</span></div>` },
          { label: "Property", render: (r) => `${esc(r.property_title)}${r.unit_no ? `<br><span class="muted">Unit ${esc(r.unit_no)}</span>` : ""}` },
          { label: "Amount", render: (r) => `<strong>${money(r.booking_amount)}</strong>` },
          { label: "Payment", render: (r) => esc(r.payment_mode) },
          { label: "Requested", render: (r) => fmtDate(r.created_at) },
          { label: "Status", render: (r) => badge(r.status) },
          assignedCol,
        ],
        fields: [
          { name: "lead_id", label: "Lead", type: "lead", required: true, full: true },
          text("property_title", "Property", { required: true }),
          text("unit_no", "Unit / flat number"),
          { name: "booking_amount", label: "Booking amount (₹)", type: "number", required: true },
          { name: "payment_mode", label: "Payment mode", type: "select", options: OPT.payment_mode },
          { name: "remarks", label: "Remarks", type: "textarea", full: true },
        ],
        rowActions: (r) => (IS_MANAGER && r.status === "Pending"
          ? `<button class="btn btn-good btn-small" data-act="approve" data-id="${r.id}">Approve</button><button class="btn btn-danger btn-small" data-act="reject" data-id="${r.id}">Reject</button>` : ""),
      },
    };
  }

  const optionPairs = (list) => list.map((o) => (Array.isArray(o) ? o : [o, o]));

  async function initList(page) {
    const cfg = pageConfigs()[page];
    const state = { rows: [], filters: {}, q: "" };
    const params = new URLSearchParams(location.search);

    // Filters (the dashboard links here with ?status=... or ?when=...)
    const filterBox = $("#filters");
    const filters = cfg.filters.slice();
    if (IS_MANAGER) filters.push(["assigned", "All team", [["unassigned", "Unassigned"], ...AGENTS.map((a) => [String(a.id), a.full_name])]]);
    filters.forEach(([name, allLabel, options]) => {
      const sel = document.createElement("select");
      sel.setAttribute("aria-label", allLabel);
      sel.innerHTML = `<option value="">${esc(allLabel)}</option>` + optionPairs(options).map(([v, l]) => `<option value="${esc(v)}">${esc(l)}</option>`).join("");
      if (params.get(name)) { sel.value = params.get(name); state.filters[name] = sel.value; }
      sel.addEventListener("change", () => { state.filters[name] = sel.value; load(); });
      filterBox.appendChild(sel);
    });
    const search = $("#searchBox");
    search.placeholder = cfg.searchHint;
    search.addEventListener("input", debounce(() => { state.q = search.value.trim(); load(); }));

    // Table header
    const visibleCols = cfg.columns.filter((c) => !c.managerOnly || IS_MANAGER);
    $("#thead").innerHTML = "<tr>" + visibleCols.map((c) => `<th>${esc(c.label)}</th>`).join("") + "<th></th></tr>";

    async function load() {
      const qs = new URLSearchParams({ ...(state.q ? { q: state.q } : {}) });
      Object.entries(state.filters).forEach(([k, v]) => v && qs.set(k, v));
      try {
        state.rows = await api("GET", `/${cfg.endpoint}?${qs}`);
        render();
      } catch (e) { toast(e.message, true); }
    }

    function render() {
      $("#countLabel").textContent = `${state.rows.length} ${state.rows.length === 1 ? "record" : "records"}`;
      $("#tbody").innerHTML = state.rows.map((r) => {
        const extra = cfg.rowActions ? cfg.rowActions(r) : "";
        return `<tr>${visibleCols.map((c) => `<td>${c.render(r)}</td>`).join("")}
          <td><div class="actions">${extra}
            <button class="btn btn-ghost btn-small" data-act="edit" data-id="${r.id}">Edit</button>
            ${IS_MANAGER ? `<button class="btn btn-danger btn-small" data-act="delete" data-id="${r.id}">Delete</button>` : ""}
          </div></td></tr>`;
      }).join("");
      const empty = $("#empty");
      empty.hidden = state.rows.length > 0;
      empty.textContent = state.q || Object.values(state.filters).some(Boolean)
        ? "No records match these filters. Clear a filter or change the search."
        : `No ${cfg.title}s yet. Select "Add new" to create the first one.`;
    }

    // Row buttons
    $("#tbody").addEventListener("click", async (ev) => {
      const btn = ev.target.closest("button[data-act]");
      if (!btn) return;
      const id = Number(btn.dataset.id), act = btn.dataset.act;
      const row = state.rows.find((r) => r.id === id);
      try {
        if (act === "edit") return openForm(row);
        if (act === "delete") {
          if (!confirm(`Delete this ${cfg.title}? This cannot be undone.`)) return;
          await api("DELETE", `/${cfg.endpoint}/${id}`); toast("Deleted.");
        } else if (act === "convert") {
          await api("POST", `/enquiries/${id}/convert`); toast("Converted to a lead.");
        } else if (act === "done") {
          await api("PUT", `/followups/${id}`, { status: "Done" }); toast("Follow-up marked done.");
        } else if (act === "complete") {
          await api("PUT", `/visits/${id}`, { status: "Completed" }); toast("Visit marked completed.");
        } else if (act === "approve" || act === "reject") {
          await api("PUT", `/bookings/${id}`, { status: act === "approve" ? "Approved" : "Rejected" });
          toast(act === "approve" ? "Booking approved." : "Booking rejected.");
        }
        load();
      } catch (e) { toast(e.message, true); }
    });

    // Add / edit form
    const modal = $("#modal"), form = $("#form"), fieldsBox = $("#formFields");
    let editing = null;

    async function leadOptions() {
      if (!LEADS_CACHE) LEADS_CACHE = await api("GET", "/leads?limit=500");
      return LEADS_CACHE;
    }

    async function openForm(row) {
      editing = row || null;
      $("#modalTitle").textContent = (row ? "Edit " : "Add ") + cfg.title;
      $("#formError").textContent = "";
      const leads = cfg.fields.some((f) => f.type === "lead") ? await leadOptions().catch(() => []) : [];
      fieldsBox.innerHTML = cfg.fields.filter((f) => !f.managerOnly || IS_MANAGER).map((f) => {
        let value = row ? row[f.name] : (f.default ?? "");
        if (f.name === "phone" && value) value = String(value).replace(/^\+91/, "");
        if (f.type === "datetime-local" && value) value = String(value).slice(0, 16);
        const id = "f_" + f.name, req = f.required ? '<span class="req"> *</span>' : "";
        let control;
        if (f.type === "select") {
          control = `<select id="${id}" name="${f.name}">${f.options.map((o) => `<option ${o === (value || f.default || f.options[0]) ? "selected" : ""}>${esc(o)}</option>`).join("")}</select>`;
        } else if (f.type === "lead") {
          control = `<select id="${id}" name="${f.name}" ${row ? "disabled" : ""}><option value="">Choose a lead</option>${leads.map((l) => `<option value="${l.id}" ${String(l.id) === String(value) ? "selected" : ""}>${esc(l.full_name)} (${esc(l.phone)})</option>`).join("")}</select>`;
        } else if (f.type === "agent") {
          control = `<select id="${id}" name="${f.name}"><option value="">Unassigned</option>${AGENTS.map((a) => `<option value="${a.id}" ${String(a.id) === String(value) ? "selected" : ""}>${esc(a.full_name)}</option>`).join("")}</select>`;
        } else if (f.type === "textarea") {
          control = `<textarea id="${id}" name="${f.name}">${esc(value)}</textarea>`;
        } else {
          control = `<input id="${id}" name="${f.name}" type="${f.type}" value="${esc(value)}" ${f.placeholder ? `placeholder="${esc(f.placeholder)}"` : ""} ${f.type === "number" ? 'min="0" step="any"' : ""}>`;
        }
        return `<div class="field ${f.full ? "full" : ""}"><label for="${id}">${esc(f.label)}${req}</label>${control}</div>`;
      }).join("");
      if (cfg.liveTotal) { fieldsBox.oninput = updateTotal; updateTotal(); } else $("#formNote").textContent = "";
      modal.hidden = false;
      const first = fieldsBox.querySelector("input,select,textarea"); if (first) first.focus();
    }

    function updateTotal() {
      const n = (name) => parseFloat(form.elements[name]?.value) || 0;
      const base = n("base_price"), disc = n("discount"), gst = form.elements.gst_percent?.value === "" ? 5 : n("gst_percent");
      $("#formNote").textContent = `Total with GST: ${money(Math.max(base - disc, 0) * (1 + gst / 100))}`;
    }

    const closeForm = () => { modal.hidden = true; };
    $("#modalClose").addEventListener("click", closeForm);
    $("#cancelBtn").addEventListener("click", closeForm);
    modal.addEventListener("click", (e) => { if (e.target === modal) closeForm(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !modal.hidden) closeForm(); });
    $("#addBtn").addEventListener("click", () => openForm(null));

    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const body = {};
      new FormData(form).forEach((v, k) => { body[k] = v; });
      const save = $("#saveBtn");
      save.disabled = true; $("#formError").textContent = "";
      try {
        if (editing) await api("PUT", `/${cfg.endpoint}/${editing.id}`, body);
        else await api("POST", `/${cfg.endpoint}`, body);
        if (cfg.endpoint === "leads") LEADS_CACHE = null;
        closeForm(); toast("Saved."); load();
      } catch (e) { $("#formError").textContent = e.message; }
      finally { save.disabled = false; }
    });

    load();
  }

  /* ---------------------------------------------------------- dashboard */
  const charts = {};
  function drawChart(id, config) {
    if (!window.Chart) return;
    if (charts[id]) charts[id].destroy();
    charts[id] = new Chart($("#" + id), config);
  }
  const NAVY = "#18364f", GOLD = "#bd9867", SOFT = "#d9bd96";

  async function initDashboard() {
    const d = await api("GET", "/dashboard");
    const s = d.stats;
    const set = (k, v) => { const el = $(`[data-kpi="${k}"]`); if (el) el.textContent = v; };
    ["total_leads", "hot_leads", "followups_today", "followups_overdue", "visits_upcoming", "open_quotes", "pending_bookings"].forEach((k) => set(k, s[k]));
    set("conversion", s.conversion + "%");
    $('[data-kpi-note="new_this_week"]').textContent = `${s.new_this_week} added this week`;
    $('[data-kpi-note="booking_value"]').textContent = `${moneyShort(s.booking_value)} approved so far`;
    $('[data-kpi-note="won"]').textContent = `${s.won} leads won`;
    const notice = $("#unassignedNotice");
    if (notice && s.unassigned > 0) { notice.hidden = false; notice.textContent = `${s.unassigned} open leads have no owner yet. Assign them from the Manager workspace.`; }

    drawChart("funnelChart", {
      type: "bar",
      data: { labels: d.funnel.map((f) => f.status), datasets: [{ data: d.funnel.map((f) => f.count), backgroundColor: d.funnel.map((f) => (f.status === "Won" ? GOLD : NAVY)), borderRadius: 6 }] },
      options: { indexAxis: "y", maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { x: { beginAtZero: true, ticks: { precision: 0 } }, y: { grid: { display: false } } } },
    });
    fillList("#followupList", d.followups, (f) => `<div><strong>${esc(f.lead_name)}</strong><span class="meta">${esc(f.type)}</span></div><span class="${toDate(f.due_at) < new Date() ? "overdue" : "meta"}">${fmtDateTime(f.due_at)}</span>`, "No follow-ups are due. Add one from a lead.");
    fillList("#visitList", d.visits, (v) => `<div><strong>${esc(v.lead_name)}</strong><span class="meta">${esc(v.property_title)}</span></div><span class="meta">${fmtDateTime(v.visit_at)}</span>`, "No site visits scheduled.");
    fillList("#recentList", d.recent_leads, (l) => `<div><strong>${esc(l.full_name)}</strong><span class="meta">${esc(l.property_interest || "No property noted")}</span></div>${badge(l.status)}`, "No leads yet.");
  }

  function fillList(sel, rows, tpl, emptyText) {
    $(sel).innerHTML = rows.length ? rows.map((r) => `<li>${tpl(r)}</li>`).join("") : `<li class="mini-empty">${esc(emptyText)}</li>`;
  }

  /* ---------------------------------------------------------- reports */
  const agentRow = (a) => `<tr><td><strong>${esc(a.full_name)}</strong></td><td class="num">${a.leads}</td><td class="num">${a.won}</td><td class="num">${a.conversion}%</td><td class="num">${a.visits_done}</td><td class="num">${a.pending_followups}</td><td class="num">${money(a.booking_value)}</td></tr>`;

  async function initReports() {
    const select = $("#rangeSelect");
    async function load() {
      const d = await api("GET", `/reports?days=${select.value}`);
      $('[data-sum="leads"]').textContent = d.summary.leads;
      $('[data-sum="won"]').textContent = d.summary.won;
      $('[data-sum="conversion"]').textContent = d.summary.conversion + "%";
      $('[data-sum="booking_value"]').textContent = moneyShort(d.summary.booking_value);
      $("#agentTitle").textContent = IS_MANAGER ? "Team performance" : "My performance";
      $("#agentRows").innerHTML = d.agents.length ? d.agents.map(agentRow).join("") : `<tr><td colspan="7" class="empty">No sales executives found.</td></tr>`;
      drawChart("sourceChart", {
        type: "bar",
        data: { labels: d.by_source.map((s) => s.source), datasets: [
          { label: "Leads", data: d.by_source.map((s) => s.leads), backgroundColor: NAVY, borderRadius: 6 },
          { label: "Won", data: d.by_source.map((s) => s.won), backgroundColor: GOLD, borderRadius: 6 }] },
        options: { maintainAspectRatio: false, scales: { y: { beginAtZero: true, ticks: { precision: 0 } }, x: { grid: { display: false } } } },
      });
      drawChart("stageChart", {
        type: "doughnut",
        data: { labels: d.funnel.map((f) => f.status), datasets: [{ data: d.funnel.map((f) => f.count), backgroundColor: ["#8fa6ba", "#5f8aa6", "#3f6c8c", SOFT, GOLD, "#2f8a58", "#c06a6a"] }] },
        options: { maintainAspectRatio: false, plugins: { legend: { position: "right" } } },
      });
      drawChart("monthChart", {
        data: { labels: d.monthly.map((m) => m.month), datasets: [
          { type: "bar", label: "Leads", data: d.monthly.map((m) => m.leads), backgroundColor: NAVY, borderRadius: 6, yAxisID: "y" },
          { type: "line", label: "Approved booking value (₹)", data: d.monthly.map((m) => m.booking_value), borderColor: GOLD, backgroundColor: GOLD, tension: 0.3, yAxisID: "y1" }] },
        options: { maintainAspectRatio: false, scales: {
          y: { beginAtZero: true, ticks: { precision: 0 }, title: { display: true, text: "Leads" } },
          y1: { beginAtZero: true, position: "right", grid: { drawOnChartArea: false }, ticks: { callback: (v) => moneyShort(v) } } } },
      });
    }
    select.addEventListener("change", () => load().catch((e) => toast(e.message, true)));
    load().catch((e) => toast(e.message, true));
  }

  /* ---------------------------------------------------------- manager workspace */
  async function initManager() {
    const [team, pending] = await Promise.all([api("GET", "/team"), api("GET", "/bookings?status=Pending&limit=8")]);
    $("#teamRows").innerHTML = team.agents.length ? team.agents.map(agentRow).join("") : `<tr><td colspan="7" class="empty">No sales executives found. Create users with the role Sales Agent.</td></tr>`;
    $("#unassignedCount").textContent = `${team.unassigned.length} open`;
    $("#unassignedEmpty").hidden = team.unassigned.length > 0;
    const opts = AGENTS.map((a) => `<option value="${a.id}">${esc(a.full_name)}</option>`).join("");
    $("#unassignedRows").innerHTML = team.unassigned.map((l) => `<tr>
      <td><div class="cell-main"><strong>${esc(l.full_name)}</strong><span>${esc(l.phone)}</span></div></td>
      <td>${esc(l.property_interest || "–")}</td><td>${esc(l.source)}</td><td>${badge(l.priority)}</td><td>${fmtDate(l.created_at)}</td>
      <td><div class="actions"><select data-lead="${l.id}" aria-label="Assign ${esc(l.full_name)}"><option value="">Choose</option>${opts}</select>
      <button class="btn btn-primary btn-small" data-assign="${l.id}">Assign</button></div></td></tr>`).join("");
    $("#unassignedRows").addEventListener("click", async (ev) => {
      const btn = ev.target.closest("[data-assign]"); if (!btn) return;
      const sel = $(`select[data-lead="${btn.dataset.assign}"]`);
      if (!sel.value) return toast("Choose a sales executive first.", true);
      try { await api("PUT", `/leads/${btn.dataset.assign}`, { assigned_to: sel.value }); toast("Lead assigned."); initManager(); }
      catch (e) { toast(e.message, true); }
    });
    fillList("#pendingBookings", pending, (b) => `<div><strong>${esc(b.booking_no)} · ${esc(b.lead_name)}</strong><span class="meta">${esc(b.property_title)} · ${money(b.booking_amount)} · ${esc(b.assigned_name || "")}</span></div>
      <div class="actions"><button class="btn btn-good btn-small" data-bk="approve" data-id="${b.id}">Approve</button><button class="btn btn-danger btn-small" data-bk="reject" data-id="${b.id}">Reject</button></div>`, "No bookings are waiting.");
    $("#pendingBookings").onclick = async (ev) => {
      const btn = ev.target.closest("[data-bk]"); if (!btn) return;
      try { await api("PUT", `/bookings/${btn.dataset.id}`, { status: btn.dataset.bk === "approve" ? "Approved" : "Rejected" }); toast("Booking updated."); initManager(); }
      catch (e) { toast(e.message, true); }
    };
  }

  /* ---------------------------------------------------------- executive workspace */
  async function initWorkspace() {
    const [dash, leads] = await Promise.all([api("GET", "/dashboard"), api("GET", "/leads?limit=500")]);
    const renderSide = () => {
      fillList("#followupList", dash.followups, (f) => `<div><strong>${esc(f.lead_name)}</strong><span class="meta">${esc(f.type)} · <span class="${toDate(f.due_at) < new Date() ? "overdue" : ""}">${fmtDateTime(f.due_at)}</span></span></div><button class="btn btn-good btn-small" data-done="${f.id}">Done</button>`, "Nothing due. Nice work.");
      fillList("#visitList", dash.visits, (v) => `<div><strong>${esc(v.lead_name)}</strong><span class="meta">${esc(v.property_title)}</span></div><span class="meta">${fmtDateTime(v.visit_at)}</span>`, "No site visits scheduled.");
    };
    renderSide();
    $("#followupList").addEventListener("click", async (ev) => {
      const btn = ev.target.closest("[data-done]"); if (!btn) return;
      try { await api("PUT", `/followups/${btn.dataset.done}`, { status: "Done" }); dash.followups = dash.followups.filter((f) => String(f.id) !== btn.dataset.done); renderSide(); toast("Follow-up marked done."); }
      catch (e) { toast(e.message, true); }
    });
    const stages = OPT.lead_status.filter((s) => s !== "Lost");
    function renderBoard() {
      $("#board").innerHTML = stages.map((stage) => {
        const items = leads.filter((l) => l.status === stage);
        return `<div class="column"><h3>${esc(stage)} <span>${items.length}</span></h3>${items.map((l) => `
          <div class="lead-card"><div class="lead-card-top"><strong>${esc(l.full_name)}</strong>${badge(l.priority)}</div>
          <span class="meta">${esc(l.property_interest || "No property noted")}</span><span class="meta">${esc(l.phone)}${l.budget ? " · " + moneyShort(l.budget) : ""}</span>
          <select data-lead="${l.id}" aria-label="Move ${esc(l.full_name)} to another stage">${OPT.lead_status.map((s) => `<option ${s === l.status ? "selected" : ""}>${esc(s)}</option>`).join("")}</select></div>`).join("")}</div>`;
      }).join("");
    }
    renderBoard();
    $("#board").addEventListener("change", async (ev) => {
      const sel = ev.target.closest("select[data-lead]"); if (!sel) return;
      const lead = leads.find((l) => String(l.id) === sel.dataset.lead), old = lead.status;
      try { await api("PUT", `/leads/${lead.id}`, { status: sel.value }); lead.status = sel.value; toast("Moved to " + sel.value + "."); }
      catch (e) { toast(e.message, true); lead.status = old; }
      renderBoard();
    });
  }

  /* ---------------------------------------------------------- start */
  document.addEventListener("DOMContentLoaded", async () => {
    initShell();
    const page = document.body.dataset.page;
    try {
      OPT = await api("GET", "/options");
      if (IS_MANAGER) AGENTS = await api("GET", "/agents");
      if (["leads", "enquiries", "followups", "visits", "quotations", "bookings"].includes(page)) await initList(page);
      else if (page === "dashboard") await initDashboard();
      else if (page === "reports") await initReports();
      else if (page === "manager") await initManager();
      else if (page === "workspace") await initWorkspace();
    } catch (e) { toast(e.message, true); }
  });
})();
