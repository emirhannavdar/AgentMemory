# Agent Skills and native project instructions

Accessed **2026-12-11**.

## Portable format

An Agent Skill is a directory containing SKILL.md. YAML frontmatter requires a lowercase, hyphenatable folder-matching name and a description that tells the host when it is relevant. Optional assets, scripts and references live alongside it. Progressive disclosure keeps discovery metadata cheap, loads workflow instructions on activation and reads supporting material only as needed. A portable skill relies on the standard format and minimal Markdown instructions. Host extensions and resource lookup differ.

| Surface | Instructions and native memory | Skills |
| --- | --- | --- |
| Claude Code | CLAUDE.md and scoped rules support repository guidance. Current docs describe version-dependent AGENTS.md support and separate machine-local auto memory. | Project .claude/skills/ and user-level skills. Documented vendor extensions support invocation and dynamic context. |
| Codex | AGENTS.md is layered from global scope and repo root toward the working directory. Host native memories are a separate product surface, with availability and settings depending on the installed surface. | Project .agents/skills/ and documented user scopes. Skill metadata provides discovery, with on-demand body loading. |
| Cursor / Grok Build | The renamed desktop host maintains .cursor/ compatibility and documents rules and skills; native learning/workflows are host features. | Current docs list .cursor/skills/, .agents/skills/ and compatibility reads of some Claude/Codex paths. Confirm paths and invocation on real builds. |

Shared instruction files are useful for stable test commands and conventions. They load as host instructions and have precedence and size behavior. Native memory belongs to each host and may capture or recover context differently. A short curated AGENTS.md handoff provides a useful benchmark baseline.

## MCP and skills

MCP provides callable typed storage and retrieval operations. Skills describe when to use them. A skill does not grant permission, enforce project binding, persist memory by itself, or guarantee the host calls a tool. The Skills over MCP extension is a separate way to discover and retrieve skills from servers. Do not require extension support for use of the core tools.

Propose one opt-in, script-free workflow skill after basic tool interoperability passes. It should ask the agent to recall relevant records, record deliberate decisions and checkpoints, examine review reasons, and leave source checking to the host where necessary. Never place recalled content in system instructions or copy memory into repository instruction files automatically. Use the host's review controls before installing a skill with shell commands, download logic or third-party assets.

## References

[Agent Skills specification](https://agentskills.io/specification) · [Skills over MCP](https://github.com/modelcontextprotocol/ext-skills) · [Claude Code Skills](https://code.claude.com/docs/en/skills) · [Claude Code memory](https://code.claude.com/docs/en/memory) · [Codex Skills](https://developers.openai.com/codex/skills) · [Codex AGENTS.md](https://developers.openai.com/codex/guides/agents-md) · [AGENTS.md](https://agents.md/) · [Grok Build Skills](https://grok.com/help/customization/skills) · [Grok Build announcement](https://grok.com/news/cursor-is-now-grok-build)
