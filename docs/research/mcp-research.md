# Model Context Protocol research

Accessed **2026-12-11**. AgentMemory integration proposals live in [Integration design](../architecture/integration-design.md).

## Architecture and primitives

A host such as Claude Code runs the conversation, permissions and model interface. It manages a client for each connected server. The server exposes typed capabilities. MCP messages use JSON-RPC 2.0, with request IDs, responses and notifications. Tools are callable operations with JSON Schema arguments and optional structured outputs. Resources are URI-addressed data for a client to read. Prompts provide reusable request templates the client may let the user select. Host surfaces vary, so basic tool calls should carry the full MVP workflow.

## Transport and compatibility

| Mechanism | Behavior | Trade-off |
| --- | --- | --- |
| stdio | Client launches a local subprocess. Protocol JSON messages travel over stdin/stdout. Diagnostics use stderr. | Simple process and OS-user boundary with no listening socket. Each host may launch its own server, requiring concurrency-safe storage. |
| Streamable HTTP | A request targets an HTTP endpoint, with JSON or request-scoped SSE response depending on protocol and operation. | Useful for remote access and shared infrastructure, with origin, authentication and deployment work. Deferred for the local MVP. |
| Older standalone SSE transport | Earlier MCP deployments may use a separate HTTP/SSE pattern. | Compatibility consideration for existing installations only. |

The current specification observed was **2026-07-28**. It describes stateless request envelopes carrying version and capabilities, and server discovery. Earlier revisions use connection initialization, negotiated capabilities, then normal traffic. Follow the published stdio compatibility binding rather than hand-coding the negotiation. The official Python SDK has a stable v2 release line. Record exact SDK and host versions, test legacy and current negotiation paths as supported by the actual Python entry point, and pin the tested release. [MCP specification](https://modelcontextprotocol.io/specification/2026-07-28) · [Transports](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports) · [Versioning](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning) · [Python SDK](https://github.com/modelcontextprotocol/python-sdk)

## Host integration and portability

| Host | Documented local path | Project proposal |
| --- | --- | --- |
| Claude Code | Local stdio command registration and project/local scope options. | Start with an explicit project root argument. Test configuration trust, tool listing and a real store/read round trip. |
| Codex | CLI registration and MCP server tables in configuration, with command and argument arrays. | Prefer project scope and check that a fresh Codex process sees exactly the SQLite project Claude used. |
| Cursor / Grok Build | The Cursor product was renamed Grok Build on 2026-11-30. The successor docs describe stdio and compatibility with existing desktop MCP JSON and terminal settings. | Defer declared support until testing a named build and surface. Record old Cursor builds separately if tested. |

Use explicit executable paths or a verified environment, discrete args, paths with whitespace, UTF-8 and no shell interpolation. Test Windows, Linux and macOS. Preserve existing user settings. For two processes use bounded write transactions in SQLite, version checks on edits and deduplicated retried writes. No global app daemon is required. [Claude Code MCP](https://code.claude.com/docs/en/mcp) · [Codex MCP](https://learn.chatgpt.com/docs/extend/mcp?surface=cli) · [Grok Build MCP](https://docs.grok.com/build/agents-window/mcp) · [Rename announcement](https://grok.com/news/cursor-is-now-grok-build)

## Security and proposal

Run under the user's identity with explicit project binding and least functionality. Trust the configured executable and validated root. Treat tool arguments, repository paths and tool results as untrusted data. SDK annotations are hints to hosts; the server enforces its own constraints. Use scope-aware storage, output caps, redacted errors and no default network calls or write hooks. Streamable HTTP would require a separate security review for origins, endpoints, transport security, authentication, authorization and local exposure. Start with stdio tools, no custom protocol or optional features required for the happy path. [MCP security guidance](https://modelcontextprotocol.io/specification/2026-07-28/basic/security_best_practices) · [Security model](../architecture/security-model.md)
