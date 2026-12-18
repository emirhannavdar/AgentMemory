async function addExportPlugins(actions) {
  try {
    const plugins = await api("plugins");
    for (const spec of plugins.filter(item => item.type === "export" && item.enabled)) {
      const button = element("button", spec.name);
      button.onclick = () => download("text", actions, spec.name);
      actions.append(button);
    }
  } catch {
    if (actions.isConnected) $("#message").textContent = "Local templates unavailable.";
  }
}

function pluginCard(spec) {
  const card = element("details", "", "checkRow");
  const summary = element("summary");
  const state = spec.type === "invalid" ? "Invalid" : spec.enabled ? "Enabled" : "Disabled";
  summary.append(element("span", spec.name), element("span", state, "status " + (spec.enabled ? "healthy" : "info")));
  card.append(summary, element("p", spec.description));
  if (spec.type !== "invalid") {
    const content = spec.rule ? JSON.stringify(spec.rule, null, 2) :
      spec.guardrail ? JSON.stringify(spec.guardrail, null, 2) : spec.template;
    card.append(element("pre", content, "pluginText"));
  }
  const actions = element("div", "", "actions");
  if (spec.type !== "invalid") {
    const toggle = element("button", spec.enabled ? "Disable" : "Enable");
    toggle.onclick = () => managePlugins({action: spec.enabled ? "disable" : "enable", name: spec.name});
    actions.append(toggle);
  }
  if (spec.enabled && spec.type === "export") {
    const button = element("button", "Export decisions");
    button.onclick = () => download("text", actions, spec.name);
    actions.append(button);
  }
  if (spec.enabled && (spec.type === "health-rule" || spec.type === "guardrail")) {
    const check = element("button", "Run health check");
    check.onclick = () => $("#health").click();
    actions.append(check);
  }
  const remove = element("button", "Remove");
  remove.onclick = () => ask("Remove plugin?", spec.name, "Remove", () =>
    managePlugins({action: "remove", name: spec.name, confirm: true}));
  actions.append(remove);
  card.append(actions);
  return card;
}

async function managePlugins(fields) {
  const current = generation;
  const controls = surface.querySelectorAll("button, input");
  for (const button of controls) button.disabled = true;
  $("#notice").textContent = "";
  try {
    const specs = await api("plugins", fields);
    if (current !== generation) return;
    if (fields) notify("Plugins updated");
    const file = element("input");
    file.type = "file";
    file.accept = ".toml";
    file.hidden = true;
    file.onchange = async () => {
      const selected = file.files[0];
      file.value = "";
      if (!selected) return;
      if (!selected.name.toLowerCase().endsWith(".toml") || selected.size > 16384) {
        $("#notice").textContent = "Select a TOML file up to 16 KiB.";
        return;
      }
      try {
        const toml = new TextDecoder("utf-8", {fatal:true}).decode(await selected.arrayBuffer());
        if (current === generation) await managePlugins({action: "install", toml});
      } catch {
        if (current === generation) $("#notice").textContent = "Cannot read this UTF-8 file.";
      }
    };
    const add = element("button", "Import TOML", "primary");
    add.onclick = () => file.click();
    const toolbar = element("div", "", "reportTools");
    toolbar.append(element("span", "Project templates and health rules start disabled. Review each file before enabling it."), add, file);
    surface.replaceChildren(toolbar);
    for (const [kind, title] of [["guardrail","Decision guardrails"], ["health-rule","Health rules"], ["export","Export templates"], ["invalid","Invalid plugins"]]) {
      const group = specs.filter(item => item.type === kind);
      if (!group.length && kind === "invalid") continue;
      surface.append(element("h3", title));
      if (!group.length) surface.append(element("p", "None installed.", "meta"));
      for (const spec of group) surface.append(pluginCard(spec));
    }
  } catch (error) {
    if (!fields && current === generation) surface.replaceChildren();
    if (current === generation) $("#notice").textContent = fields?.action === "install" ?
      "Import failed. Use plugin validate to check the file and check for a duplicate name." : error.message;
  } finally {
    for (const button of controls) button.disabled = false;
  }
}
