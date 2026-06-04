# Migration Notes

## v0.5 and earlier

Earlier internal versions used an in-memory ledger. Those sessions are not automatically migrated into v1.0.

If you have been using an earlier version, your commitment history existed only for the lifetime of the Python process. Once the server stopped, that history was lost. This is expected behavior for pre-v0.9 internal builds.

## v1.0

v1.0 introduces a SQLite-backed persistent ledger (`commitment_store.py`). New sessions are written to `commitments.db` in the working directory unless configured otherwise.

Key changes:

| Behavior | v0.5 | v1.0 |
|---|---|---|
| Ledger storage | In-memory list | SQLite database |
| Session lifetime | Process lifetime | Survives restart |
| Reset behavior | Clears all history | Creates new session, prior history preserved |
| Export format | Text-only audit card | JSONL export per session |
| Multiple sessions | Not supported | Supported via session endpoints |

## Existing JSONL traces

If you have old JSONL traces from earlier versions, keep them as archival evidence. They are not automatically imported into the SQLite ledger in v1.0.

Future versions may add an importer, but v1.0 intentionally starts clean to avoid silently converting experimental traces into audit records.

## What stays the same

The following are unchanged from v0.5 through v1.0:

- S2PI scoring formula (ADQ / ARS)
- S2PI risk bands (low < 0.8, moderate 0.8-1.5, high >= 1.5)
- Schema validation logic
- Reconciliation architecture (post-hoc audit)
- Evidence hook structure
- Adapter interface

## Recommended migration path

```
1. Install v1.0 fresh
2. Start server
3. Begin new sessions
4. Old traces remain available as JSONL files
5. No automatic migration needed
```
