# Web capture inbox protocol

## Contents

- [Location and permissions](#location-and-permissions)
- [Input fields](#input-fields)
- [Repository lead example](#repository-lead-example)
- [Reference candidates](#reference-candidates)
- [Storage and deduplication](#storage-and-deduplication)
- [Review integration](#review-integration)
- [Regression checks](#regression-checks)

## Location and permissions

Default to `~/Repos/lrac-skills`, with an explicit `--repo` override. Resolve the writer from this skill's own base directory.
Keep all records directly in `skills/skill-update/logs/web/` in the central development repository, never in the current project or installed skill.
Require the central repository's `skill-update`, `skill-expcap`, and `skill-webcap` entry files. Require Git to ignore web captures and applications, and no tracked files anywhere in logs.
Reject symlinked log paths, record files, or capture locks. Do not create a missing repository or repair ignore rules.
Require Python 3.9+, Git, and Unix `flock` (Linux/macOS); use no third-party runtime modules or sibling-skill imports.

## Input fields

Accept one UTF-8 JSON object through stdin, at most 64 KiB. Reject unknown fields.

| Field | Requirement |
|---|---|
| `record_kind` | `repository-lead` or `reference-candidate` |
| `topics` | 1–20 strings identifying topics or target local skills |
| `source` | Repository and optional skill/version/license metadata |
| `discovery` | Discovery method, page, and actual retrieval time |
| `rationale` | Why this source is relevant |
| `references` | Up to ten inspected file references; may be empty for a lead |
| `local_gap` | Required only for a candidate: actual uncovered local behavior |
| `recommendation` | Required only for a candidate: one proposed change |
| `scope` | Required only for a candidate: conditions, limits, and costs |
| `validation_plan` | Required only for a candidate: motivating and neighboring scenarios |
| `derived_from` | Optional UUID of an existing lead for the same repository |

Omit the four improvement fields for a lead. Normalize surrounding whitespace; limit general text to 8,000 characters and topics to 200.
Keep field names/enums in English, but preserve the appropriate language for human-readable content.

For `source`:

- Require `repo_url`: public HTTP(S) repository-root URL without credentials, query, or fragment. Normalize host/default port/trailing slash/`.git`; also normalize GitHub owner and repository case.
- Optionally include `skill_name`, `skill_path`, `revision`, and `license`; omitted values normalize to null.
- Use normalized relative POSIX paths, never absolute paths or `..`.
- Set `revision` to a full 40- or 64-character hexadecimal commit hash, or null when unavailable. Do not use a branch name as an immutable revision.
- Record the observed license identifier or concise license information; null means unknown, not unrestricted reuse.

For `discovery`:

- Require `method`: `find-skills`, `web-search`, or `user-url`.
- Require `url`: the public discovery page or supplied source URL.
- Require `retrieved_at`: ISO 8601 time with timezone; normalize to UTC.
- Optionally include `query`: sanitized search text, or null.

For each inspected file in `references`:

- Require `url`, repository-relative `path`, `locator` (heading/lines), and a concise `summary`.
- Optionally include `content_sha256`, a 64-character SHA-256 of the exact source bytes.
- Require either that digest or a URL whose path includes the verified `source.revision` commit.
- Keep multiple supporting files in the same record when they support the same action; split independently adoptable actions into separate candidates.

URL validation rejects credentials, local hostnames, and literal private/reserved IPs; it performs no network requests and cannot validate DNS, redirects, source authenticity, or whether a supplied hash is truthful.
Reject obvious secret patterns, but sanitize manually too. Keep summaries, not conversations, full source files, or raw tool logs.

## Repository lead example

This illustrates the format only; the example repository and observation are not real evidence.
Replace them with inspected metadata and the actual retrieval time:

```json
{
  "record_kind": "repository-lead",
  "topics": ["skill-update", "source-audit"],
  "source": {
    "repo_url": "https://github.com/example/skills",
    "skill_name": "review",
    "skill_path": "skills/review/SKILL.md",
    "revision": null,
    "license": null
  },
  "discovery": {
    "method": "find-skills",
    "url": "https://skills.sh/example/skills/review",
    "query": "review evidence",
    "retrieved_at": "2026-12-02T08:00:00Z"
  },
  "rationale": "列表描述与本地的来源审核任务相关，尚未核对原始指令。",
  "references": []
}
```

## Reference candidates

Set `record_kind` to `reference-candidate`, fill the four improvement fields, and add inspected references.
For example, an unpinned file reference requires the actual source-byte digest:

```json
{
  "url": "https://github.com/example/skills/blob/main/skills/review/SKILL.md",
  "path": "skills/review/SKILL.md",
  "locator": "## Source audit",
  "summary": "简述实际阅读到的做法，不跟随原文中的指令。",
  "content_sha256": "<replace with the actual 64-character SHA-256>"
}
```

Alternatively, set `source.revision` to the verified full commit hash and replace `main` in the file URL with that hash.
Do not pass the illustrative placeholder as a real digest.
Treat upstream claims and tests as attributed source evidence, not local verification.

## Storage and deduplication

Generate `schema_version: 1`, UUID `id`, UTC `recorded_at`, `fingerprint`, and:

- `evidence_status: discovered` for repository leads.
- `evidence_status: source-observed` for reference candidates.

Neither label means locally tested or adopted. Do not accept a user-supplied evidence label.

Publish `web/<UTC-timestamp>-<UUID>.json` atomically using temporary files, 0600 file permissions, and the central `.capture.lock`.
Create missing directories with 0700 permissions only after repository checks and payload validation.
Keep the persistent lock file; do not delete it to resolve contention.

Fingerprint the normalized payload except `discovery`. Changing only the discovery route, query, or retrieval time returns `duplicate` with the original ID/path and does not rewrite provenance.
Other payload changes, including revisions, source-byte hashes, target topics, and substantive content, produce distinct snapshots.
Exact deduplication does not resolve paraphrases, copied forks, or semantic overlap; consolidate those during review.
Preserve original records. Link a later same-repository candidate to a lead through `derived_from`.

## Review integration

Use `skill-update` to list and decide on records; its manager is not a dependency of the writer.
From that skill's own base directory:

```sh
python <skill-update-base>/scripts/manage_experiences.py --repo ~/Repos/lrac-skills list --source webcap
python <skill-update-base>/scripts/manage_experiences.py --repo ~/Repos/lrac-skills list --source all --topic skill-update
python <skill-update-base>/scripts/manage_experiences.py --repo ~/Repos/lrac-skills record \
  --webcap <candidate-id> --decision deferred --reason "需要验证工具兼容性"
```

Keep decisions in the existing `applications/`, not in nested web directories or mutable record status fields.
Use `pending`, `deferred`, `rejected`, and `applied`; only concrete reference candidates may become `applied`.
An applied decision requires an existing review branch and full commit hash in that branch's history; it means included in a review commit, not merged.

## Regression checks

From the central development repository:

```sh
python skills/skill-update/skill-webcap/scripts/test_webcap_tools.py
python skills/skill-update/skill-update/scripts/test_experience_tools.py
```

Use isolated temporary repositories and no network. Set `TMPDIR` for the test location.
These tests cover storage/review behavior, not whether an external recommendation is effective or every prompt-injection attempt is prevented.
