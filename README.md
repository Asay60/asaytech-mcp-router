# ASAYTECH Multi-MCP Router

Offline-first, policy-aware specialist routing and MCP tool planning. Route explicit capability requests to trusted bindings, inspect the decision trace, and test read-only workflows with synthetic local data. No API keys, model, MCP server or internet required.

[🇹🇷 Türkçe](README.tr.md) · [Design and limitations](docs/design.md)

**This is a deterministic planning reference and mock adapter harness, not a live MCP gateway, LLM, agent runtime, approval service or security sandbox.**

## Architecture

```mermaid
flowchart TD
  Q[Natural-language topic] --> S[Specialist suggestion only]
  S --> R[Explicit capability request]
  P[Trusted local policy] --> D[Deterministic planner]
  C[Local MCP-style tool catalog] --> D
  R --> D
  D --> T[Qualified binding + trace]
  D --> X[Denied / Clarify / Approval required]
  T --> M[Read-only synthetic adapter]
  M --> J[JSON results]
```

- Four specialist roles: researcher, repository reviewer, support analyst, operations planner.
- Five capabilities: document search, issue read, support-policy lookup, inventory read, deliberately blocked ticket creation.
- Six synthetic tool descriptors across five server labels. Qualified tool identity plus exact canonical schema and explicit policy are required.
- Fixed provider priority; equal priority requires clarification. Alternative bindings are explicitly allowed, never guessed.
- Read-only hints/description do not authorize actions. Unknown tools and unsupported schemas cannot silently run.
- Plans record status, provider, reason, candidate trace, and a fingerprint without raw argument values; fingerprints are not signatures or approval tokens.
- Mock executor recompiles the plan, preflights all steps, never runs a batch containing blocked actions, and returns only synthetic results.

## Quick start

Python 3.11+, no dependency installation. Run in the project directory.

```sh
python -X utf8 router.py discover
python -X utf8 router.py suggest "search documentation"
python -X utf8 router.py plan examples/read-request.json
python -X utf8 router.py run examples/read-request.json
python -X utf8 router.py plan examples/approval-request.json
python -X utf8 router.py run examples/approval-request.json
python -X utf8 -m unittest discover -s tests -v
```

Read example: four fixture results, exit 0. Approval-required example: zero results, exit 2. Actual local outputs: [read](examples/read-result.json), [blocked](examples/blocked-result.json).

## v0.2 offline demo and JSON audit

```sh
python -X utf8 router.py demo
python -X utf8 router.py audit examples/read-request.json --output read-audit.json
python -X utf8 router.py audit examples/approval-request.json --output blocked-audit.json
```

With the bundled fixtures, `demo` prints both summaries and exits 0 when the read batch returns `completed_mock` and the mixed batch returns `approval_required`. The individual `audit` commands use the same checks as `run` and exit 0 and 2 respectively. Step statuses describe planning. Even the `mock_ready` read in the blocked batch never runs.

Omit `--output` for stdout only. The option also creates a new local UTF-8 JSON file, including for blocked decisions. Use fresh paths on repeat runs. Existing files and invalid input cause exit 2 with `invalid_input` on stderr.

Each summary contains the batch status, any execution failure reason, simulation mode, plan fingerprint (`plan_id`) and ordered step IDs, capabilities, statuses, selected providers (`server::tool` or `null`) and reasons. Audits omit raw arguments, results and candidate traces. Keep identifiers synthetic. Fingerprints can link repeated inputs and cover the request, policy and indexed catalog only. They grant no approval.

## Explicit request and statuses

```json
{
  "steps": [
    {"id": "find", "capability": "docs.search", "arguments": {"query": "delivery"}}
  ]
}
```

The policy maps the request to the researcher role and selects `handbook::search`. `archive::search` is an explicit lower-priority fallback, not an arbitrary tool with a similar name.

| Status | Meaning |
|---|---|
| suggested | Role suggestion, not authorization |
| ambiguous / unmatched | No unique role suggestion |
| mock_ready | All steps pass mock-read planning |
| needs_clarification | Equal-priority eligible providers |
| approval_required | External action; no approval or execution here |
| denied / invalid_input | Policy, schema, adapter or input failed |
| completed_mock | Read-only fixture execution completed |

Exit code 0 = successful discovery, suggestion, mock-ready plan or completed mock run. Exit 2 = blocked, unavailable, or invalid.

## Customize a local exercise

1. Inspect [policy.json](fixtures/policy.json), including roles, capability effects, schemas, qualified bindings and priorities (lower wins).
2. Prepare a local catalog, flat array of `server`, `name`, `inputSchema`. This is manually prepared MCP-style data, not live discovery. Descriptions and annotations are ignored as permissions.
3. Explicit capability IDs only: run `python router.py --policy POLICY --catalog CATALOG plan REQUEST`. Review each trace. Global options precede the command.
4. Mock execution only supports the bundled local adapter functions. For a different synthetic fixture, use `run REQUEST --dataset PATH`.
5. Reuse the [agent skill](skills/asaytech-mcp-router/SKILL.md) as planning guidance in Hermes/Codex; it does not install or connect any tools.

Supported schema subset: flat object, required fields, no extra properties, bounded strings/integers and booleans. Unsupported shapes fail validation or are ineligible.

## Limitations

Local policy and fixture files are trusted configuration; this is not a security boundary for arbitrary processes. No real MCP processes, networking, model calls, authentication, credentials or external writes. Only `audit --output` creates a local report. Tool annotations are not proof of a safe action. No approval issuer or override option exists. External actions are always blocked. The CLI reads operator-specified local files; never provide credentials or personal records. SHA-256 fingerprints detect changed inputs, not identities, permission or confidentiality. Mock results do not prove live connectivity.

## Attribution and license

Independent ASAYTECH implementation inspired by [Awesome LLM Apps / Multi-MCP Agent Router](https://github.com/Shubhamsaboo/awesome-llm-apps/tree/4e7cb56c5d241f000c744a4cbb7246666c8b5f09/mcp_ai_agents/multi_mcp_agent_router), commit `4e7cb56c5d241f000c744a4cbb7246666c8b5f09`. Upstream demonstrates specialist selection and limited MCP servers and credits cadre-ai/Agent Forge. No upstream application code/dependencies copied; our planner, manifests, checks, synthetic adapters, tests and bilingual docs are new. [NOTICE](NOTICE), [Apache-2.0 LICENSE](LICENSE). No upstream endorsement implied.
