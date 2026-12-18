# AgentMemory v0.3.0 Launch & Community Pack

Release: [v0.3.0 on PyPI](https://pypi.org/project/agentmemory-local/0.3.0/) · [GitHub Latest Release](https://github.com/emirhannavdar/AgentMemory/releases/tag/v0.3.0) · [Official MCP Registry](https://registry.modelcontextprotocol.io/v0/servers?search=io.github.emirhannavdar%2Fagentmemory) · [Discussion #149](https://github.com/emirhannavdar/AgentMemory/discussions/149)

Maintainer-ready English drafts for `v0.3.0`. Review each platform's current rules and pinned showcase threads before posting. Do not solicit upvotes, post duplicates, or share private local paths.

## 1. Hacker News — Show HN (author brief only)

Hacker News guidelines prohibit AI-written or AI-edited submissions. Write your own title and first comment from scratch in your own voice using these verified facts:

- **Suggested title angle (rewrite in your own words):** `Show HN: AgentMemory – Local SQLite memory, Git diff preflight, and guardrails for coding agents`
- **URL:** `https://github.com/emirhannavdar/AgentMemory`
- **Key facts to cover in your own opening comment:**
  - The concrete failure mode: a new coding session suggests reintroducing a reverted dependency or violating a past architectural choice without checking Git history or verifying whether saved notes still match files on disk.
  - What `v0.3.0` ships: Python 3.12+, local SQLite/FTS5, 16 stdio MCP tools, loopback web dashboard, zero cloud account / API key / telemetry (`uv tool install agentmemory-local==0.3.0` or `uvx --no-config agentmemory-local==0.3.0 --worktree <path>`).
  - Differentiators: read-only Git Diff Preflight (`--staged` / `--working-tree` / `--base`) with deterministic reintroduction checks, opt-in declarative TOML Decision Guardrails, static Python + JS/TS Git Architecture cycle/layer mapping, SHA-256 file evidence freshness checks (`needs_review` withholding stale advice), linked-worktree sharing + clone isolation, and strict UTF-8 byte budgets (1,024–32,768 bytes).
  - Honest boundaries: Git observations never invent why a revert happened; incomplete scan/manifest coverage reports explicit `unknown` instead of false `low`/`pass`; Codex handoff is verified live on Windows while authenticated Claude Code, Cursor, and VS Code handoffs welcome community reports.

## 2. Reddit — `r/LocalLLaMA` (Pinned Project Showcase Thread)

Check the current biweekly Project Showcase thread rules before posting.

> **AgentMemory v0.3.0 (MIT, local SQLite + 16 stdio MCP tools, zero API keys)**
>
> I maintain AgentMemory, a local-first Python 3.12+ CLI, loopback dashboard, and stdio MCP server for coding agents (Codex, Claude Code, Cursor, VS Code).
>
> The core goal is preventing a fresh session from reintroducing reverted dependencies, breaking module boundaries, or trusting stale notes when code has already moved on:
> - **Git Diff Preflight (`git_diff_preflight`):** Reviews `--staged`, `--working-tree`, and `--base` edits for reintroduced dependencies, exact reverted blobs, deleted files, and linked decisions without storing raw diff hunks.
> - **Decision Guardrails:** Opt-in TOML rules for dependencies and static module/package boundaries that explicitly report `unknown` instead of silently passing when coverage is incomplete.
> - **Strict UTF-8 byte budgets (1,024–32,768 bytes):** Built for tight local-model context windows — packs highest-priority signals first (cycles, stale decisions, violations) and reports exact `omitted` counts so tight budgets never fabricate clean results.
> - **Local-only:** One SQLite/FTS5 file, optional CPU embeddings, worktree/clone isolation, zero cloud backend or telemetry.
>
> Install in a disposable repo: `uv tool install agentmemory-local==0.3.0 && agentmemory git scan --limit 200 && agentmemory git preflight --staged`
>
> Repo: https://github.com/emirhannavdar/AgentMemory

## 3. Reddit — `r/Python` (Weekly Showcase Thread)

Post inside the pinned Showcase Thread per `r/Python` rules.

> **What My Project Does:** AgentMemory (`agentmemory-local` v0.3.0 on PyPI, MIT, Python 3.12+) is a local SQLite/FTS5 CLI, loopback web dashboard, and 16-tool stdio MCP server that connects Git history, static Python + JS/TS architecture analysis, deterministic TOML Decision Guardrails, and human-confirmed architectural decisions for coding agents.
>
> **Target Audience:** Python and monorepo developers using Codex, Claude Code, Cursor, or VS Code across multiple sessions or Git worktrees who want auditable, local-only project memory without cloud APIs or telemetry.
>
> **Comparison:** Unlike static Markdown prompt files (`AGENTS.md`), AgentMemory verifies saved decisions against working-tree SHA-256 digests and Git ancestry, withholding stale advice as `needs_review` when evidence drifts. Unlike hosted memory APIs, all parsing uses stdlib `ast`, `tomllib`, `packaging.requirements`, SQLite FTS5, and read-only Git plumbing — zero repository code execution.
>
> **Try it:** `uv tool install agentmemory-local==0.3.0` then `agentmemory git scan --limit 200` and `agentmemory dashboard` inside a disposable Git repository.
>
> Repo & open `good first issue` / `help wanted` tasks: https://github.com/emirhannavdar/AgentMemory

## 4. Reddit — `r/mcp`

Verify current `r/mcp` posting guidelines before posting.

> **AgentMemory v0.3.0 (MIT, local stdio MCP server — Official MCP Registry + PyPI)**
>
> Just shipped `v0.3.0` of AgentMemory (`io.github.emirhannavdar/agentmemory` on the Official MCP Registry, `agentmemory-local==0.3.0` on PyPI): 16 local stdio MCP tools backed by SQLite/FTS5 for Codex, Claude Code, Cursor, and VS Code (`.vscode/mcp.json`).
>
> Highlights in `0.3.0`:
> - 9 read-only Git Intelligence tools (`git_overview`, `git_findings`, `git_explain`, `git_onboarding`, `git_preflight`, `git_diff_preflight`, `git_architecture`, `git_architecture_diff`, `git_dependency_history`) that never trigger silent scans, `git fetch`, or project DB writes.
> - Opt-in TOML Decision Guardrails + SHA-256 decision evidence checks (`needs_review` when cited files change).
> - Strict 1,024–32,768 UTF-8 byte budgets across budgeted tools + isolated `uvx --no-config` launch (`--worktree <path>` mandatory).
>
> Setup in any Git worktree:
> `uv tool install agentmemory-local==0.3.0 && agentmemory setup --client vscode --uvx && agentmemory doctor --mcp --json`
>
> Feedback and live Claude Code / Cursor / VS Code handoff reports welcome: https://github.com/emirhannavdar/AgentMemory

## 5. X / Bluesky (attach `docs/assets/git-intelligence.mp4`)

> Your coding agent suggests adding Redis. Two weeks ago a teammate tried it and reverted it.
>
> AgentMemory v0.3.0 gives Codex, Claude Code, Cursor & VS Code 16 local stdio MCP tools: Git diff preflight, dependency/cycle maps, TOML Decision Guardrails, and SHA-256-verified decisions in one local SQLite DB. MIT, zero cloud/API keys.
>
> `uv tool install agentmemory-local==0.3.0`
> https://github.com/emirhannavdar/AgentMemory

## 6. Dev.to Article Draft (Educational, with AI Disclosure)

- **Title:** Stopping Coding Agents from Reintroducing Reverted Code with Local Git Preflight and SQLite
- **Tags:** `python`, `git`, `mcp`, `opensource`
- *Disclosure: This draft was prepared with AI assistance and verified against AgentMemory v0.3.0's test suite and synthetic Git fixtures.*

> Multi-session coding agents share a predictable blind spot: a fresh session inspects the current tree, proposes a sensible-looking change (like adding Redis caching or pulling a utility across package boundaries), and has no idea the team tried and reverted that exact change two weeks ago.
>
> Static prompt files (`AGENTS.md`) help until files move or manifests change — after that, stale notes stay silently confident.
>
> When designing AgentMemory (`v0.3.0`, MIT, local SQLite/FTS5 + stdio MCP), four engineering rules mattered most:
>
> 1. **Separate Git observations from policy decisions.** A revert commit proves *what* changed, never *why*. Keep raw Git observations read-only and separate from human-confirmed decisions.
> 2. **Verify freshness on read via SHA-256 and Git ancestry.** When a file attached to a saved decision changes, withhold the stale body behind `needs_review` instead of injecting outdated rationale.
> 3. **Never turn incomplete coverage into a clean pass.** Partial scans, truncated imports, or malformed manifests must surface explicit `unknown` ratings across historical risk, architecture cycle analysis, and TOML Decision Guardrails — never false `low` or `pass`.
> 4. **Enforce strict UTF-8 byte budgets for small context windows.** Pack highest-severity signals first (violations, cycles, stale decisions) into 1,024–32,768 bytes and always report exact `omitted` counts.
>
> You can inspect the workflow locally in any disposable Git repository without creating an account or sending code to a memory cloud:
>
> ```sh
> uv tool install agentmemory-local==0.3.0
> agentmemory git scan --limit 200
> agentmemory git preflight --staged
> agentmemory git architecture
> agentmemory dashboard
> ```
>
> Source & open issues: https://github.com/emirhannavdar/AgentMemory

## 7. Upcoming Calendar Milestone

- **2026-12-25 or later (`hesreallyhim/awesome-claude-code`, 60k+ stars):** Repository reaches the 14-day age requirement. Submit manually via their official GitHub web form (their rules forbid CLI-automated submissions).
