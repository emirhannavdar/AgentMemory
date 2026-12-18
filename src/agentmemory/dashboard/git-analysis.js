// Render untrusted project data only through text nodes.
function analysisInput(label, initial="") {
  const input = element("input");
  input.placeholder = label;
  input.setAttribute("aria-label", label);
  input.value = initial;
  return input;
}

function copyAnalysis(label, text, host) {
  return gitButton(label, async () => {
    const value = text();
    try {
      await navigator.clipboard.writeText(value);
      notify("Copied");
    } catch {
      const field = element("textarea");
      field.setAttribute("aria-label", label);
      field.value = value;
      host.append(field);
      field.select();
    }
  });
}

function analysisRows(host, result, inspect, filter="") {
  const list = element("div","","analysisRows");
  const matching = result.items.filter(row => JSON.stringify(row).toLowerCase().includes(filter.toLowerCase()));
  host.replaceChildren(element("p",result.message || result.warning,"meta"),list);
  if (result.gaps?.length) host.append(element("p",result.gaps.join(", "),"warning"));
  if (!matching.length) list.append(element("p","No matching evidence in this scan."));
  function draw(offset) {
    for (const row of matching.slice(offset,offset+30)) {
      const entry = element("article","","gitDelta");
      const heading = row.kind.replaceAll("_"," ");
      const name = row.kind==="risk" ? row.level[0].toUpperCase()+row.level.slice(1)+" risk — "+row.path :
        row.kind==="decision" ? "#" + row.decision_id + " " + (row.title || "Review required") :
        row.kind==="error" ? "#" + row.error_id + " " + row.error :
        row.kind==="guardrail" ? (row.title || row.rule || "Guardrail") :
        row.subject || row.title || row.path;
      entry.append(element("small",[heading,(row.outcome || row.status)?.replaceAll("_"," ") || row.basis,row.commit?.slice(0,10)].filter(Boolean).join(" / "),"meta"),
        element("h3",name));
      const facts = [row.body,row.solution,row.message,row.reason,...(row.review_reasons || [])];
      if (row.kind==="guardrail" && row.matches?.length) {
        for (const ev of row.matches) {
          if (ev.source && ev.target) facts.push(ev.source + " → " + ev.target);
          else if (ev.dependency && ev.path) facts.push(ev.dependency + " in " + ev.path + (ev.source ? " (" + ev.source + ")" : ""));
        }
      }
      if (row.kind==="risk" && row.coverage_reason) facts.push(row.coverage_reason);
      if (row.kind==="risk" && row.changes!==undefined) facts.push(riskCounts(row));
      if (row.kind!=="risk" && row.path && row.path !== name) facts.push(row.path);
      if (row.kind==="rename") facts.push("Previously "+row.previous_path);
      if (row.kind==="hotspot") facts.push(row.commits+" commits / "+row.fixes+" fix commits / +"+row.added+
        " −"+row.removed+" lines / "+new Date(row.last*1000).toISOString().slice(0,10));
      if (row.possible_reintroduction_after) facts.push("Possible reintroduction after "+row.possible_reintroduction_after.slice(0,10));
      if (row.kind==="pair") facts.push(row.other+" / "+row.shared+" shared commits / Jaccard "+row.jaccard);
      if (row.kind==="dependent") facts.push(row.via+" / depth "+row.depth+" / depends on "+row.target);
      else if (row.target) facts.push("Target "+row.target);
      if (row.kind==="related_test") facts.push("Matched by "+row.via);
      if (row.files?.length) facts.push(row.files.join(", "));
      if (row.commits?.length) facts.push("Commits "+row.commits.map(c=>c.slice(0,10)).join(", "));
      if (row.git_commit && !row.commits?.includes(row.git_commit)) facts.push("Evidence "+row.git_commit.slice(0,10));
      if (row.error_ids?.length) facts.push("Errors "+row.error_ids.join(", "));
      for (const fact of facts.filter(Boolean)) entry.append(element("p",fact));
      if (row.check) entry.append(element("p",row.check,"meta"));
      if (row.kind==="guardrail" && row.decision_id) {
        const linked = (typeof groups !== "undefined" ? (groups.Decisions || []) : []).find(d => String(d.id) === String(row.decision_id));
        const label = "Decision #" + row.decision_id + (row.decision_title ? " — " + row.decision_title : "");
        if (linked && typeof window !== "undefined" && typeof window.inspect === "function") entry.append(gitButton(label, () => window.inspect(linked)));
        else entry.append(element("p", label + (row.decision_status ? " (" + row.decision_status + ")" : ""), "meta"));
      }
      if (row.candidate && inspect) entry.append(gitButton("Review candidate",()=>inspect(row.id)));
      list.append(entry);
    }
    if (offset+30<matching.length) {
      const more = gitButton("Show more",()=>{ more.remove(); draw(offset+30); });
      list.append(more);
    }
  }
  draw(0);
}

function onboardingPanel(content, items) {
  const host = element("section");
  content.append(host);
  const actions = element("div","","actions");
  const select = element("select");
  select.setAttribute("aria-label","Onboarding package");
  select.add(new Option("Whole project",""));
  for (const row of items.filter(r=>r.kind==="package")) select.add(new Option(row.path,row.package));
  const output = element("div");
  const run = gitButton("Start onboarding",async()=>{
    run.disabled=true;
    try {
      const result = await api("git/analysis",{mode:"onboarding",package:select.value,budget:8192});
      analysisRows(output,result);
      if (result.inventory) {
        const i=result.inventory;
        output.prepend(element("h3",i.languages.join(", ")),element("p",
          i.module+" modules / "+i.package+" packages / "+i.test+" tests / "+i.ci+" CI files"));
      }
      output.prepend(copyAnalysis("Copy report",()=>JSON.stringify(result,null,2),output),
        element("p",result.omitted+" records omitted to fit 8,192 bytes","meta"));
    } catch(error) { output.textContent=error.message; }
    finally { run.disabled=false; }
  });
  actions.append(select,run);
  host.append(actions,output);
}
