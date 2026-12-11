# Python for the initial core

**Status: Proposed**  
**Date: 2026-12-11**

## Context

The candidate stack includes Python 3.12+, uv, SQLite and the MCP Python SDK.

## Decision drivers

Rapid testing, Windows/Linux/macOS availability, package friction, useful ecosystem.

## Considered alternatives

- Python offers stdlib SQLite, test tooling and an official MCP SDK. Interpreter setup and process startup can cost time.
- Go ships a single executable and offers concurrent processing. SQLite/FTS build and MCP version choices must be proven.
- Rust offers native distribution and memory safety. It increases initial type/build and contributor overhead.
- TypeScript matches multiple agent ecosystems and npm onboarding. Node version, SQLite adapter and Windows spawn behavior still matter.

## Proposed decision

Use Python 3.12 minimum, uv, SQLite stdlib, pytest, Typer, and Pydantic at ingress. Add the official SDK in Phase 2 and GitHub Actions for multi-OS validation.

## Positive consequences

Rapid typed prototyping with a small dependency footprint.

## Negative consequences

Requires a supported Python environment and dependency locking.

## Risks

Startup, platform FTS coverage and packaging assumptions may fail.

## Validation criteria

Measure clean install and cold startup. Validate FTS5 on three OSes. Reconsider Go if native packaging is a measured barrier.

## References

Accessed or reviewed 2026-12-11. [System design](../architecture/system-design.md) · [Python 3.12 release schedule](https://peps.python.org/pep-0693/)
