# Roadmap

Planning baseline 2026-12-11. Delivery and performance targets are proposals. The core has a zero mandatory infrastructure budget.

## Phase 0 — Research and Design

- **Objective:** Select a problem and design the minimum approach that can test it.
- **Deliverables:** Competitor and market matrix, name screening, standards research, benchmark protocol, architecture, ADRs and a scoped MVP.
- **Dependencies:** Public sources, developer maintainer feedback and access to selected host versions for later comparisons.
- **Acceptance:** All documents linked and internally consistent; product hypotheses, evidence limits and open decisions visible.
- **Risks:** Existing tools cover the proposed workflow, or sampled issues overstate demand.
- **Checklist:** [x] Source and design documentation prepared. [ ] Maintainer decision. [ ] Live competitor fixture and product positioning validation.

## Phase 1 — Memory Core

- **Objective:** Deliver a reliable local CLI for one developer.
- **Deliverables:** uv/Python packaging, scoped SQLite and FTS5, CRUD, revision CAS, bounded evidence checks, secret controls and test fixtures.
- **Dependencies:** Approval of Phase 0 and relevant ADRs, FTS5 on distributions and named Python/Git baselines.
- **Acceptance:** One CLI writes, reads and updates fixture decisions with correct eligibility. Two processes preserve data under retries and contention. Recovery and deletion verified.
- **Risks:** Path binding, permissions, FTS tokenization and SQLite busy behavior.
- **Checklist:** [ ] Scaffold and schema. [ ] Implement scoped CLI. [ ] Test Windows/Linux/macOS. [ ] Verify backup and purge.

## Phase 2 — Agent Integration

- **Objective:** Demonstrate cross-agent handoff from two fresh sessions.
- **Deliverables:** Five stdio tools, versioned schemas, manual host configuration, local smoke tests, checkpoint/resume and optional skill trial.
- **Dependencies:** Phase 1, supported SDK and real Claude Code/Codex builds.
- **Acceptance:** A receiving host resumes the correct checkpoint with withheld stale decisions explained, under budget and without project leaks.
- **Risks:** Host versions, plugin settings, startup failures and low voluntary checkpoint use.
- **Checklist:** [ ] SDK compatibility. [ ] Live host handoff. [ ] A/B compare against a manual note. [ ] Publish configuration and diagnostics drafts.

## Phase 3 — Intelligent and Reliable Memory

- **Objective:** Improve retrieval and review with measured evidence.
- **Deliverables:** Cross-lineage conflict review, better ranking and deduplication. Optional local hybrid search spike using sqlite-vec and a CPU-compatible model.
- **Dependencies:** Benchmark fixture, representative queries and evidence quality labels.
- **Acceptance:** Review actions remain deterministic, no degradation of isolation or eligibility, measured value before committing a model dependency.
- **Risks:** False conflicts, reindex cost, cross-platform model packaging and budget growth.
- **Checklist:** [ ] Prioritize measured misses. [ ] Compare lexical/hybrid. [ ] Stabilize conflict review and archive behavior. [ ] Document decisions.

## Phase 4 — Open Source Release

- **Objective:** Release a documented and supportable package under the repository's MIT license.
- **Deliverables:** Confirmed package name, English README and CONTRIBUTING, PyPI/GitHub distribution, demo GIF/video, CI, security and release checklist.
- **Dependencies:** Supported host matrix, fixture evidence, maintainer-approved name and authenticated release path.
- **Acceptance:** Clean installation from declared channels, three-platform checks, public reproduction steps, privacy notes and verified clean release artifacts.
- **Risks:** Naming conflicts, packaging errors, accidental sensitive example data, unsupported performance claims.
- **Checklist:** [ ] Approve public positioning. [ ] Verify publishing names. [ ] Validate artifacts and docs. [ ] Publish only with maintainer authorization.

## Phase 5 — Ecosystem and Growth

- **Objective:** Increase successful use and meaningful contributions with an affordable maintenance surface.
- **Deliverables:** Validate Cursor/Grok Build and other client versions, compatibility guides, contributor fixtures and published token/latency results. Evaluate local dashboard and extension API on demand.
- **Dependencies:** Usage feedback, confirmed privacy boundaries and ownership capacity.
- **Acceptance:** Additional hosts pass the same tool and scope cases. New capabilities have measured demand and documentation owners.
- **Risks:** Adapter churn, maintainer workload and broader capture/exposure.
- **Checklist:** [ ] Interview adopters. [ ] Validate additional clients. [ ] Publish benchmarks. [ ] Prioritize any dashboard or plugin proposal using evidence.
