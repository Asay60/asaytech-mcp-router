# Design and threat model

This Python standard-library prototype checks specialist planning before connecting real systems. Explicit requests, trusted allowlist and manually prepared catalog are validated; only mapped read-only local fixture functions are used. Requests do not select commands, URLs, executables, server endpoints or credentials.

## Decisions

1. Role recommendation and authorization are separate; keyword suggestions never grant access.
2. Qualified identity is server + tool. Duplicate qualified names reject the catalog.
3. Policy defines effects and binding. Tool descriptions and annotations are ignored as permission.
4. Canonical schema equality and bounded flat objects only; unsupported validator semantics cannot silently pass.
5. Recompile and preflight all steps; only known read adapters. Outputs are collected and returned only if all succeed.
6. SHA-256 fingerprints indicate changed inputs; they are not approval, identity or confidentiality.

| Concern | Mitigation in harness | Not solved |
|---|---|---|
| Unexpected tools / same names | qualified identities, allowlist, reject duplicates | live server authenticity |
| Changed schema | exact match, explicit alternatives | full JSON Schema |
| Injection in metadata | descriptions ignored | model reading tool output |
| Accidental writes | blocked external actions, fixed read adapter map | actual MCP tool effects |
| Overbroad args | field/type/bounds validation | confidential text |
| Stale plan | recompile | signed approvals, concurrent remote state |
| Malformed JSON | size limit, reject duplicate keys and NaN | untrusted process isolation |
| Policy tampering | trusted local config | authentication/signed policies |

Production evolution (not implemented): authenticated MCP server identities, verified live pagination and schema, isolated network/process permissions, credential safeguards, record/recipient checks, real approvals tied to arguments, authorization revalidation, redacted audit, idempotent retries, security and integration tests. Never turn this into an arbitrary command runner by swapping mock functions.

## Verification

Unittest and CLI examples cover deterministic matching, ambiguity, missing/unsupported/duplicate tools, strict schema and arguments, malicious annotations, blocked writes, whole-batch preflight, missing data and restricted plan output.
