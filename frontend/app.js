// Expense Tracker frontend. Talks to the Flask REST API under /api.
// All user text is inserted with textContent, never innerHTML, to avoid XSS.

const API = "/api";
let CATEGORIES = []; // loaded from the server, so the list is defined in one place only
const inr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });

const state = {
  editingId: null,
  month: currentMonth(),
  saving: false,
};

const $ = (id) => document.getElementById(id);
const form = $("expense-form");

// ---------- Helpers ----------

function pad(n) { return String(n).padStart(2, "0"); }
function currentMonth() { const d = new Date(); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`; }
function todayISO() { const d = new Date(); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; }
function money(value) { return inr.format(Number(value)); }

function monthLabel(month) {
  const [y, m] = month.split("-").map(Number);
  return new Date(y, m - 1, 1).toLocaleString("en-IN", { month: "long", year: "numeric" });
}

function dateLabel(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

async function api(path, options = {}) {
  let res;
  try {
    res = await fetch(API + path, { headers: { "Content-Type": "application/json" }, ...options });
  } catch {
    const err = new Error("Cannot reach the server. Is it running?");
    err.status = 0;
    throw err;
  }
  let body = null;
  if (res.status !== 204) {
    try { body = await res.json(); } catch { body = null; }
  }
  if (!res.ok) {
    const err = new Error(body?.message || `Request failed (${res.status})`);
    err.status = res.status;
    err.body = body;
    throw err;
  }
  return body;
}

let toastTimer;
function toast(message, type = "info") {
  const t = $("toast");
  t.textContent = message;
  t.className = `toast ${type === "error" ? "error" : ""}`;
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, message.length > 40 ? 5000 : 3000);
}

function setError(key, message) {
  const p = document.querySelector(`[data-error-for="${key}"]`);
  if (p) p.textContent = message || "";
  const input = form.elements[key];
  if (input) input.classList.toggle("invalid", Boolean(message));
}

function clearFormErrors() {
  ["title", "amount", "category", "expense_date", "description"].forEach((k) => setError(k, ""));
}

function showFieldErrors(errors) {
  Object.entries(errors).forEach(([field, message]) => {
    if (field === "_") toast(message, "error");
    else setError(field, message);
  });
}

// ---------- Expense form ----------

function readForm() {
  return {
    title: form.title.value,
    amount: form.amount.value.trim(),
    category: form.category.value,
    expense_date: form.expense_date.value,
    description: form.description.value,
  };
}

// Mirrors the server rules so the user gets instant feedback.
// The server still validates everything, so these checks are only a convenience.
function validateClient(data) {
  const errors = {};
  if (!data.title.trim()) errors.title = "Title cannot be empty.";
  if (!data.amount) errors.amount = "Amount is required.";
  else if (!/^\d+(\.\d{1,2})?$/.test(data.amount)) errors.amount = "Enter a valid amount with up to 2 decimals.";
  else if (Number(data.amount) <= 0) errors.amount = "Amount must be greater than zero.";
  if (!CATEGORIES.includes(data.category)) errors.category = "Choose a category.";
  if (!data.expense_date) errors.expense_date = "Choose a valid date.";
  else if (data.expense_date > todayISO()) errors.expense_date = "Expense date cannot be in the future.";
  return errors;
}

async function saveExpense(allowDuplicate = false) {
  if (state.saving) return; // prevents double-click from creating two records
  clearFormErrors();
  const data = readForm();
  const errors = validateClient(data);
  if (Object.keys(errors).length) { showFieldErrors(errors); return; }

  const editing = state.editingId !== null;
  const payload = JSON.stringify({ ...data, allow_duplicate: allowDuplicate });
  state.saving = true;
  $("submit-btn").disabled = true;

  try {
    if (editing) await api(`/expenses/${state.editingId}`, { method: "PUT", body: payload });
    else await api("/expenses", { method: "POST", body: payload });
    const savedMonth = data.expense_date.slice(0, 7);
    const action = editing ? "Expense updated" : "Expense added";
    // The summary shows one month; tell the user if the expense belongs to a different one.
    toast(savedMonth === state.month
      ? `${action}.`
      : `${action} to ${monthLabel(savedMonth)}. Switch the month at the top to see it in the summary.`);
    resetForm();
    await refresh();
  } catch (err) {
    if (err.status === 409 && err.body?.error === "duplicate") {
      const e = err.body.existing;
      const ok = confirm(
        `This looks like a duplicate of an existing expense:\n\n` +
        `${e.title} · ${money(e.amount)} · ${e.category} · ${dateLabel(e.expense_date)}\n\n` +
        `Save it anyway?`
      );
      state.saving = false;
      $("submit-btn").disabled = false;
      if (ok) return await saveExpense(true);
      return;
    }
    if (err.status === 400 && err.body?.fields) showFieldErrors(err.body.fields);
    else if (err.status === 404) { toast("That expense no longer exists.", "error"); resetForm(); refresh(); }
    else toast(err.message, "error");
  } finally {
    state.saving = false;
    $("submit-btn").disabled = false;
  }
}

function startEdit(expense) {
  state.editingId = expense.id;
  form.title.value = expense.title;
  form.amount.value = expense.amount;
  form.category.value = expense.category;
  form.expense_date.value = expense.expense_date;
  form.description.value = expense.description || "";
  $("form-heading").textContent = "Edit expense";
  $("submit-btn").textContent = "Save changes";
  $("cancel-edit").hidden = false;
  clearFormErrors();
  highlightEditing();
  form.title.focus();
  form.scrollIntoView({ behavior: "smooth", block: "start" });
}

function resetForm() {
  state.editingId = null;
  form.reset();
  form.expense_date.value = todayISO();
  form.category.value = "Food";
  $("form-heading").textContent = "Add expense";
  $("submit-btn").textContent = "Add expense";
  $("cancel-edit").hidden = true;
  clearFormErrors();
  highlightEditing();
}

function highlightEditing() {
  document.querySelectorAll(".expense").forEach((li) => {
    li.classList.toggle("editing", Number(li.dataset.id) === state.editingId);
  });
}

async function deleteExpense(expense) {
  const ok = confirm(`Delete "${expense.title}" (${money(expense.amount)})?\nThis cannot be undone.`);
  if (!ok) return;
  try {
    await api(`/expenses/${expense.id}`, { method: "DELETE" });
    if (state.editingId === expense.id) resetForm();
    toast("Expense deleted.");
  } catch (err) {
    toast(err.status === 404 ? "That expense was already deleted." : err.message, "error");
  }
  await refresh();
}

// ---------- Expense list ----------

function readFilters() {
  return {
    search: $("filter-search").value.trim(),
    category: $("filter-category").value,
    start_date: $("filter-start").value,
    end_date: $("filter-end").value,
  };
}

function hasFilters(f) { return Boolean(f.search || f.category || f.start_date || f.end_date); }

async function loadExpenses() {
  const filters = readFilters();
  setError("filters", "");
  if (filters.start_date && filters.end_date && filters.start_date > filters.end_date) {
    setError("filters", "'To' date cannot be before 'From' date.");
    return;
  }
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([k, v]) => { if (v) params.set(k, v); });

  try {
    const expenses = await api(`/expenses?${params}`);
    renderExpenses(expenses, hasFilters(filters));
  } catch (err) {
    if (err.status === 400 && err.body?.fields) setError("filters", Object.values(err.body.fields).join(" "));
    else toast(err.message, "error");
  }
}

function renderExpenses(expenses, filtered) {
  const list = $("expense-list");
  const empty = $("empty-state");
  list.replaceChildren();

  if (expenses.length === 0) {
    empty.hidden = false;
    empty.textContent = filtered
      ? "No expenses match your filters. Try clearing them."
      : "No expenses yet. Add your first expense using the form.";
    $("list-meta").textContent = "";
    return;
  }

  empty.hidden = true;
  $("list-meta").textContent = `Showing ${expenses.length} expense${expenses.length === 1 ? "" : "s"}, most recent first`;

  for (const exp of expenses) {
    const li = el("li", "expense");
    li.dataset.id = exp.id;

    li.append(el("div", "expense-title", exp.title));
    li.append(el("div", "expense-amount", money(exp.amount)));

    const meta = el("div", "expense-meta");
    meta.append(el("span", "tag", exp.category), el("span", "", dateLabel(exp.expense_date)));
    li.append(meta);

    const actions = el("div", "expense-actions");
    const editBtn = el("button", "btn small", "Edit");
    editBtn.type = "button";
    editBtn.addEventListener("click", () => startEdit(exp));
    const delBtn = el("button", "btn small danger", "Delete");
    delBtn.type = "button";
    delBtn.addEventListener("click", () => deleteExpense(exp));
    actions.append(editBtn, delBtn);
    li.append(actions);

    if (exp.description) li.append(el("div", "expense-desc", exp.description));
    list.append(li);
  }
  highlightEditing();
}

// ---------- Summary and budget ----------

async function loadSummary() {
  try {
    const summary = await api(`/summary?month=${state.month}`);
    renderSummary(summary);
    renderBudget(summary);
  } catch (err) {
    toast(err.message, "error");
  }
}

function renderSummary(s) {
  $("summary-heading").textContent = `Summary for ${monthLabel(s.month)}`;
  $("stat-total").textContent = money(s.total_spent);
  $("stat-count").textContent = s.expense_count;
  $("stat-top").textContent = s.highest_categories.length
    ? `${s.highest_categories.join(", ")} (${money(s.highest_amount)})`
    : "No spending yet";

  const list = $("category-breakdown");
  list.replaceChildren();
  const max = Math.max(...s.by_category.map((c) => Number(c.total)), 0);
  for (const c of s.by_category) {
    const li = el("li", s.highest_categories.includes(c.category) ? "top" : "");
    const bar = el("div", "bar");
    const fill = el("span");
    fill.style.width = max > 0 ? `${(Number(c.total) / max) * 100}%` : "0%";
    bar.append(fill);
    li.append(el("span", "", c.category), bar, el("span", "amt", money(c.total)));
    list.append(li);
  }
}

function renderBudget(s) {
  const box = $("budget-status");
  box.replaceChildren();
  const b = s.budget;
  $("clear-budget").hidden = !b;

  if (!b) {
    box.append(el("p", "muted", `No budget set for ${monthLabel(s.month)}.`));
    return;
  }

  const wrap = el("div", "budget-box");
  const lines = el("div", "budget-lines");
  lines.append(
    el("span", "", "Budget"), el("span", "value", money(b.amount)),
    el("span", "", "Spent"), el("span", "value", money(b.spent)),
    el("span", "", b.exceeded ? "Over budget by" : "Remaining"),
    el("span", "value", money(b.exceeded ? b.over_by : b.remaining)),
  );
  wrap.append(lines);

  const level = b.exceeded ? "over" : b.percent_used >= 80 ? "warn" : "ok";
  const progress = el("div", `progress ${level === "ok" ? "" : level}`);
  const fill = el("span");
  fill.style.width = `${Math.min(b.percent_used, 100)}%`;
  progress.append(fill);
  wrap.append(progress);

  let message;
  if (b.exceeded) message = `⚠ You have exceeded your budget by ${money(b.over_by)}.`;
  else if (Number(b.remaining) === 0) message = "You have used your entire budget for this month.";
  else if (level === "warn") message = `Careful: ${b.percent_used}% of your budget is used.`;
  else message = `${b.percent_used}% of your budget used.`;
  wrap.append(el("div", `alert ${level}`, message));

  box.append(wrap);
  $("budget-amount").placeholder = b.amount;
}

async function saveBudget(event) {
  event.preventDefault();
  setError("budget", "");
  const value = $("budget-amount").value.trim();
  if (!/^\d+(\.\d{1,2})?$/.test(value) || Number(value) <= 0) {
    setError("budget", "Enter a budget greater than zero, with up to 2 decimals.");
    return;
  }
  try {
    const summary = await api(`/budget/${state.month}`, { method: "PUT", body: JSON.stringify({ amount: value }) });
    $("budget-amount").value = "";
    renderBudget(summary);
    toast(`Budget set for ${monthLabel(state.month)}.`);
  } catch (err) {
    if (err.body?.fields) setError("budget", Object.values(err.body.fields).join(" "));
    else toast(err.message, "error");
  }
}

async function clearBudget() {
  if (!confirm(`Remove the budget for ${monthLabel(state.month)}?`)) return;
  try {
    const summary = await api(`/budget/${state.month}`, { method: "DELETE" });
    renderBudget(summary);
    toast("Budget removed.");
  } catch (err) {
    toast(err.message, "error");
  }
}

function refresh() { return Promise.all([loadExpenses(), loadSummary()]); }

// ---------- Setup ----------

function fillSelect(select, options, placeholder) {
  if (placeholder) select.append(new Option(placeholder, ""));
  options.forEach((o) => select.append(new Option(o, o)));
}

function debounce(fn, ms) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}

async function init() {
  try {
    CATEGORIES = await api("/categories");
  } catch (err) {
    toast(err.message, "error");
    return;
  }
  fillSelect(form.category, CATEGORIES);
  fillSelect($("filter-category"), CATEGORIES, "All categories");
  form.expense_date.max = todayISO();

  const monthInput = $("month-select");
  monthInput.value = state.month;
  monthInput.addEventListener("change", () => {
    if (!monthInput.value) { monthInput.value = state.month; return; }
    state.month = monthInput.value;
    loadSummary();
  });

  form.addEventListener("submit", (e) => { e.preventDefault(); saveExpense(); });
  $("cancel-edit").addEventListener("click", resetForm);
  $("budget-form").addEventListener("submit", saveBudget);
  $("clear-budget").addEventListener("click", clearBudget);

  $("filter-search").addEventListener("input", debounce(loadExpenses, 250));
  ["filter-category", "filter-start", "filter-end"].forEach((id) => $(id).addEventListener("change", loadExpenses));
  $("clear-filters").addEventListener("click", () => {
    ["filter-search", "filter-category", "filter-start", "filter-end"].forEach((id) => { $(id).value = ""; });
    loadExpenses();
  });

  resetForm();
  refresh();
}

init();
