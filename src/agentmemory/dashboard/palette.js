function selectProject() {
  if (!groups.Decisions) return;
  closeMenu();
  openPanel("Select project");
  const active = element("button", $("#project").textContent, "related");
  active.prepend(icon("check"));
  active.onclick = () => dialog.close();
  detail.append(active, element("p","This link grants access to one local project. To switch, start another dashboard and paste its private link. Links are never saved in settings."));
  const box = element("form");
  const input = element("input");
  input.type = "password";
  input.autocomplete = "off";
  input.required = true;
  input.placeholder = "http://127.0.0.1:…";
  const label = element("label","Local dashboard link");
  label.append(input);
  const go = element("button","Open project","primary");
  go.type = "submit";
  box.append(label,go);
  detail.append(box);
  box.onsubmit = event => {
    event.preventDefault();
    const match = /^http:\/\/127\.0\.0\.1:([1-9]\d{0,4})\/#([\w-]{43})(?:\?.*)?$/.exec(input.value.trim());
    if (!match || Number(match[1]) > 65535) {
      $("#message").textContent = "Use the private link printed by a local AgentMemory dashboard.";
      return;
    }
    const address = "http://127.0.0.1:" + match[1] + "/#" + match[2];
    guard(() => {
      input.value = "";
      dialog.close();
      if (match[1] === location.port) {
        if (match[2] === token) navigate("Overview");
        else notify("This link does not match the current server.");
      } else location.assign(address);
    });
  };
}
function palette() {
  if (!groups.Decisions) return;
  closeMenu();
  openPanel("Search project");
  dialog.className = "palette";
  const input = element("input");
  input.type = "search";
  input.placeholder = "Search records or jump to a page…";
  input.setAttribute("aria-label","Global search");
  const list = element("div","","commands");
  const entries = Object.entries(destinations).map(([key,[title,symbol]]) =>
    ({title,symbol,kind:"Page",search:title.toLowerCase(),run:() => navigate(key)}));
  for (const key of ["Decisions","Sessions","Errors","Archive"]) {
    for (const item of groups[key]) entries.push({
      title:item.title, symbol:key, kind:destinations[key][0], search:item.search, run:() => guard(() => {
        if (dirty()) render();
        inspect(item);
      })
    });
  }
  const limit = 60;
  const status = element("p", "", "paletteHint meta");
  status.setAttribute("role", "status");
  status.setAttribute("aria-live", "polite");
  status.hidden = true;
  function results() {
    list.replaceChildren();
    const trimmed = input.value.toLowerCase().trim();
    const terms = trimmed ? trimmed.split(/\s+/) : [];
    let count = 0;
    let overflow = false;
    for (const entry of entries) {
      if (terms.length && !terms.every(word => entry.search.includes(word))) continue;
      if (count === limit) {
        overflow = true;
        break;
      }
      const row = element("button");
      row.append(icon(entry.symbol),element("span",entry.title,"ellipsis"),element("small",entry.kind));
      row.onclick = entry.run;
      list.append(row);
      count++;
    }
    if (!count) list.append(element("p","No matching records or pages."));
    status.hidden = !overflow;
    status.textContent = overflow ? "Showing first 60 matches — refine your query to narrow results." : "";
    list.scrollTop = 0;
  }
  detail.onkeydown = event => {
    if (!list.isConnected) return;
    if (event.key === "Escape") {
      event.preventDefault();
      closeDialog();
      return;
    }
    if (event.target === input && event.key === "Enter") {
      event.preventDefault();
      list.querySelector("button")?.click();
      return;
    }
    if (!["ArrowDown","ArrowUp"].includes(event.key)) return;
    event.preventDefault();
    const nodes = [input,...list.querySelectorAll("button")];
    nodes[(nodes.indexOf(event.target)+(event.key === "ArrowDown" ? 1 : -1)+nodes.length)%nodes.length].focus();
  };
  input.oninput = results;
  detail.append(input,list,status);
  results();
  input.focus();
}
