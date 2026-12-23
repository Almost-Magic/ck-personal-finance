(function () {
  const money = (v) => new Intl.NumberFormat("en-AU", { style: "currency", currency: "AUD" }).format(Number(v || 0));
  const auDate = (iso) => {
    if (!iso) return "";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return new Intl.DateTimeFormat("en-AU").format(d);
  };

  async function getJson(path, options) {
    const res = await fetch(path, options);
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || data.error || "Request failed");
    return data;
  }

  function panel() {
    let el = document.getElementById("ck-round1-panel");
    if (!el) {
      el = document.createElement("div");
      el.id = "ck-round1-panel";
      el.style.cssText = "margin-top:12px;padding:12px;border:1px solid #3a3429;border-radius:8px;background:#171a15;max-width:100%;overflow:auto";
      if (!document.getElementById("ck-round1-style")) {
        const style = document.createElement("style");
        style.id = "ck-round1-style";
        style.textContent = "#ck-round1-panel form{display:flex;flex-wrap:wrap;gap:8px;align-items:center}#ck-round1-panel input,#ck-round1-panel select,#ck-round1-panel button{max-width:100%}#ck-round1-panel dl{display:grid;grid-template-columns:minmax(140px,220px) 1fr;gap:4px 12px}#ck-round1-panel dt{color:#b9b1a0}#ck-round1-panel dd{margin:0}";
        document.head.appendChild(style);
      }
      const host = document.getElementById("workList") || document.body;
      host.parentNode.insertBefore(el, host.nextSibling);
    }
    return el;
  }

  function show(html) {
    panel().innerHTML = html;
  }

  const plainLabels = {
    ready: "Ready",
    transaction_count: "Imported rows",
    uncategorised: "Rows still without a category",
    duplicates: "Possible duplicates",
    cash_now: "Cash now",
    buffer_target: "Buffer",
    safe_to_spend: "Safe to spend",
    safe_total: "Safe to spend",
    today: "Date",
    honesty: "How this figure is made",
    status: "Status",
    month: "Month",
    rows: "Rows",
    total: "Total",
    note: "Note",
    summary: "Summary"
  };

  function pretty(value) {
    if (value == null) return "";
    if (typeof value === "boolean") return value ? "Yes" : "No";
    if (typeof value !== "object") return String(value);
    if (Array.isArray(value)) {
      if (!value.length) return "<p>Nothing to show yet. Import a bank file if you have not already.</p>";
      return "<ul>" + value.map((item) => "<li>" + pretty(item) + "</li>").join("") + "</ul>";
    }
    const entries = Object.entries(value).filter(([k]) => !/^(id|ok|raw|debug|trace)$/i.test(k));
    if (!entries.length) return "<p>Nothing to show yet. Import a bank file if you have not already.</p>";
    return "<dl>" + entries.map(([k, v]) => {
      const shown = (typeof v === "number" && /amount|repayment|interest|paid|duty|balance|budget|actual|variance|worth|premium|gain|income|tax|fee|cost|price|saved|cash|total/i.test(k))
        ? money(v) : pretty(v);
      const label = plainLabels[k] || k.replaceAll("_", " ");
      return "<dt>" + label + "</dt><dd>" + shown + "</dd>";
    }).join("") + "</dl>";
  }

  async function renderTab(tab) {
    window.__ckTab = tab;
    const work = document.getElementById("workList");
    if (work) work.innerHTML = "";
    try {
      if (tab === "budget") return renderBudget();
      if (tab === "goals") return renderGoals();
      if (tab === "net-worth") return renderNetWorth();
      if (tab === "investments") return renderPortfolio();
      if (tab === "cgt") return renderCgt();
      if (tab === "super") return renderSuper();
      if (tab === "tax-estimate") return renderTax();
      if (tab === "insurance") return renderInsurance();
      if (tab === "calculators" || tab === "money-tools") return renderCalculators();
      if (tab === "vault") return renderVault();
      if (tab === "debt") return renderDebt();
      if (tab === "safe-to-spend") return renderSafe();
      if (tab === "today" || tab === "focus") return renderToday();
      if (tab === "nas-sources") return renderNas();
      if (tab === "sms-drafts") return renderSms();
      const reportMap = {
        "forecast-report": "forecast-report",
        "subscription-report": "subscription-report",
        "renewals-report": "renewals-report",
        "evidence-report": "evidence-report",
        "refunds-report": "refunds-report",
        "spending-change-report": "spending-change-report",
        "data-quality-report": "data-quality-report",
        "monthly-story": "monthly-story"
      };
      if (tab === "custom-report") {
        const fields = await getJson("/api/personal-finance/reports/custom/fields");
        show(`<h3>Custom report</h3><p>${fields.honesty || "Pick a grouping, measures and filters."}</p>
          <p>Open the Reports button at the bottom right to run the picker. Every total opens to its exact transactions. Nothing is sent.</p>
          <p>Imported categories: ${(fields.filters && fields.filters.categories || []).join(", ") || "none yet"}.</p>`);
        return;
      }
      if (tab === "privacy") return renderPrivacy();
      if (tab === "monthly-story") {
        const data = await getJson("/api/personal-finance/reports/named/monthly-story");
        const story = data.data || {};
        const ready = story.ready ? "A monthly story can be made from the rows on this computer." : "Import a bank file first. Then this page can tell the month as a short story.";
        show(`<h3>Monthly money story</h3><p>${ready}</p><p>${data.honesty || story.honesty || "This uses imported rows only. Nothing is sent."}</p>`);
        return;
      }
      if (reportMap[tab]) return renderReport(reportMap[tab]);
      const moduleMap = {
        "run-rate": "run-rate",
        changed: "changed",
        "review-later": "review-later",
        "sinking-funds": "sinking-funds",
        cancellation: "cancellation",
        renewals: "renewals",
        disputes: "disputes",
        "money-memory": "money-memory",
        rules: "rules",
        "receipt-matcher": "receipt-matcher",
        "evidence-gaps": "evidence-gaps",
        "tax-pack": "tax-pack",
        "explain-this": "today",
        "build-scenario": "changed",
        "find-evidence": "evidence-gaps",
        readiness: "data-quality",
        privacy: "today",
        "data-sources": "data-quality",
        "delivery-matrix": "data-quality"
      };
      if (moduleMap[tab]) return renderModule(moduleMap[tab], tab);
      panel().innerHTML = "";
    } catch (err) {
      show("<p>" + err.message + "</p>");
    }
  }

  async function renderBudget() {
    const data = await getJson("/api/personal-finance/budget");
    const rows = (data.rows || []).map((r) => `<tr><td>${r.category}</td><td>${money(r.budget)}</td><td>${money(r.actual)}</td><td>${money(r.variance)}</td><td>${money(r.forecast_month_end)}</td></tr>`).join("");
    show(`<h3>Budget vs actual</h3><p>${data.honesty}</p>
      <form id="bud-form"><input name="category" placeholder="Category" required> <input name="monthly_amount" type="number" step="0.01" placeholder="Monthly budget" required> <button>Save budget line</button></form>
      <p><button id="bud-suggest" type="button">Suggest from history</button></p>
      <table><thead><tr><th>Category</th><th>Budget</th><th>Actual</th><th>Variance</th><th>Forecast</th></tr></thead><tbody>${rows}</tbody></table>`);
    document.getElementById("bud-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      await getJson("/api/personal-finance/budget", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ category: fd.get("category"), monthly_amount: Number(fd.get("monthly_amount")) }) });
      renderBudget();
    };
    document.getElementById("bud-suggest").onclick = async () => {
      const s = await getJson("/api/personal-finance/budget/suggest");
      for (const [category, monthly_amount] of Object.entries(s.suggested || {})) {
        await getJson("/api/personal-finance/budget", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ category, monthly_amount }) });
      }
      renderBudget();
    };
  }

  async function renderGoals() {
    const data = await getJson("/api/personal-finance/goals/progress");
    const rows = (data.goals || []).map((g) => `<p><strong>${g.name}</strong> — ${g.progress_wording} ${g.back_on_track ? g.back_on_track.wording : ""}</p>`).join("") || `<p>${data.honesty}</p>`;
    show(`<h3>Goals</h3>${rows}
      <form id="goal-form"><input name="name" placeholder="Goal name" required> <input name="target_amount" type="number" step="0.01" placeholder="Target" required> <input name="saved_amount" type="number" step="0.01" placeholder="Saved"> <input name="target_date" type="date"> <button>Add goal</button></form>`);
    document.getElementById("goal-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      await getJson("/api/personal-finance/goals", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: fd.get("name"), target_amount: Number(fd.get("target_amount")), saved_amount: Number(fd.get("saved_amount") || 0), target_date: fd.get("target_date") || null }) });
      renderGoals();
    };
  }

  async function renderNetWorth() {
    const data = await getJson("/api/personal-finance/net-worth");
    show(`<h3>Net worth</h3><p>${data.wording}</p><p>Assets ${money(data.assets)} · Liabilities ${money(data.liabilities)}</p>
      <button id="nw-snap" type="button">Save snapshot</button>
      <ul>${(data.snapshots || []).map((s) => `<li>${auDate(s.taken_on)}: ${money(s.net_worth)}</li>`).join("")}</ul>`);
    document.getElementById("nw-snap").onclick = async () => { await getJson("/api/personal-finance/net-worth/snapshot", { method: "POST" }); renderNetWorth(); };
  }

  async function renderPortfolio() {
    const data = await getJson("/api/personal-finance/portfolio");
    show(`<h3>Investments</h3><p>${data.disclaimer}</p><p>${data.price_note}</p>
      <p>Value ${money(data.total_value)} · Unrealised ${money(data.unrealised)}</p>
      <form id="lot-form">
        <input name="asset_name" placeholder="Asset" required>
        <input name="acquired_on" type="date" required>
        <input name="quantity" type="number" step="0.0001" placeholder="Quantity" required>
        <input name="cost_base" type="number" step="0.01" placeholder="Cost base" required>
        <input name="current_price" type="number" step="0.01" placeholder="Current price">
        <button>Add lot</button>
      </form>
      <ul>${(data.holdings || []).map((h) => `<li>${h.asset_name}: ${h.quantity} units, value ${money(h.market_value)}</li>`).join("")}</ul>`);
    document.getElementById("lot-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      await getJson("/api/personal-finance/portfolio/lots", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(Object.fromEntries(fd.entries())) });
      renderPortfolio();
    };
  }

  async function renderCgt() {
    show(`<h3>CGT disposal wizard</h3>
      <p>CGT calculations are estimates based on the information you have entered. The ATO's rules are complex and individual circumstances vary. Confirm your CGT position with your accountant before lodging.</p>
      <form id="cgt-form">
        <input name="asset_name" placeholder="Asset" required>
        <input name="quantity" type="number" step="0.0001" placeholder="Quantity" required>
        <input name="proceeds" type="number" step="0.01" placeholder="Proceeds" required>
        <input name="disposed_on" type="date" required>
        <select name="method"><option>FIFO</option><option>LIFO</option><option>SPECIFIC</option></select>
        <button>Calculate</button>
      </form>
      <form id="loss-form"><input name="tax_year" placeholder="Tax year e.g. 2025-26" required> <input name="amount" type="number" step="0.01" placeholder="Carried-forward loss" required> <button>Record capital loss</button></form>
      <pre id="cgt-out"></pre>`);
    document.getElementById("loss-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      await getJson("/api/personal-finance/cgt/losses", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ tax_year: fd.get("tax_year"), amount: Number(fd.get("amount")) }) });
      document.getElementById("cgt-out").textContent = "Capital loss recorded. Calculate a disposal to apply it.";
    };
    document.getElementById("cgt-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const body = Object.fromEntries(fd.entries());
      body.quantity = Number(body.quantity); body.proceeds = Number(body.proceeds);
      const data = await getJson("/api/personal-finance/cgt/wizard", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      document.getElementById("cgt-out").innerHTML = pretty(data) + "<p>" + (data.loss_note || "") + "</p><p>" + (data.disclaimer || "") + "</p>";
    };
  }

  async function renderSuper() {
    const data = await getJson("/api/personal-finance/super");
    show(`<h3>Super and HECS</h3><p>${data.disclaimer}</p>
      <p>Total super ${money(data.total_balance)}. 20-year projection ${money(data.projection_20_years)}.</p>
      <p>HECS balance ${money(data.hecs.balance)}. Estimated repayment ${money(data.hecs.estimated_annual_repayment)}.</p>
      <form id="super-form"><input name="fund_name" placeholder="Fund" required> <input name="balance" type="number" step="0.01" placeholder="Balance"> <input name="fee_percent" type="number" step="0.01" placeholder="Fee %"> <button>Add fund</button></form>
      <form id="hecs-form"><input name="balance" type="number" step="0.01" placeholder="HECS balance"> <input name="income" type="number" step="0.01" placeholder="Income"> <button>Save HECS</button></form>`);
    document.getElementById("super-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      await getJson("/api/personal-finance/super", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ fund_name: fd.get("fund_name"), balance: Number(fd.get("balance") || 0), fee_percent: Number(fd.get("fee_percent") || 0) }) });
      renderSuper();
    };
    document.getElementById("hecs-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      await getJson("/api/personal-finance/hecs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ balance: Number(fd.get("balance") || 0), income: Number(fd.get("income") || 0) }) });
      renderSuper();
    };
  }

  async function renderTax() {
    show(`<h3>Tax estimate</h3>
      <p>This is an estimate only, not tax advice. Your actual tax position depends on factors not captured here. Always confirm with a registered tax agent before lodging your return.</p>
      <form id="tax-form">
        <input name="salary" type="number" step="0.01" placeholder="Salary">
        <input name="dividends" type="number" step="0.01" placeholder="Dividends">
        <input name="franking_credits" type="number" step="0.01" placeholder="Franking credits">
        <input name="deductions" type="number" step="0.01" placeholder="Deductions">
        <input name="payg_withheld" type="number" step="0.01" placeholder="PAYG withheld">
        <label><input name="private_health" type="checkbox"> Private health cover</label>
        <button>Estimate</button>
      </form><pre id="tax-out"></pre>`);
    document.getElementById("tax-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const body = { salary: Number(fd.get("salary") || 0), dividends: Number(fd.get("dividends") || 0), franking_credits: Number(fd.get("franking_credits") || 0), deductions: Number(fd.get("deductions") || 0), payg_withheld: Number(fd.get("payg_withheld") || 0), private_health: !!fd.get("private_health") };
      const data = await getJson("/api/personal-finance/tax/estimate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      document.getElementById("tax-out").innerHTML = pretty(data);
    };
  }

  async function renderInsurance() {
    const data = await getJson("/api/personal-finance/insurance");
    show(`<h3>Insurance</h3><p>${data.summary}</p>
      <ul>${(data.alerts || []).map((a) => `<li>${a.wording}</li>`).join("")}</ul>
      <ul>${(data.gaps || []).map((g) => `<li>${g}</li>`).join("")}</ul>
      <form id="ins-form"><input name="kind" placeholder="Kind" required> <input name="provider" placeholder="Provider" required> <input name="renewal_date" type="date" required> <input name="annual_premium" type="number" step="0.01" placeholder="Premium"> <button>Add policy</button></form>`);
    document.getElementById("ins-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      await getJson("/api/personal-finance/insurance", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ kind: fd.get("kind"), provider: fd.get("provider"), renewal_date: fd.get("renewal_date"), annual_premium: Number(fd.get("annual_premium") || 0) }) });
      renderInsurance();
    };
  }

  async function renderCalculators() {
    const list = await getJson("/api/personal-finance/calculators");
    show(`<h3>Calculators</h3><p>Session only. Nothing is stored.</p>
      <form id="calc-form">
        <select name="name">${(list.calculators || []).map((c) => `<option value="${c.id}">${c.label}</option>`).join("")}</select>
        <input name="principal" type="number" step="0.01" placeholder="Principal / amount / income">
        <input name="annual_rate" type="number" step="0.01" placeholder="Rate %">
        <input name="years" type="number" step="0.1" placeholder="Years">
        <input name="property_value" type="number" step="0.01" placeholder="Property value">
        <input name="state" placeholder="State e.g. NSW">
        <button>Calculate</button>
      </form><pre id="calc-out"></pre>`);
    document.getElementById("calc-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const name = fd.get("name");
      const payload = {
        principal: Number(fd.get("principal") || 0),
        annual_rate: Number(fd.get("annual_rate") || 0),
        years: Number(fd.get("years") || 0),
        property_value: Number(fd.get("property_value") || fd.get("principal") || 0),
        state: fd.get("state") || "NSW",
        taxable_income: Number(fd.get("principal") || 0),
        income: Number(fd.get("principal") || 0),
        hecs_balance: Number(fd.get("property_value") || 0),
        balance: Number(fd.get("principal") || 0),
        annual_contribution: Number(fd.get("property_value") || 0),
        growth_rate: Number(fd.get("annual_rate") || 7),
        amount: Number(fd.get("principal") || 0),
        aud_per_unit: Number(fd.get("annual_rate") || 0),
        monthly_income: Number(fd.get("principal") || 0),
        target: Number(fd.get("principal") || 0),
        saved: 0,
        monthly: Number(fd.get("property_value") || 0),
        monthly_payment: Number(fd.get("property_value") || 0),
        cost_base: Number(fd.get("principal") || 0),
        proceeds: Number(fd.get("property_value") || 0),
        held_days: Number(fd.get("years") || 0) * 365,
        share_price: Number(fd.get("principal") || 0),
        annual_dividend: Number(fd.get("property_value") || 0),
        offset_balance: Number(fd.get("property_value") || 0),
        extra_monthly: 0,
        weekly_rent: Number(fd.get("annual_rate") || 0),
        deposit: Number(fd.get("years") || 0)
      };
      const data = await getJson("/api/personal-finance/calculators/" + name, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ payload }) });
      document.getElementById("calc-out").innerHTML = pretty(data.result) + "<p>" + (data.disclaimer || "") + "</p><p>Session only. Nothing is stored.</p>";
    };
  }

  async function renderVault() {
    const data = await getJson("/api/personal-finance/vault");
    show(`<h3>Vault</h3><p>In plain words: this optional lock keeps extra-private notes on this computer. The password is never stored. If it is forgotten, the vault cannot be recovered.</p>
      <p>Vault present: ${data.vault_present}. Unlocked: ${data.unlocked}. Session-only: ${data.session_only}.</p>
      <form id="vault-form"><input name="password" type="password" placeholder="Vault password" required> <button name="act" value="setup">Set up</button> <button name="act" value="unlock">Unlock</button></form>
      <p><button id="vault-lock" type="button">Lock</button> <button id="session-on" type="button">${data.session_only ? "Turn off session-only mode" : "Use session-only mode"}</button></p>
      <h4>Encrypt your saved records</h4>
      <p>Encryption of saved records: <strong>${data.records_encryption || "off"}</strong>. When it is on, your records file is encrypted with AES-256-GCM and Argon2id when you lock it or stop the app, and the app asks for your vault password the next time it starts. While the app is open, it works as usual.</p>
      <p>${(data.records_encryption === "on")
        ? `<button id="rec-lock" type="button">Lock records now</button> <button id="rec-off" type="button">Turn off records encryption</button>`
        : `<button id="rec-on" type="button">Turn on records encryption with this password</button>`}</p>
      <p id="rec-out" class="muted"></p>`);
    document.getElementById("vault-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const act = e.submitter && e.submitter.value === "unlock" ? "unlock" : "setup";
      await getJson("/api/personal-finance/vault/" + act, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ password: fd.get("password") }) });
      renderVault();
    };
    document.getElementById("vault-lock").onclick = async () => { await getJson("/api/personal-finance/vault/lock", { method: "POST" }); renderVault(); };
    document.getElementById("session-on").onclick = async () => { const r = await getJson("/api/personal-finance/session-only?enabled=" + (data.session_only ? "false" : "true"), { method: "POST" }); await renderVault(); const o = document.getElementById("rec-out"); if (o && r.note) o.textContent = r.note; };
    const pw = () => (document.querySelector("#vault-form input[name=password]") || {}).value || "";
    const call = async (path, withPw) => {
      try {
        await getJson(path, withPw ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ password: pw() }) } : { method: "POST" });
        await renderVault();
      } catch (err) { const o = document.getElementById("rec-out"); if (o) o.textContent = err.message; }
    };
    const on = document.getElementById("rec-on"); if (on) on.onclick = () => call("/api/personal-finance/vault/records/enable", true);
    const off = document.getElementById("rec-off"); if (off) off.onclick = () => call("/api/personal-finance/vault/records/disable", true);
    const lk = document.getElementById("rec-lock"); if (lk) lk.onclick = async () => { try { await getJson("/api/personal-finance/vault/records/lock", { method: "POST" }); location.reload(); } catch (err) { const o = document.getElementById("rec-out"); if (o) o.textContent = err.message; } };
  }

  async function renderDebt() {
    const data = await getJson("/api/personal-finance/debt/strategies");
    show(`<h3>Debt payoff strategies</h3><p>${data.note}</p>
      <p>Total debt ${money(data.total_debt)}. Recorded repayments ${money(data.total_repayments)}.</p>
      <p>Avalanche: ${(data.avalanche || []).map((d) => d.name).join(", ") || "none"}</p>
      <p>Snowball: ${(data.snowball || []).map((d) => d.name).join(", ") || "none"}</p>`);
  }

  async function renderSafe() {
    const data = await getJson("/api/personal-finance/drilldown/safe-to-spend");
    const sts = (data.named_rows || {}).safe_to_spend || {};
    if (!sts.transactions_seen) show("<h3>Safe-to-spend</h3><p>Import a statement to see this.</p>");
    else show(`<h3>Safe-to-spend</h3><p>${money(sts.safe_total)}</p><p>${sts.honesty}</p>`);
  }

  async function renderToday() {
    const data = await getJson("/api/personal-finance/modules/today");
    const focusOnly = window.__ckTab === "focus";
    const safe = data.safe_to_spend_empty || ("Safe to spend: " + money(data.safe_to_spend.safe_total));
    const insight = `<p class="ck-one-insight" style="font-size:1.25rem;line-height:1.5">${data.focus.prompt}</p>`;
    const next = `<p>${data.focus.next_action || ""}</p>`;
    if (focusOnly) {
      show(`<h3>Focus mode</h3><p class="muted">One thing at a time.</p>${insight}${next}`);
      return;
    }
    show(`${insight}${next}<p class="muted">${safe}</p>
      <details><summary>See the detail</summary>
        <h4>Budget vs actual</h4>${pretty(data.budget)}
        <h4>Goals</h4>${pretty(data.goals)}
      </details>`);
  }

  async function renderReport(id) {
    const data = await getJson("/api/personal-finance/reports/named/" + id);
    const title = id.replaceAll("-", " ");
    const body = data.honesty || data.note || data.summary;
    show(`<h3>${title}</h3>${body ? "<p>" + body + "</p>" : ""}${pretty(data.data)}`);
  }

  async function renderModule(name, tab) {
    const data = await getJson("/api/personal-finance/modules/" + name);
    if (tab === "explain-this") {
      const safe = data.safe_to_spend_empty || (data.safe_to_spend ? ("Safe to spend is about " + money(data.safe_to_spend.safe_total) + ".") : "");
      const prompt = (data.focus && data.focus.prompt) || data.honesty || "Import a bank file to see this page.";
      show(`<h3>Explain this</h3>
        <p>In plain words: this page tells you what the app can see from the bank files you imported.</p>
        <p>${prompt}</p>
        <p>${safe}</p>
        <p>If a number looks odd, open Transactions and check the matching row. The app does not move money.</p>`);
      return;
    }
    if (tab === "privacy") {
      show(`<h3>Privacy</h3>
        <p>In plain words: your records stay on this computer.</p>
        <p>Use Export everything if you want a backup zip. Use Delete all local records only if you mean it. Type DELETE to confirm.</p>
        <p>The app does not connect to your bank and does not send your figures to AMTL.</p>`);
      return;
    }
    if (tab === "readiness") {
      const count = data.transaction_count ?? data.transactions ?? 0;
      show(`<h3>Readiness</h3>
        <p>In plain words: this page checks whether the app can see your local records.</p>
        <p>${count ? "Imported rows are on this computer." : "No imported rows yet. Open Import and choose a bank file."}</p>
        <p>Quality checks run on imported rows only. The app does not invent missing money.</p>`);
      return;
    }
    const empty = !data || (typeof data === "object" && !Object.keys(data).length);
    const lead = (data && (data.honesty || data.note || data.summary || data.wording)) || "";
    if (empty) {
      show(`<h3>${tab.replaceAll("-", " ")}</h3><p>Nothing to show yet. Import a bank file if you have not already.</p>`);
      return;
    }
    show(`<h3>${tab.replaceAll("-", " ")}</h3>${lead ? "<p>" + lead + "</p>" : "<p>In plain words: this page uses the records already on this computer.</p>"}${pretty(data)}`);
  }


  const esc = (v) => String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  async function renderNas() {
    const data = await getJson("/api/personal-finance/sources/nas/status");
    const roots = (data.roots || []).map((r) => `<li>${esc(r.root)} — ${r.reachable ? "reachable" : "not reachable from this computer"}</li>`).join("");
    const receipts = (data.receipts || []).map((r) => `<li>${esc(r.finished_at || r.started_at)}: scanned ${r.scanned_files}, indexed ${r.indexed_chunks}, skipped ${r.skipped_files}, blocked ${r.blocked_files}${r.notes ? " — " + esc(r.notes) : ""}</li>`).join("") || "<li>No indexing run yet.</li>";
    show(`<h3>NAS sources</h3>
      <p>Indexing reads the approved folders on this computer or your NAS and adds their text to Sources &amp; Search. It is read-only: nothing on the NAS is changed and nothing is sent anywhere.</p>
      <ul>${roots}</ul>
      <p>Excluded paths: ${(data.excluded_prefixes || []).map(esc).join(", ") || "none named"}.</p>
      <p>Indexed NAS passages in search: ${data.indexed_chunks}</p>
      <button id="nas-run" type="button">Index NAS sources</button>
      <p id="nas-out"></p>
      <h4>Recent runs</h4><ul>${receipts}</ul>
      <p class="muted">To use other folders, put their paths one per line in data/nas-roots.txt. Put excluded paths in data/nas-exclusions.txt.</p>`);
    document.getElementById("nas-run").onclick = async () => {
      const out = document.getElementById("nas-out");
      out.textContent = "Indexing...";
      try {
        const r = await getJson("/api/personal-finance/sources/nas/index", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ max_files: 120, max_chunks_per_file: 3 }) });
        await renderNas();
        const again = document.getElementById("nas-out");
        if (again) again.textContent = `Receipt ${r.receipt_id}: scanned ${r.scanned_files}, indexed ${r.indexed_chunks}, skipped ${r.skipped_files}, blocked ${r.blocked_files}. ${r.notes || ""}`;
      } catch (err) { out.textContent = err.message; }
    };
  }

  async function renderSms() {
    const data = await getJson("/api/personal-finance/sms/drafts");
    const rows = (data.drafts || []).map((d) => `<tr><td>${esc(d.recipient || "(no number)")}</td><td>${esc(d.body)}</td><td>${esc(d.status)}</td><td>
        ${d.status === "draft" ? `<button type="button" data-sms-approve="${d.id}">Approve</button>` : ""}
        ${d.status === "approved" && data.textbee_configured ? `<button type="button" data-sms-send="${d.id}">Send via TextBee</button>` : ""}
        ${d.status !== "sent" ? `<button type="button" data-sms-delete="${d.id}">Delete</button>` : ""}</td></tr>`).join("") || `<tr><td colspan="4">No drafts yet.</td></tr>`;
    show(`<h3>Text reminders</h3><p>${esc(data.note)}</p>
      <p>TextBee: ${data.textbee_configured ? "set up; a message is sent only when you press Send on an approved draft" : "not set up, so nothing can be sent"}.</p>
      <p><button id="sms-bills" type="button">Prepare bill reminders</button></p>
      <form id="sms-form"><input name="recipient" placeholder="Phone number (optional)"> <input name="body" placeholder="Message" required> <button>Save draft</button></form>
      <table><thead><tr><th>To</th><th>Message</th><th>Status</th><th></th></tr></thead><tbody>${rows}</tbody></table><p id="sms-out"></p>`);
    const post = (path) => getJson(path, { method: "POST" });
    document.getElementById("sms-bills").onclick = async () => { await post("/api/personal-finance/sms/prepare-bills"); renderSms(); };
    document.getElementById("sms-form").onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      await getJson("/api/personal-finance/sms/drafts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ body: fd.get("body"), recipient: fd.get("recipient") || "" }) });
      renderSms();
    };
    document.querySelectorAll("[data-sms-approve]").forEach((b) => b.onclick = async () => { await post(`/api/personal-finance/sms/drafts/${b.dataset.smsApprove}/approve`); renderSms(); });
    document.querySelectorAll("[data-sms-delete]").forEach((b) => b.onclick = async () => { await getJson(`/api/personal-finance/sms/drafts/${b.dataset.smsDelete}`, { method: "DELETE" }); renderSms(); });
    document.querySelectorAll("[data-sms-send]").forEach((b) => b.onclick = async () => {
      if (!confirm("Send this approved message through TextBee now?")) return;
      try { await post(`/api/personal-finance/sms/drafts/${b.dataset.smsSend}/send`); } catch (err) { alert(err.message); }
      renderSms();
    });
  }

  async function renderPrivacy() {
    const clock = await getJson("/api/personal-finance/clock");
    show(`<h3>Privacy</h3>
      <p>Your records stay in the local data folder on this computer. Nothing is sent unless you export a file yourself.</p>
      <p>${clock.datetime_display}. Locale ${clock.locale}. Timezone ${clock.timezone}.</p>
      <p><button id="priv-export" type="button">Export everything</button> <button id="priv-delete" type="button">Delete all local records</button></p>
      <p id="priv-out"></p>`);
    document.getElementById("priv-export").onclick = () => { window.location = "/api/personal-finance/export-all"; };
    document.getElementById("priv-delete").onclick = async () => {
      const typed = prompt("Type DELETE to remove every local record. This cannot be undone.");
      if (typed !== "DELETE") { document.getElementById("priv-out").textContent = "Nothing was removed."; return; }
      const result = await getJson("/api/personal-finance/delete-all", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ confirm: "DELETE" }) });
      document.getElementById("priv-out").textContent = result.note;
    };
  }

  window.CKPFRound1 = { renderTab };
})();
