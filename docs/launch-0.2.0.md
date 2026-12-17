# AgentMemory `v0.2.0` Launch Kit & Distribution Tracker

Date: **2026-12-17** · Release: **[v0.2.0](https://github.com/emirhannavdar/AgentMemory/releases/tag/v0.2.0)** · PyPI: **[agentmemory-local 0.2.0](https://pypi.org/project/agentmemory-local/0.2.0/)** · Official MCP Registry: **[io.github.emirhannavdar/agentmemory](https://registry.modelcontextprotocol.io/v0/servers?search=io.github.emirhannavdar%2Fagentmemory)**

## 1. Live distribution status

| Channel | Status | Link / Reference |
| --- | --- | --- |
| **PyPI (`0.2.0`)** | Live & verified | https://pypi.org/project/agentmemory-local/0.2.0/ |
| **GitHub Releases (`v0.2.0`)** | Live & verified | https://github.com/emirhannavdar/AgentMemory/releases/tag/v0.2.0 |
| **Official MCP Registry (`0.2.0`)** | Live & verified | https://registry.modelcontextprotocol.io/v0/servers?search=io.github.emirhannavdar%2Fagentmemory |
| **GitHub Discussions** | Live | [#114 — AgentMemory v0.2.0 is live on PyPI and the Official MCP Registry](https://github.com/emirhannavdar/AgentMemory/discussions/114) |
| **TensorBlock Awesome MCP Servers** | Merged & Indexed | [PR #10133](https://github.com/TensorBlock/awesome-mcp-servers/pull/10133) (badge live in `README.md`) |
| **Awesome AI Coding Tools** | PR Open | [ai-for-developers/awesome-ai-coding-tools#1861](https://github.com/ai-for-developers/awesome-ai-coding-tools/pull/1861) |
| **Awesome Agent Memory (Mnemoverse)** | PR Open (CodeRabbit approved) | [mnemoverse/awesome-agent-memory#136](https://github.com/mnemoverse/awesome-agent-memory/pull/136) |
| **Awesome Agent Memory (TeleAI-UAGI)** | PR Open (`MERGEABLE`) | [TeleAI-UAGI/Awesome-Agent-Memory#273](https://github.com/TeleAI-UAGI/Awesome-Agent-Memory/pull/273) |
| **Awesome AI Agents (Jenqyang)** | PR Open | [Jenqyang/Awesome-AI-Agents#1172](https://github.com/Jenqyang/Awesome-AI-Agents/pull/1172) |
| **`appcypher/awesome-mcp-servers`** | Upstream PR creation restricted | Fork branch ready if upstream re-opens public PRs |
| **`hesreallyhim/awesome-claude-code`** | Eligible on/after **2026-12-25** | Human web-UI form submission required (`repo age >= 14 days`) |
| **Web MCP Directories** | Ready for maintainer web form | `mcpservers.org/submit`, `pulsemcp.com/servers`, `smithery.ai`, `glama.ai/mcp/servers` |

---

## 2. Publish-ready web directory submission card

Use these verified `0.2.0` details when submitting to **mcpservers.org/submit**, **PulseMCP**, **Smithery**, or **Glama**:

- **Name:** `AgentMemory`
- **Registry ID:** `io.github.emirhannavdar/agentmemory`
- **Repository:** `https://github.com/emirhannavdar/AgentMemory`
- **PyPI Package:** `https://pypi.org/project/agentmemory-local/0.2.0/`
- **License:** `MIT`
- **Category:** `Developer Tools` / `Memory` / `Git`
- **Transport:** `stdio` (local-first, zero cloud / API keys)
- **Launch Command (`uvx`):** `uvx --no-config agentmemory-local==0.2.0 --worktree /absolute/path/to/your/git-worktree`
- **One-line summary:** Local-first SQLite/FTS5 memory and Git Intelligence MCP server (14 tools) for Codex, Claude Code, and Cursor with diff preflight, dependency/reverted-blob reintroduction checks, architecture cycle mapping, historical risk ratings, and worktree-isolated session handoffs.

---

## 3. Publish-ready community posts (`v0.2.0`)

> **Rules:** Space Reddit posts across different days and pinned showcase threads (never cross-post identical text). Do not post on LinkedIn. Do not solicit upvotes or stars.

### A. Hacker News / Show HN (Author Brief — write in your own words)

Hacker News guidelines prohibit submitting AI-generated or AI-edited text verbatim. Write your title and first comment yourself using these verified `0.2.0` facts (best timing: Tuesday–Thursday, 14:00–17:00 UTC):

- **Title pattern (rewrite in your own voice):** `Show HN: AgentMemory – Local SQLite memory and Git diff preflight for coding agents`
- **URL:** `https://github.com/emirhannavdar/AgentMemory`
- **Key technical points to cover in your own opening comment:**
  1. **Concrete problem:** A fresh coding session suggests re-adding a dependency (like Redis) that was previously reverted, or edits a risky module without checking earlier reversals, dependency cycles, or whether saved notes still match the files on disk.
  2. **What `0.2.0` actually does locally:** Python 3.12+, SQLite/FTS5, 14 stdio MCP tools (`agentmemory-local==0.2.0` on PyPI and `io.github.emirhannavdar/agentmemory` on the Official MCP Registry), loopback web dashboard, optional CPU embeddings, zero cloud accounts/API keys/telemetry.
  3. **Three engineering stances worth discussing:**
     - Raw Git observations stay read-only and separate from human-confirmed decisions (a revert shows *what* changed, never *why*).
     - Incomplete scan or parser coverage stays explicit (`unknown` risk, `Unknown / Incomplete` cycle status, `filtered_dependencies`) instead of fabricating a clean bill of health.
     - Strict 1,024–32,768 UTF-8 byte budgets across all budgeted MCP tools (even with 20 malformed manifests or 100 rename hops) with exact omission counts so tight model context windows stay predictable.
  4. **Honest limitations:** Live cross-session handoff is verified on Windows Codex; live authenticated Claude Code and Cursor handoffs still await external reports; JS/TS static relative imports are tracked in `#67`.
  5. **2-minute local check:** `uv tool install agentmemory-local==0.2.0` or `uvx --no-config agentmemory-local==0.2.0 --worktree /path/to/repo`.

### B. Reddit — `r/LocalLLaMA` (Pinned Biweekly Project Showcase thread — Day 1)

*Check the current pinned Project Showcase megathread and account eligibility rules before posting.*

> **AgentMemory 0.2.0 (MIT, local SQLite + 14 stdio MCP tools, zero API keys — now on PyPI & Official MCP Registry)**
>
> I just released `v0.2.0` of AgentMemory (`agentmemory-local` on PyPI, `io.github.emirhannavdar/agentmemory` on `registry.modelcontextprotocol.io`), a local-first Python 3.12+ CLI, loopback dashboard, and stdio MCP server for coding agents.
>
> The part specifically built for smaller/local context windows:
> - **Git Diff Preflight (`git_diff_preflight`):** Reviews `--staged`, `--working-tree`, or `--base` diffs for previously removed dependencies (ecosystem- and manifest-scoped), exact reverted blobs, deleted files, and linked decisions without storing raw diff hunks or executing repo code.
> - **Git Architecture (`git_architecture`):** Extracts directed Python module and Python/JS/TS workspace graphs, exact Tarjan SCC cycle presence, entry points, and strictly topology-inferred layers (never guessing from folder names).
> - **Strict 1,024–32,768 UTF-8 byte budgets:** Every budgeted tool packs whole ranked records inside the requested byte cap with exact `omitted` / `omitted_manifest_issues` / `omitted_cycles` counters—so even a 1 KB payload for a small local model preserves top-priority reintroduction or cycle warnings instead of silently returning "clean".
>
> Everything stays in local SQLite/FTS5 with no external LLM calls, Docker, or telemetry. Try it in a disposable repo with `uv tool install agentmemory-local==0.2.0` or `uvx --no-config agentmemory-local==0.2.0 --worktree /path/to/repo`.
>
> Repo: https://github.com/emirhannavdar/AgentMemory

### C. Reddit — `r/Python` (Pinned Showcase Thread — Day 3)

*Post inside the weekly Showcase Thread per `r/Python` rules.*

> **What My Project Does:** AgentMemory `0.2.0` (`agentmemory-local` on PyPI, MIT, Python 3.12+) is a local SQLite/FTS5 CLI, loopback web dashboard, and 14-tool stdio MCP server that lets coding agents inspect staged diffs, historical file risk, Python module/workspace dependency cycles, and SHA-256-verified decisions before editing code.
>
> **Target Audience:** Python and monorepo developers using Codex, Claude Code, or Cursor across multiple sessions or linked Git worktrees who want local, auditable context without cloud services.
>
> **Comparison:** Unlike static Markdown notes (`AGENTS.md`), AgentMemory verifies saved decisions against working-tree SHA-256 digests and Git ancestry, withholding stale advice when evidence drifts. Unlike hosted memory APIs, it runs purely on local `ast`, `tomllib`, `packaging.requirements`, SQLite FTS5, and Git plumbing without executing untrusted repo code. `0.2.0` adds `git preflight --staged`, `git architecture` (full dotted import validation to avoid third-party stem collisions like `thirdparty.utils` vs `local/utils.py`), and `git risk` with file-level coverage tracking.
>
> **Try it in a disposable repo:** `uv tool install agentmemory-local==0.2.0 && agentmemory git scan --limit 200 && agentmemory git architecture`
>
> Repo & `good first issue` tasks: https://github.com/emirhannavdar/AgentMemory

### D. Reddit — `r/mcp` (Community Showcase — Day 5)

*Check current `r/mcp` rules before posting.*

> **AgentMemory 0.2.0 is live on the Official MCP Registry (`io.github.emirhannavdar/agentmemory`) — 14 local stdio tools for Git diff preflight, architecture cycles, historical risk, and worktree-isolated memory**
>
> Just shipped `0.2.0` (`agentmemory-local` on PyPI, MIT, SQLite/FTS5, zero cloud accounts or API keys).
>
> A few MCP engineering choices I'd love feedback on from other server authors:
> - **Read-only Git tools (`git_overview`, `git_findings`, `git_explain`, `git_onboarding`, `git_preflight`, `git_diff_preflight`, `git_architecture`):** Tool calls never trigger silent scans, `git fetch`, or project DB writes, and every multi-read diff preflight validates a single coherent `HEAD` + scan signature before returning.
> - **Hard UTF-8 byte budgets (1,024–32,768 bytes):** Tested as a shared invariant across all 9 budgeted MCP tools so even 20 malformed manifests cannot blow past the requested payload budget; manifest issues are budgeted independently from findings.
> - **Explicit `--worktree` binding:** `server.json` (`2025-12-11` schema) declares `--no-config` plus mandatory `--worktree` so `uvx --no-config agentmemory-local==0.2.0 --worktree /path/to/repo` never guesses the repo from `cwd`.
>
> Windows Codex handoffs are verified; I am especially looking for sanitized setup/handoff reports from Claude Code and Cursor users in Discussions (#114).
>
> https://github.com/emirhannavdar/AgentMemory

### E. Dev.to — Technical Deep-Dive Article (Day 4, with required AI Disclosure)

> **Title:** Stopping Coding Agents From Reintroducing Reverted Code With Local Git Preflight & MCP
> **Tags:** `python`, `git`, `mcp`, `opensource`
>
> *Disclosure: This article was drafted with AI assistance and verified against AgentMemory `0.2.0`'s automated test suite and disposable Git fixtures.*
>
> If you use coding agents across multiple sessions, you have probably seen this happen: a new session proposes an obvious improvement—like adding Redis caching—completely unaware that someone already tried it, hit an offline failure, and reverted the commit two weeks ago.
>
> Static instruction files (`AGENTS.md`) work until the repo moves. Once files are renamed or manifests change, static prose keeps handing out outdated rules with complete confidence.
>
> #### Four invariants we enforced in AgentMemory `0.2.0`
>
> 1. **Separate observations from human decisions.** A Git revert tells you *what* was undone, not *why*. In `git_diff_preflight`, dependency reintroductions, exact reverted blobs, and deleted-file restorations are surfaced as read-only evidence with commit SHAs and explicit limitations—never silent bans.
> 2. **Verify freshness on read, not trust on write.** Saved decisions record file SHA-256 digests and Git ancestry. When a cited file changes on disk, the next session receives `needs_review` with the drifted path instead of stale advice.
> 3. **Never turn missing coverage into a clean result.**
>    - In `git risk`, genuinely incomplete history returns `unknown`, while unrelated binary assets elsewhere in the tree no longer erase a complete file's history (`file_complete`).
>    - In `git architecture`, exact Tarjan SCC cycle presence is separated from bounded cycle examples, full dotted Python imports are validated against real module paths, and truncated parsers report `Unknown / Incomplete` rather than `None`.
>    - In `packaging.requirements`-based manifest parsing, silently dropped or filtered dependencies increment `filtered_dependencies` and prevent false removals or reintroductions.
> 4. **Keep MCP payloads strictly inside UTF-8 byte budgets.** Even when 20 manifests are malformed in a staged diff, `git_diff_preflight` budgets `manifest_issues` independently and guarantees the serialized UTF-8 MCP wire payload never exceeds the requested `byte_budget` (1,024–32,768 bytes).
>
> #### Try it locally in 60 seconds (no account, no API key)
>
> ```sh
> uv tool install agentmemory-local==0.2.0
> agentmemory git scan --limit 200
> agentmemory git preflight --staged
> agentmemory git architecture
> agentmemory dashboard
> ```
>
> Connect Codex, Claude Code, or Cursor with `agentmemory setup --client codex` (or `claude` / `cursor`), or launch directly from the Official MCP Registry (`io.github.emirhannavdar/agentmemory`) via `uvx --no-config agentmemory-local==0.2.0 --worktree /absolute/path/to/your/git-worktree`.
>
> Full source, benchmarks, and `good first issue` tasks: https://github.com/emirhannavdar/AgentMemory

### F. X (Twitter) — 4-Post Launch Thread (Day 2, attach `docs/assets/git-intelligence.mp4`)

- **Post 1:**
  > Coding agents don't know what your team already tried and reverted.
  >
  > AgentMemory v0.2.0 is live on PyPI & the Official MCP Registry (`io.github.emirhannavdar/agentmemory`): local SQLite memory + Git Diff Preflight + Architecture cycles + Historical Risk.
  >
  > 14 stdio MCP tools. Zero cloud. Zero API keys. MIT.
  > https://github.com/emirhannavdar/AgentMemory
- **Post 2:**
  > Before committing, run `agentmemory git preflight --staged` (or call `git_diff_preflight` over MCP).
  >
  > It checks staged/working-tree/base diffs for reintroduced removed dependencies, exact reverted blobs, deleted files, and linked decisions — without storing raw diff hunks or executing repo code.
- **Post 3:**
  > Three design rules we refused to compromise on in v0.2.0:
  > - Incomplete history = `unknown` risk, never fake `low`
  > - Truncated imports = `Unknown / Incomplete` cycles, never fake `None`
  > - Every MCP response strictly obeys its 1–32 KB UTF-8 byte budget with exact omission counts
- **Post 4:**
  > Try it in 60 seconds in any Git repo:
  > `uv tool install agentmemory-local==0.2.0`
  > or via `uvx`:
  > `uvx --no-config agentmemory-local==0.2.0 --worktree /path/to/repo`
  >
  > Feedback from Claude Code & Cursor users + `good first issue` PRs welcome: https://github.com/emirhannavdar/AgentMemory/discussions/114
