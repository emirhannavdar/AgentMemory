function gitButton(label, action, style = "") {
  const button = element("button", label, style);
  button.onclick = action;
  return button;
}

function scopeControls(config, run) {
  const panel = element("details", "", "gitScope");
  panel.append(element("summary", "Customize"));
  function field(label, type, value) {
    const row = element("label", label);
    const input = element("input");
    input.type = type;
    if (type === "checkbox") input.checked = Boolean(value);
    else input.value = value || "";
    row.append(input);
    panel.append(row);
    return input;
  }
  const limit = field("Commits (1–10,000)", "number", config.limit || 200);
  const prefix = field("Only this directory", "text", config.prefix);
  const exclude = field("Exclude directory", "text", config.exclude);
  const quick = field("Quick scan of manifests and up to 50 commits", "checkbox", config.quick);
  const auto = field("Refresh on dashboard startup if HEAD changed", "checkbox", config.auto);
  const values = () => ({limit:Number(limit.value),prefix:prefix.value,exclude:exclude.value,
    quick:quick.checked,auto:auto.checked});
  panel.append(element("p","Use repository-relative directories. Credential files, generated outputs and unsafe paths stay excluded.","meta"),
    gitButton("Compare tracked edits", () => run("local",values())));
  return {panel,values};
}

function showScanCounts(title, counts) {
  const reasons = Object.entries(counts || {}).filter(([, count]) => count > 0)
    .map(([reason, count]) => count + " " + reason.replaceAll("_", " "));
  if (reasons.length) surface.append(element("p", title + " — " + reasons.join(" / "), "meta"));
}

async function showDiscovery() {
  const current = generation;
  const live = element("p","Reading scan status…","meta");
  live.setAttribute("role","status");
  surface.replaceChildren(live);
  async function run(route,fields) {
    if (generation !== current) return;
    try {
      live.textContent = "Checking local project…";
      const result = await api("git/" + route,fields);
      if (generation !== current) return;
      if (route === "local") {
        live.textContent = "";
        openPanel("Uncommitted");
        detail.append(element("p","Temporary comparison against HEAD. New staged files use index content. Existing paths use working files. Untracked paths are omitted. Line endings count."));
        detail.append(element("pre",JSON.stringify(result,null,2),"gitEvidence"));
      } else render();
    } catch (error) { live.textContent = error.message; }
  }
  try {
    const info = await api("git");
    if (current !== generation) return;
    live.textContent = info.notice || "";
    if (info.state === "scanning") {
      live.textContent = "Scanning committed files and history locally…";
      surface.append(gitButton("Cancel scan",()=>run("cancel",{})));
      setTimeout(()=>{ if (generation === current) showDiscovery(); },1200);
      return;
    }
    if (info.message) surface.append(element("p",info.message));
    if (["empty","named"].includes(info.state)) return;
    const line = element("div","","sectionTitle");
    line.append(element("h2",$("#project").textContent),element("span",info.state,"status"));
    const revision = info.branch + " / " + (info.checkout || info.head).slice(0,12);
    surface.append(line,element("p",revision,"meta"));
    if (info.scanned) {
      surface.append(element("p",info.commits + " commits at " + info.head.slice(0,12) +
        " / " + new Date(info.scanned*1000).toLocaleString() + " / " +
        info.payload_bytes.toLocaleString() + " bytes of project scan data","meta"));
      surface.append(element("p",(info.config.quick ? "Manifests only" : "Supported files") +
        " / " + (info.config.prefix || "Root") + " / " + (info.config.auto ? "Auto refresh on" : "Manual refresh"),"meta"));
      if (info.coverage) {
        const c = info.coverage;
        const parts = [c.inspected + " inspected"];
        if (c.partially_inspected) parts.push("including " + c.partially_inspected + " partial");
        if (c.skipped) parts.push(c.skipped + " skipped");
        surface.append(element("p","Snapshot coverage: " + parts.join(" / "),"meta"));
        showScanCounts("Skipped at HEAD", c.skip_breakdown);
        showScanCounts("Partially inspected at HEAD", c.partial_breakdown);
      }
      showScanCounts("History only", info.history_coverage);
      if (info.gaps.length) surface.append(element("p",info.gaps.join(", "),"warning"));
    }
    surface.append(element("p","Read committed files and Git history at HEAD. Unsaved edits stay out. Structural results and short subjects stay in local SQLite. Clear scans removes them across linked worktrees."));
    const scope = scopeControls(info.config || {},run);
    const actions = element("div","","actions");
    actions.append(gitButton(info.scanned ? "Refresh scan" : "Scan project",()=>run("scan",scope.values()),"primary"));
    if (!info.scanned) actions.append(jump("Overview","Not now"));
    actions.append(gitButton("Clear scans",()=>ask("Clear project scans?",
      "Remove derived data from all linked worktrees in this database. Saved decisions, errors and existing backups remain.",
      "Clear scans",()=>run("clear",{confirm:"clear"}))));
    surface.append(actions,scope.panel);
    if (info.scanned && info.state !== "stale") gitFindings(info);
  } catch(error) { live.textContent = error.message; }
}
