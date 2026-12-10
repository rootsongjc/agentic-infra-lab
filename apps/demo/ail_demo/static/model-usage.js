// Both demos render the same measured values, independently of the execution trace.
const drawn = new WeakMap();
const node = (tag, text) => {
  const element = document.createElement(tag);
  if (text != null) element.textContent = text;
  return element;
};

export function renderModelUsage(root, calls, t, lang, simulated = false) {
  calls ??= [];
  root.hidden = !calls.length;
  const signature = JSON.stringify([lang, simulated, calls]);
  if (drawn.get(root) === signature) return;
  drawn.set(root, signature);
  if (!calls.length) {
    root.replaceChildren();
    return;
  }
  const locale = lang === "zh" ? "zh-CN" : "en-US";
  const integer = new Intl.NumberFormat(locale, {maximumFractionDigits: 0});
  const decimal = new Intl.NumberFormat(locale, {maximumFractionDigits: 1});
  const display = (value, format = integer) => Number.isFinite(value) ? format.format(value) : "—";
  const columns = [
    ["input_tokens", t("model_usage.input")],
    ["cached_tokens", t("model_usage.cached")],
    ["output_tokens", t("model_usage.output")],
    ["total_tokens", t("model_usage.total")],
    ["ttft_ms", t("model_usage.ttft"), integer, t("model_usage.ttft_tip")],
    ["prefill_ms", t("model_usage.prefill"), integer, t("model_usage.prefill_tip")],
    ["tokens_per_second", t("model_usage.rate"), decimal, t("model_usage.rate_tip")],
  ];
  const title = node("h3", t("model_usage.title"));
  root.setAttribute("aria-label", title.textContent);
  const totals = node("dl");
  const usageColumns = columns.filter(([key]) => ["input_tokens", "output_tokens", "total_tokens"].includes(key));
  for (const [key, label] of [["count", t("model_usage.calls")], ...usageColumns]) {
    const values = calls.map(call => call[key]).filter(Number.isFinite);
    const value = key === "count" ? calls.length : values.length ? values.reduce((a, b) => a + b, 0) : null;
    const pair = node("div");
    pair.append(node("dt", label), node("dd", display(value)));
    totals.append(pair);
  }
  const table = node("table"), head = table.createTHead().insertRow();
  table.setAttribute("role", "table");
  head.parentElement.setAttribute("role", "rowgroup");
  head.setAttribute("role", "row");
  const addHead = (row, text, scope, tip) => {
    const th = node("th", text);
    th.scope = scope;
    th.setAttribute("role", scope === "col" ? "columnheader" : "rowheader");
    if (tip) th.title = tip;
    row.append(th);
  };
  addHead(head, t("model_usage.model"), "col");
  for (const [, label, , tip] of columns) addHead(head, label, "col", tip);
  const body = table.createTBody();
  body.setAttribute("role", "rowgroup");
  for (const [index, call] of calls.entries()) {
    const row = body.insertRow();
    row.setAttribute("role", "row");
    const label = `${index + 1}. ${call.model}`;
    addHead(row, call.ok ? label : t("model_usage.failed", {call: label}), "row");
    for (const [key, heading, format, tip] of columns) {
      const cell = row.insertCell();
      cell.setAttribute("role", "cell");
      const mobileHeading = node("span", heading);
      mobileHeading.className = "model-usage-label";
      mobileHeading.setAttribute("aria-hidden", "true");
      if (tip) mobileHeading.title = tip;
      cell.append(mobileHeading, node("span", display(call[key], format)));
    }
  }
  const scroll = node("div");
  scroll.className = "model-usage-scroll";
  scroll.tabIndex = 0;
  scroll.setAttribute("role", "region");
  scroll.setAttribute("aria-label", t("model_usage.details"));
  scroll.append(table);
  const notes = [
    simulated ? t("model_usage.simulated") : null,
    calls.some(call => usageColumns.some(([key]) => call[key] == null)) ? t("model_usage.partial") : null,
  ].filter(Boolean);
  root.replaceChildren(title, totals, scroll, ...notes.map(note => node("p", note)));
}
