import json

from test_dashboard_browser import browser_page as browser_page
from test_git_discovery import commit


def _assert_edges_outside_node_boxes(page):
    result = page.evaluate("""() => {
      const svg = document.querySelector(".archGraph svg");
      if (!svg) return { ok: false, reason: "missing svg" };
      const rects = [...svg.querySelectorAll("rect.archNode")].map(r => ({
        node: r.getAttribute("data-node"),
        x: Number(r.getAttribute("x")),
        y: Number(r.getAttribute("y")),
        w: Number(r.getAttribute("width")),
        h: Number(r.getAttribute("height")),
      }));
      const inside = (px, py, box) =>
        px >= box.x && px <= box.x + box.w && py >= box.y && py <= box.y + box.h;
      const edges = [...svg.querySelectorAll(".archEdge")];
      const checked = [];
      for (const el of edges) {
        let sx, sy, ex, ey;
        if (el.tagName.toLowerCase() === "line") {
          sx = Number(el.getAttribute("x1"));
          sy = Number(el.getAttribute("y1"));
          ex = Number(el.getAttribute("x2"));
          ey = Number(el.getAttribute("y2"));
        } else {
          sx = Number(el.getAttribute("data-start-x"));
          sy = Number(el.getAttribute("data-start-y"));
          ex = Number(el.getAttribute("data-end-x"));
          ey = Number(el.getAttribute("data-end-y"));
        }
        const hitStart = rects.find(b => inside(sx, sy, b));
        const hitEnd = rects.find(b => inside(ex, ey, b));
        checked.push({
          tag: el.tagName.toLowerCase(),
          source: el.getAttribute("data-source"),
          target: el.getAttribute("data-target"),
          sx, sy, ex, ey,
          hitStart: hitStart?.node || null,
          hitEnd: hitEnd?.node || null,
        });
      }
      return { ok: true, rectCount: rects.length, edgeCount: edges.length, checked };
    }""")
    assert result["ok"], result
    assert result["edgeCount"] > 0, result
    for edge in result["checked"]:
        assert edge["hitStart"] is None, edge
        assert edge["hitEnd"] is None, edge


def _open_architecture_with(page, tmp_path, modules, edges):
    """Render the Architecture tab from a synthetic module graph instead of a real scan."""
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    commit(tmp_path, "feat: synthetic architecture fixture")
    items = [{"kind": "module", "package": ".", "path": path, "layer": layer} for path, layer in modules]
    items += [{"kind": "module_edge", "package": ".", "source": s, "target": t} for s, t in edges]
    body = json.dumps({"state": "current", "head": "a" * 40, "commits": 1, "gaps": [], "items": items})

    def synthetic(route):
        if (route.request.post_data_json or {}).get("mode") == "architecture":
            route.fulfill(status=200, content_type="application/json; charset=utf-8", body=body)
        else:
            route.continue_()

    page.route("**/api/git/analysis", synthetic)
    page.click('button:text("Discover this project")')
    page.click('button:text("Scan project")')
    page.click('button:text-is("Architecture")', timeout=40000)
    page.wait_for_selector(".archGraph svg", timeout=20000)
    return page.evaluate("""() => ({
      drawn: [...document.querySelectorAll(".archGraph svg rect.archNode")].map(r => r.dataset.node),
      arrows: [...document.querySelectorAll(".archGraph svg .archEdge")].map(
        e => [e.getAttribute("data-source"), e.getAttribute("data-target")]
      ),
    })""")


def test_architecture_ts_package_graph_arrows_and_budget_truncation(browser_page, tmp_path):
    page = browser_page
    # Two small TypeScript packages with zero module edges must render the package graph and arrows.
    (tmp_path / "package.json").write_text(
        '{"name":"root","workspaces":["apps/*","libs/*"]}', encoding="utf-8"
    )
    (tmp_path / "apps/web/src").mkdir(parents=True)
    (tmp_path / "apps/web/package.json").write_text(
        '{"name":"web","main":"src/index.ts","dependencies":{"@org/ui":"workspace:*"}}', encoding="utf-8"
    )
    (tmp_path / "apps/web/src/index.ts").write_text("export const web = 1;\n", encoding="utf-8")
    (tmp_path / "libs/ui/src").mkdir(parents=True)
    (tmp_path / "libs/ui/package.json").write_text(
        '{"name":"@org/ui","main":"src/button.ts"}', encoding="utf-8"
    )
    (tmp_path / "libs/ui/src/button.ts").write_text("export const button = 2;\n", encoding="utf-8")
    commit(tmp_path, "feat: two TS packages")

    page.click('button:text("Discover this project")')
    page.click('button:text("Scan project")')
    page.click('button:text-is("Architecture")', timeout=40000)

    graph = page.locator(".archGraph svg")
    graph.wait_for(timeout=20000)
    box = graph.bounding_box()
    assert box and box["width"] > 400
    _assert_edges_outside_node_boxes(page)
    assert page.locator('.archGraph svg line.archEdge[data-source="apps/web"][data-target="libs/ui"]').count() == 1

    # Selecting a single package ("apps/web") must render contextual neighbor "libs/ui",
    # keep the edge visible with arrows outside boxes, visually distinguish the selected package,
    # and NOT widen summary counts.
    pkg_select = page.get_by_label("Architecture package")
    pkg_select.select_option("apps/web")
    page.wait_for_selector('.archGraph svg rect.archNodeSelected[data-node="apps/web"][data-selected="true"]', timeout=15000)
    assert page.locator('.archGraph svg rect.archNodeContext[data-node="libs/ui"][data-context="true"]').count() == 1
    assert page.locator('.archGraph svg line.archEdge[data-source="apps/web"][data-target="libs/ui"]').count() == 1
    _assert_edges_outside_node_boxes(page)
    summary_text = page.inner_text(".archSummary")
    assert "Packages\n1" in summary_text or "Packages 1" in summary_text.replace("\n", " ")
    assert "Modules\n1" in summary_text or "Modules 1" in summary_text.replace("\n", " ")
    assert "Neighbor packages (context" in page.inner_text(".archSurface")

    # Simulate a budget-truncated architecture response with an omitted cycle; UI must not claim 0 cycles.
    def truncated_response(route):
        body = route.request.post_data_json or {}
        if body.get("mode") == "architecture":
            route.fulfill(
                status=200,
                content_type="application/json; charset=utf-8",
                body=json.dumps(
                    {
                        "state": "current",
                        "head": "a" * 40,
                        "commits": 1,
                        "gaps": [],
                        "warning": "Untrusted repository data.",
                        "packages": ["apps/web", "libs/ui"],
                        "has_cycles": True,
                        "omitted_cycles": 1,
                        "cycles_incomplete": True,
                        "cycle_truncation_reasons": ["byte_budget"],
                        "items": [],
                        "omitted": 5,
                    }
                ),
            )
        else:
            route.continue_()

    page.route("**/api/git/analysis", truncated_response)
    pkg_select.select_option("libs/ui")
    page.wait_for_selector('.archCycles :text("incomplete")', timeout=15000)
    cycle_text = page.inner_text(".archCycles")
    assert "No directed dependency cycles" not in cycle_text
    assert "omitted by budget" in cycle_text
    assert "response byte budget" in cycle_text


def test_architecture_race_condition_keeps_latest_package_selection(browser_page, tmp_path):
    page = browser_page
    (tmp_path / "package.json").write_text(
        '{"name":"root","workspaces":["apps/*","libs/*"]}', encoding="utf-8"
    )
    (tmp_path / "apps/web/src").mkdir(parents=True)
    (tmp_path / "apps/web/package.json").write_text(
        '{"name":"web","main":"src/index.ts","dependencies":{"@org/ui":"workspace:*"}}', encoding="utf-8"
    )
    (tmp_path / "apps/web/src/index.ts").write_text("export const web = 1;\n", encoding="utf-8")
    (tmp_path / "libs/ui/src").mkdir(parents=True)
    (tmp_path / "libs/ui/package.json").write_text(
        '{"name":"@org/ui","main":"src/button.ts"}', encoding="utf-8"
    )
    (tmp_path / "libs/ui/src/button.ts").write_text("export const button = 2;\n", encoding="utf-8")
    commit(tmp_path, "feat: race condition fixture")

    page.click('button:text("Discover this project")')
    page.click('button:text("Scan project")')
    page.click('button:text-is("Architecture")', timeout=40000)
    page.wait_for_selector(".archGraph svg", timeout=20000)

    # Intercept fetch inside the page so we can deterministically resolve package B fast
    # and resolve/reject package A after B has already rendered.
    page.evaluate("""() => {
      const origFetch = window.fetch.bind(window);
      window.__archPending = {};
      window.fetch = (url, opts) => {
        if (String(url).includes("/api/git/analysis") && opts?.body) {
          const body = JSON.parse(opts.body);
          if (body.mode === "architecture" && body.package === "apps/web") {
            return new Promise((resolve, reject) => {
              window.__archPending[body.package] = {
                resolveReal: () => origFetch(url, opts).then(resolve, reject),
                failLate: () => resolve(new Response(JSON.stringify("Late stale error"), {
                  status: 500, headers: {"Content-Type": "application/json"}
                })),
              };
            });
          }
        }
        return origFetch(url, opts);
      };
    }""")

    pkg_select = page.get_by_label("Architecture package")
    # 1. Slow success for A (apps/web), fast success for B (libs/ui) -> B must remain on screen.
    pkg_select.select_option("apps/web")
    page.wait_for_function('() => Boolean(window.__archPending["apps/web"])')
    pkg_select.select_option("libs/ui")
    page.wait_for_selector('.archSurface :text("libs/ui/src/button.ts")', timeout=15000)
    page.evaluate('() => window.__archPending["apps/web"].resolveReal()')
    page.wait_for_timeout(300)
    surface_text = page.inner_text(".archSurface")
    assert "libs/ui/src/button.ts" in surface_text
    assert "apps/web/src/index.ts" not in surface_text
    assert pkg_select.input_value() == "libs/ui"

    # 2. Slow error for A (apps/web), fast success for B (libs/ui) -> stale error must NOT overwrite B.
    page.evaluate('() => { delete window.__archPending["apps/web"]; }')
    pkg_select.select_option("apps/web")
    page.wait_for_function('() => Boolean(window.__archPending["apps/web"])')
    pkg_select.select_option("libs/ui")
    page.wait_for_selector('.archSurface :text("libs/ui/src/button.ts")', timeout=15000)
    page.evaluate('() => window.__archPending["apps/web"].failLate()')
    page.wait_for_timeout(300)
    surface_text = page.inner_text(".archSurface")
    assert "libs/ui/src/button.ts" in surface_text
    assert "Late stale error" not in surface_text


def test_architecture_filter_preserves_loading_error_and_applies_on_load(browser_page, tmp_path):
    page = browser_page
    (tmp_path / "package.json").write_text(
        '{"name":"root","workspaces":["apps/*","libs/*"]}', encoding="utf-8"
    )
    (tmp_path / "apps/web/src").mkdir(parents=True)
    (tmp_path / "apps/web/package.json").write_text(
        '{"name":"web","main":"src/index.ts","dependencies":{"@org/ui":"workspace:*"}}', encoding="utf-8"
    )
    (tmp_path / "apps/web/src/index.ts").write_text("export const web = 1;\n", encoding="utf-8")
    (tmp_path / "apps/web/src/theme.ts").write_text("export const theme = 2;\n", encoding="utf-8")
    (tmp_path / "libs/ui/src").mkdir(parents=True)
    (tmp_path / "libs/ui/package.json").write_text(
        '{"name":"@org/ui","main":"src/button.ts"}', encoding="utf-8"
    )
    (tmp_path / "libs/ui/src/button.ts").write_text("export const button = 2;\n", encoding="utf-8")
    commit(tmp_path, "feat: stale filter regression fixture")

    page.click('button:text("Discover this project")')
    page.click('button:text("Scan project")')
    page.click('button:text-is("Architecture")', timeout=40000)
    page.wait_for_selector(".archGraph svg", timeout=20000)

    pkg_select = page.get_by_label("Architecture package")
    filter_input = page.get_by_label("Filter by path, layer or target")

    # 1. Load package B (libs/ui) first so B is rendered.
    pkg_select.select_option("libs/ui")
    page.wait_for_selector('.archSurface :text("libs/ui/src/button.ts")', timeout=15000)

    # Intercept requests for apps/web so we can pause, reject, or resolve deterministically.
    page.evaluate("""() => {
      const origFetch = window.fetch.bind(window);
      window.__archQueue = [];
      window.fetch = (url, opts) => {
        if (String(url).includes("/api/git/analysis") && opts?.body) {
          const body = JSON.parse(opts.body);
          if (body.mode === "architecture" && body.package === "apps/web") {
            return new Promise((resolve, reject) => {
              window.__archQueue.push({
                resolveReal: () => origFetch(url, opts).then(resolve, reject),
                fail: msg => resolve(new Response(JSON.stringify(msg), {
                  status: 500, headers: {"Content-Type": "application/json"}
                })),
              });
            });
          }
        }
        return origFetch(url, opts);
      };
    }""")

    # 2. Select package A (apps/web) and type into the filter WHILE A is still loading.
    pkg_select.select_option("apps/web")
    page.wait_for_function("() => window.__archQueue.length === 1")
    filter_input.fill("theme")
    surface_text = page.inner_text(".archSurface")
    assert "Loading architecture" in surface_text
    assert "libs/ui/src/button.ts" not in surface_text
    assert filter_input.input_value() == "theme"

    # 3. Fail package A's request, then type into the filter again — error must persist, no stale B.
    page.evaluate('() => window.__archQueue[0].fail("Package A temporarily unavailable")')
    page.wait_for_selector('.archSurface :text("Package A temporarily unavailable")', timeout=15000)
    filter_input.fill("button")
    surface_text = page.inner_text(".archSurface")
    assert "Package A temporarily unavailable" in surface_text
    assert "libs/ui/src/button.ts" not in surface_text
    assert filter_input.input_value() == "button"

    # 4. Trigger a fresh load of package A with filter text "theme" already set,
    #    then resolve A successfully — existing filter must stay intact and filter A's newly loaded report.
    filter_input.fill("theme")
    pkg_select.select_option("libs/ui")
    page.wait_for_selector('.archSurface', timeout=15000)
    pkg_select.select_option("apps/web")
    page.wait_for_function("() => window.__archQueue.length === 2")
    page.evaluate("() => window.__archQueue[1].resolveReal()")
    page.wait_for_selector('.archSurface :text("Modules (1)")', timeout=15000)
    surface_text = page.inner_text(".archSurface")
    modules_text = page.locator('.archSection:has(h3:text-is("Modules (1)"))').inner_text()
    assert filter_input.input_value() == "theme"
    assert "apps/web/src/theme.ts" in modules_text
    assert "apps/web/src/index.ts" not in modules_text
    assert "libs/ui/src/button.ts" not in surface_text

    # 5. Late stale success and late stale error after switching back to libs/ui must not touch UI or filter.
    filter_input.fill("button")
    pkg_select.select_option("apps/web")
    page.wait_for_function("() => window.__archQueue.length === 3")
    pkg_select.select_option("libs/ui")
    page.wait_for_selector('.archSurface :text("libs/ui/src/button.ts")', timeout=15000)
    page.evaluate("() => window.__archQueue[2].resolveReal()")
    page.wait_for_timeout(300)
    assert "libs/ui/src/button.ts" in page.inner_text(".archSurface")
    assert "apps/web/src/theme.ts" not in page.inner_text(".archSurface")
    assert filter_input.input_value() == "button"

    pkg_select.select_option("apps/web")
    page.wait_for_function("() => window.__archQueue.length === 4")
    pkg_select.select_option("libs/ui")
    page.wait_for_selector('.archSurface :text("libs/ui/src/button.ts")', timeout=15000)
    page.evaluate('() => window.__archQueue[3].fail("Late error after switch")')
    page.wait_for_timeout(300)
    surface_text = page.inner_text(".archSurface")
    assert "libs/ui/src/button.ts" in surface_text
    assert "Late error after switch" not in surface_text
    assert filter_input.input_value() == "button"


def test_architecture_dashboard_cycles_desktop_and_mobile(browser_page, tmp_path):
    page = browser_page
    (tmp_path / "package.json").write_text(
        '{"name":"root","workspaces":["apps/*","libs/*"]}', encoding="utf-8"
    )
    (tmp_path / "apps/web").mkdir(parents=True)
    (tmp_path / "apps/web/package.json").write_text(
        '{"name":"web","main":"index.js","dependencies":{"ui":"workspace:*"}}', encoding="utf-8"
    )
    (tmp_path / "apps/web/index.js").write_text("export const web = 1;\n", encoding="utf-8")
    (tmp_path / "libs/ui").mkdir(parents=True)
    (tmp_path / "libs/ui/package.json").write_text('{"name":"ui"}', encoding="utf-8")
    (tmp_path / "a.py").write_text("import b\nimport ghost_mod\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("import a\n", encoding="utf-8")
    commit(tmp_path, "feat: architecture browser fixture")

    page.click('button:text("Discover this project")')
    page.click('button:text("Scan project")')
    page.click('button:text-is("Architecture")', timeout=40000)

    graph = page.locator(".archGraph svg")
    graph.wait_for(timeout=20000)
    box = graph.bounding_box()
    assert box and box["width"] > 400
    _assert_edges_outside_node_boxes(page)
    assert page.locator(".archGraph svg path.archEdgeCycle").count() == 2

    text = page.inner_text(".archSurface")
    assert "a.py → b.py → a.py" in text
    assert "ghost_mod" in text

    # Expand cycle edges and filter by package via keyboard/select.
    page.click('summary:has-text("Cycle edges")')
    assert "a.py → b.py" in page.inner_text(".archCycles")
    pkg_select = page.get_by_label("Architecture package")
    pkg_select.select_option("apps/web")
    page.wait_for_selector('.archSurface :text("apps/web/index.js")', timeout=15000)

    # Light theme + narrow mobile viewport must hide the SVG and keep lists overflow-free.
    page.click("#theme")
    page.set_viewport_size({"width": 375, "height": 810})
    pkg_select.select_option("")
    page.wait_for_selector('.archSurface :text("a.py → b.py → a.py")', timeout=15000)
    assert page.locator(".archGraph").is_hidden()
    assert page.locator(".archCycles").is_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_architecture_draws_visible_edge_after_hidden_edges(browser_page, tmp_path):
    # Issue #76: 40 leading edges to hidden nodes must not use up the arrow cap.
    modules = [(f"p{i}.py", "unclassified") for i in range(50)]
    edges = [("p0.py", f"p{i}.py") for i in range(5, 45)] + [("p0.py", "p1.py")]
    graph = _open_architecture_with(browser_page, tmp_path, modules, edges)

    assert graph["drawn"] == [f"p{i}.py" for i in range(5)]
    assert ["p0.py", "p1.py"] in graph["arrows"]
    assert len(graph["arrows"]) <= 40
    for source, target in graph["arrows"]:
        assert source in graph["drawn"] and target in graph["drawn"], (source, target)
    _assert_edges_outside_node_boxes(browser_page)


def test_architecture_caps_drawn_edges_at_forty_in_input_order(browser_page, tmp_path):
    layers = ["entry", "intermediate", "foundation", "unclassified"]
    modules = [(f"{layer}{i}.py", layer) for layer in layers for i in range(7)]
    visible = [f"{layer}{i}.py" for layer in layers for i in range(5)]
    hidden_edge = [("entry0.py", "entry6.py")]
    drawable = [(s, t) for s in visible for t in visible if s != t]
    graph = _open_architecture_with(browser_page, tmp_path, modules, hidden_edge + drawable)

    assert len(drawable) > 40
    assert graph["arrows"] == [list(edge) for edge in drawable[:40]]


def test_architecture_cycle_status_and_isolation_coverage_states(browser_page, tmp_path):
    page = browser_page
    (tmp_path / "app.py").write_text("x = 1\n", encoding="utf-8")
    commit(tmp_path, "feat: cycle status states fixture")

    payloads = [
        # 1. Complete acyclic graph -> None
        {
            "state": "current",
            "head": "a" * 40,
            "commits": 1,
            "gaps": [],
            "packages": ["."],
            "summary": {
                "level": "module",
                "packages": 1,
                "modules": 2,
                "package_edges": 0,
                "module_edges": 1,
                "has_cycles": False,
                "cyclic_components": 0,
                "cyclic_nodes": 0,
                "cycles": 0,
                "cycle_examples": 0,
                "omitted_cycles": 0,
                "cycles_incomplete": False,
                "cycle_truncation_reasons": [],
                "entry_points": 1,
                "isolated_modules": 0,
                "isolation_unknown_modules": 0,
                "unresolved": 0,
                "unclassified": 0,
            },
            "items": [
                {"kind": "module", "package": ".", "path": "a.py", "language": "Python", "layer": "entry", "layer_basis": "inferred", "in_degree": 0, "out_degree": 1, "isolated": False, "isolation_status": "connected", "in_cycle": False},
                {"kind": "module", "package": ".", "path": "b.py", "language": "Python", "layer": "foundation", "layer_basis": "inferred", "in_degree": 1, "out_degree": 0, "isolated": False, "isolation_status": "connected", "in_cycle": False},
                {"kind": "module_edge", "package": ".", "source": "a.py", "target": "b.py", "module": "b", "basis": "inferred"},
            ],
        },
        # 2. Complete cyclic graph -> Detected (2 nodes)
        {
            "state": "current",
            "head": "a" * 40,
            "commits": 1,
            "gaps": [],
            "packages": ["."],
            "summary": {
                "level": "module",
                "packages": 1,
                "modules": 2,
                "package_edges": 0,
                "module_edges": 2,
                "has_cycles": True,
                "cyclic_components": 1,
                "cyclic_nodes": 2,
                "cycles": 1,
                "cycle_examples": 1,
                "omitted_cycles": 0,
                "cycles_incomplete": False,
                "cycle_truncation_reasons": [],
                "entry_points": 0,
                "isolated_modules": 0,
                "isolation_unknown_modules": 0,
                "unresolved": 0,
                "unclassified": 2,
            },
            "items": [
                {"kind": "cycle", "scope": "module", "package": ".", "nodes": ["a.py", "b.py", "a.py"], "edges": [], "basis": "inferred", "reason": "Directed dependency cycle across 2 modules"},
            ],
        },
        # 3. Truncated graph (import_limit) with no observed cycle -> Unknown / Incomplete
        {
            "state": "partial",
            "head": "a" * 40,
            "commits": 1,
            "gaps": ["Import parser limit omitted 1 absolute Python imports across 1 module(s); dependency and cycle analysis is incomplete."],
            "packages": ["."],
            "summary": {
                "level": "module",
                "packages": 1,
                "modules": 2,
                "package_edges": 0,
                "module_edges": 0,
                "has_cycles": False,
                "cyclic_components": 0,
                "cyclic_nodes": 0,
                "cycles": 0,
                "cycle_examples": 0,
                "omitted_cycles": 0,
                "cycles_incomplete": True,
                "cycle_truncation_reasons": ["import_limit"],
                "truncated_import_modules": 1,
                "entry_points": 0,
                "isolated_modules": 0,
                "isolation_unknown_modules": 2,
                "unresolved": 0,
                "unclassified": 2,
            },
            "items": [
                {"kind": "module", "package": ".", "path": "pkg/hub.py", "language": "Python", "layer": "unclassified", "layer_basis": "inferred", "in_degree": 0, "out_degree": 0, "isolated": False, "observed_isolated": True, "isolation_status": "unknown", "in_cycle": False},
                {"kind": "module", "package": ".", "path": "pkg/zzz_cycle.py", "language": "Python", "layer": "unclassified", "layer_basis": "inferred", "in_degree": 0, "out_degree": 0, "isolated": False, "observed_isolated": True, "isolation_status": "unknown", "in_cycle": False},
            ],
        },
        # 4. Truncated graph (import_limit) with observed cycle -> Detected (2 nodes) · incomplete
        {
            "state": "partial",
            "head": "a" * 40,
            "commits": 1,
            "gaps": [],
            "packages": ["."],
            "summary": {
                "level": "module",
                "packages": 1,
                "modules": 2,
                "package_edges": 0,
                "module_edges": 2,
                "has_cycles": True,
                "cyclic_components": 1,
                "cyclic_nodes": 2,
                "cycles": 1,
                "cycle_examples": 1,
                "omitted_cycles": 0,
                "cycles_incomplete": True,
                "cycle_truncation_reasons": ["import_limit"],
                "truncated_import_modules": 1,
                "entry_points": 0,
                "isolated_modules": 0,
                "isolation_unknown_modules": 0,
                "unresolved": 0,
                "unclassified": 2,
            },
            "items": [
                {"kind": "cycle", "scope": "module", "package": ".", "nodes": ["a.py", "b.py", "a.py"], "edges": [], "basis": "inferred", "reason": "Directed dependency cycle across 2 modules"},
            ],
        },
        # 5. Response-only example truncation (byte_budget) with detected cycle -> Detected (2 nodes) · incomplete
        {
            "state": "current",
            "head": "a" * 40,
            "commits": 1,
            "gaps": [],
            "packages": ["."],
            "omitted": 1,
            "summary": {
                "level": "module",
                "packages": 1,
                "modules": 2,
                "package_edges": 0,
                "module_edges": 2,
                "has_cycles": True,
                "cyclic_components": 1,
                "cyclic_nodes": 2,
                "cycles": 0,
                "cycle_examples": 0,
                "omitted_cycles": 1,
                "cycles_incomplete": True,
                "cycle_truncation_reasons": ["byte_budget"],
                "entry_points": 0,
                "isolated_modules": 0,
                "isolation_unknown_modules": 0,
                "unresolved": 0,
                "unclassified": 2,
            },
            "items": [],
        },
        # 6. Rejected import with no observed cycle -> Unknown / Incomplete
        {
            "state": "partial",
            "head": "a" * 40,
            "commits": 1,
            "gaps": ["Unsupported or rejected Python imports omitted 1 absolute imports across 1 module(s); dependency and cycle analysis is incomplete."],
            "packages": ["."],
            "summary": {
                "level": "module",
                "packages": 1,
                "modules": 2,
                "package_edges": 0,
                "module_edges": 0,
                "has_cycles": False,
                "cyclic_components": 0,
                "cyclic_nodes": 0,
                "cycles": 0,
                "cycle_examples": 0,
                "omitted_cycles": 0,
                "cycles_incomplete": True,
                "cycle_truncation_reasons": ["rejected_import"],
                "rejected_import_modules": 1,
                "entry_points": 0,
                "isolated_modules": 0,
                "isolation_unknown_modules": 2,
                "unresolved": 0,
                "unclassified": 2,
            },
            "items": [],
        },
    ]
    current_idx = {"value": 0}

    def route_arch(route):
        if (route.request.post_data_json or {}).get("mode") == "architecture":
            body = json.dumps(payloads[current_idx["value"]])
            route.fulfill(status=200, content_type="application/json; charset=utf-8", body=body)
        else:
            route.continue_()

    page.route("**/api/git/analysis", route_arch)
    page.click('button:text("Discover this project")')
    page.click('button:text("Scan project")')
    page.click('button:text-is("Architecture")', timeout=40000)

    def read_cards():
        return page.evaluate("""() => Object.fromEntries(
          [...document.querySelectorAll(".archStat")].map(el => [
            el.querySelector("small").textContent,
            el.querySelector("strong").textContent,
          ])
        )""")

    def reload_state(idx):
        current_idx["value"] = idx
        page.locator('select[aria-label="Architecture package"]').dispatch_event("change")
        page.wait_for_selector(".archStat", timeout=15000)

    # 1. Complete acyclic
    page.wait_for_selector(".archStat", timeout=15000)
    assert read_cards()["Cycle status"] == "None"
    assert "No directed dependency cycles in this scope." in page.locator(".archCycles").inner_text()

    # 2. Complete cyclic
    reload_state(1)
    assert read_cards()["Cycle status"] == "Detected (2 nodes)"

    # 3. Truncated graph with no observed cycle -> Unknown / Incomplete + unknown isolation
    reload_state(2)
    cards = read_cards()
    assert cards["Cycle status"] == "Unknown / Incomplete"
    assert cards["Isolated"] == "0 (2 unknown)"
    cycles_text = page.locator(".archCycles").inner_text()
    assert "Python import parser limit" in cycles_text
    assert "No directed dependency cycles" not in cycles_text
    assert "isolation unknown (import limit)" in page.locator(".archSurface").inner_text()

    # Verify dark theme + 375px mobile viewport on the incomplete state
    page.evaluate("document.documentElement.dataset.theme = 'dark'")
    assert page.locator(".archCycles").is_visible()
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.locator(".archCycles").is_visible()
    page.evaluate("document.documentElement.dataset.theme = 'light'")
    page.set_viewport_size({"width": 1280, "height": 900})

    # 4. Truncated graph with observed cycle -> Detected (2 nodes) · incomplete
    reload_state(3)
    assert read_cards()["Cycle status"] == "Detected (2 nodes) · incomplete"
    assert "Python import parser limit" in page.locator(".archCycles").inner_text()

    # 5. Response-only example truncation -> Detected (2 nodes) · incomplete
    reload_state(4)
    assert read_cards()["Cycle status"] == "Detected (2 nodes) · incomplete"
    assert "response byte budget" in page.locator(".archCycles").inner_text()

    # 6. Rejected import with no observed cycle -> Unknown / Incomplete
    reload_state(5)
    assert read_cards()["Cycle status"] == "Unknown / Incomplete"
    assert "unsupported or rejected Python imports" in page.locator(".archCycles").inner_text()


def test_architecture_interactive_node_selection_and_reset(browser_page, tmp_path):
    page = browser_page
    _open_architecture_with(
        page,
        tmp_path,
        modules=[
            ("api.py", "entry"),
            ("service.py", "intermediate"),
            ("db.py", "foundation"),
            ("solo.py", "unclassified"),
        ],
        edges=[
            ("api.py", "service.py"),
            ("service.py", "db.py"),
        ],
    )

    # 1. Clicking 'service.py' highlights outgoing -> db.py, incoming <- api.py, dims solo.py, shows selection bar.
    service_group = page.locator('.archGraph svg g.archNodeGroup[data-node="service.py"]')
    service_group.click()
    page.wait_for_selector('.archGraph svg rect.archNodeActive[data-node="service.py"][data-active="true"]')
    assert service_group.get_attribute("aria-pressed") == "true"
    assert page.locator('.archGraph svg .archEdgeOutgoing[data-source="service.py"][data-target="db.py"]').count() == 1
    assert page.locator('.archGraph svg .archEdgeIncoming[data-source="api.py"][data-target="service.py"]').count() == 1
    assert page.locator('.archGraph svg g.archNodeGroup.archDimmed[data-node="solo.py"]').count() == 1
    bar_text = page.locator(".archSelectionBar").inner_text()
    assert "service.py" in bar_text and "Outgoing: 1" in bar_text and "Incoming: 1" in bar_text

    # 2. Clear selection button restores default un-dimmed graph.
    page.click("button.archClearSelection")
    assert page.locator(".archSelectionBar").count() == 0
    assert page.locator(".archGraph svg .archDimmed").count() == 0

    # 3. Keyboard Enter activates node selection and Space toggles it off.
    api_group = page.locator('.archGraph svg g.archNodeGroup[data-node="api.py"]')
    api_group.focus()
    api_group.press("Enter")
    page.wait_for_selector('.archSelectionBar:has-text("api.py")')
    assert page.locator('.archGraph svg .archEdgeOutgoing[data-source="api.py"][data-target="service.py"]').count() == 1
    api_group = page.locator('.archGraph svg g.archNodeGroup[data-node="api.py"]')
    api_group.focus()
    api_group.press(" ")
    assert page.locator(".archSelectionBar").count() == 0

    # 4. Typing in the filter input resets any active selection cleanly.
    page.locator('.archGraph svg g.archNodeGroup[data-node="service.py"]').click()
    page.wait_for_selector(".archSelectionBar")
    page.locator(".analysisControls input").fill("db.py")
    assert page.locator(".archSelectionBar").count() == 0
    assert page.locator(".archGraph svg .archDimmed").count() == 0
