const healthLabels = {
  discovery: "Git Intelligence",
  integrity: "Database integrity", database: "Database access", records: "Active decisions",
  conflicts: "Conflicting decisions", evidence: "Git evidence", similarity: "Similar pairs",
  archive: "Archive suggestions", backups: "Project backups", plugins: "Plugins", coverage: "Scan coverage",
};
const healthStates = {
  healthy: "Healthy", needs_attention: "Needs attention", critical: "Critical",
  warning: "Review", info: "Info", unknown: "Unknown",
};

function healthCheck(check, decisions) {
  const row = element("details", "", "checkRow");
  const heading = element("summary");
  const label = healthLabels[check.code] || check.code.replace("rule:", "Rule / ").replace("guardrail:", "Guardrail / ");
  const title = element("span", label);
  const text = check.count && check.code !== "backups" ? check.count + " / " : "";
  const state = element("span", text + healthStates[check.severity], "status " + check.severity);
  heading.append(title, state);
  row.append(heading, element("p", check.message, "meta"));
  if (check.code === "discovery") row.append(jump("discovery","Review scan"));
  if (check.code === "backups") {
    if (check.latest) row.append(element("p", "Last copy — " + new Date(check.latest * 1000).toLocaleString()));
    const button = element("button", "Storage & backups");
    button.onclick = () => $("#storage").click();
    row.append(button);
  }
  if (check.code === "plugins" || check.code.startsWith("rule:") || check.code.startsWith("guardrail:")) {
    const button = element("button", "Manage plugins");
    button.onclick = () => $("#plugins").click();
    row.append(button);
  }
  if (check.code.startsWith("guardrail:") && check.decision_id) {
    const item = decisions.get(String(check.decision_id));
    const link = element("button", "Decision #" + check.decision_id + (item ? "  " + item.title : "  (" + (check.decision_status || "linked") + ")"), "related");
    link.onclick = () => {
      if (item) inspect(item);
      else { dialog.close(); load(); }
    };
    const wrap = element("div", "", "finding");
    wrap.append(link);
    row.append(wrap);
  }
  for (const ids of check.examples) {
    const links = element("div", "", "finding");
    for (const id of ids) {
      const item = decisions.get(String(id));
      const link = element("button", "#" + id + (item ? "  " + item.title : "  Refresh memory"), "related");
      link.onclick = () => {
        if (item) inspect(item);
        else { dialog.close(); load(); }
      };
      links.append(link);
    }
    row.append(links);
  }
  if (check.examples.length && check.count > check.examples.length) {
    row.append(element("p", "Showing the first " + check.examples.length + " examples.", "meta"));
  }
  return row;
}

async function showHealth() {
  surface.replaceChildren();
  const current = generation;
  surface.append(element("p", "Checking local records and backups…"));
  try {
    const report = await api("health");
    if (current !== generation) return;
    const summary = element("div", "", "healthSummary " + report.status);
    const label = element("div");
    label.append(element("strong", healthStates[report.status]),
      element("div", report.active + " active decisions", "meta"));
    const scan = element("button", "Run again");
    scan.onclick = () => load();
    const actions = element("div", "", "actions");
    const filter = element("select");
    filter.setAttribute("aria-label", "Filter health checks");
    filter.add(new Option("All checks", "all"));
    filter.add(new Option("Needs review", "review"));
    filter.add(new Option("Healthy", "healthy"));
    const copy = copyAnalysis("Copy CLI command", () => "agentmemory health --json", actions);
    actions.append(filter, scan, copy);
    summary.append(label, actions);
    surface.replaceChildren(summary);
    const decisions = new Map((groups.Decisions || []).map(item => [item.id, item]));
    const order = ["critical", "warning", "unknown", "info", "healthy"];
    const checks = report.checks.sort((a,b) => order.indexOf(a.severity) - order.indexOf(b.severity));

    const list = element("div");
    surface.append(list);
    function showChecks() {
      const visible = checks.filter(check => filter.value === "all" || (filter.value === "healthy" ?
        check.severity === "healthy" : ["critical", "warning", "unknown"].includes(check.severity)));
      list.replaceChildren(...visible.map(check => healthCheck(check, decisions)));
      if (!visible.length) list.append(element("p","No checks match this filter.", "empty"));
      else if (["critical","warning"].includes(visible[0].severity)) list.firstChild.open = true;
    }
    filter.onchange = showChecks;
    showChecks();
    surface.append(element("p", "Read-only scan. Open a check to review its findings.", "meta"));
  } catch (error) {
    if (current === generation) surface.replaceChildren(element("p", error.message));
  }
};
