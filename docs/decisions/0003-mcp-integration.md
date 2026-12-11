# MCP stdio for agent integration

**Status: Proposed**  
**Date: 2026-12-11**

## Context

The product needs one shared contract across two host applications.

## Decision drivers

Portable local integration, narrow tool surface, scoped security.

## Considered alternatives

- MCP stdio works with host-spawned local processes and typed tools, with host-specific configuration and protocol compatibility work.
- REST gives general HTTP interoperability, with authentication, transport and listening-process work.
- Direct SDK works for embedding into trusted code, but each host must support or wrap it.
- Agent-specific hooks can automate capture, at the cost of provider changes and additional permissions.

## Proposed decision

Use official Python MCP SDK with stdio only for MVP. Start with five tools and CLI admin.

## Positive consequences

One shared service contract and no port.

## Negative consequences

Host process and version differences need testing.

## Risks

Unsupported negotiation or unsafe ambient scope. Avoid approving a version before smoke tests.

## Validation criteria

Run tool listing and cross-agent checkpoint on pinned host versions, then a two-process test.

## References

Accessed or reviewed 2026-12-11. [MCP research](../research/mcp-research.md) · [Integration design](../architecture/integration-design.md)
