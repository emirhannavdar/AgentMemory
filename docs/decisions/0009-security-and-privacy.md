# Explicit capture and local trust boundaries

**Status: Proposed**  
**Date: 2026-12-11**

## Context

Memory can contain proprietary context, secrets and historical text that looks like instructions.

## Decision drivers

Data minimization, safe scope, deletion, operational usability.

## Considered alternatives

- Automatic transcript ingestion maximizes recall, with greater permission and privacy burden.
- Explicit capture lowers exposure and audit cost, with greater user/agent effort.
- Mandatory database encryption mitigates some at-rest exposure, with key management and limited help against same-user tools.

## Proposed decision

Default to explicit capture, secret rejection before DB and index, owner-level protection, no listener, no deletion tools in initial MCP and no authorization from recalled text.

## Positive consequences

Smaller data surface and understandable actions.

## Negative consequences

Incomplete filtering and different OS permission behavior. Some useful context will be missed.

## Risks

Same-user compromise, indirect prompt injection, misconfigured host and physical remnants.

## Validation criteria

Verify no cross-project leakage, synthetic secrets rejected before persistence, safe paths, sanitized logs and safe recovery.

## References

Accessed or reviewed 2026-12-11. [Security model](../architecture/security-model.md) · [MCP security](https://modelcontextprotocol.io/specification/2026-07-28/basic/security_best_practices)
