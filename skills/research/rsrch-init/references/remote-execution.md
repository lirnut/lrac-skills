# Remote execution and sync protocol

This is a workflow specification, not an installed launcher or synchronization
service. Read the active `remote`, `execution`, `llm`, and `sync` groups in root
`RSRCH.yaml`; ask only about missing information needed for the intended operation.

## Authority and approval

- Keep editing and central `.records/` on the primary project checkout. The remote
  host is an execution node, not a second notebook or a bidirectional code editor.
- Use existing SSH aliases and normal host-key verification. Never disable host
  checks, embed passwords/keys in configuration, enable credential forwarding
  implicitly, or put secrets in commands/logs/payloads.
- Approve the host, dedicated remote root, resource request, data transfer, environment,
  and costs before use. Compute permission does not authorize sensitive data export,
  model downloads, environment installation, `sudo`, or cloud instance purchases.

## Code, data, environment and results

| Content | Protocol |
|---|---|
| Code | Export an approved fixed Git commit, filter an explicit payload, transfer over SSH; Git hosting and a full remote clone are not required |
| Data | Reuse a verified remote version or use approved `sync.data_upload` entries, e.g. rsync over SSH; keep separate from run code |
| Environment | Reuse an inspected environment or approved lockfile/container, record interpreter/framework/CUDA versions; do not copy a virtualenv wholesale |
| Results | Pull only `sync.result_download.include`, normally logs/metrics/figures, from that run's output; checkpoints are opt-in |
| Research records | Never mirror `.records/` to/from the execution node; reconcile evidence locally using the record tool |

Commit code before `rsrch-tree run-start`; never commit on the human-controlled
primary branch or stage user changes implicitly. Stop if the intended source is
uncommitted. Inspect Git LFS, submodules, ignored dependencies, generated files,
and assets separately: a Git commit or archive does not prove these are included.
Being tracked by Git is not evidence that a secret or private dataset is safe to send.

Use unique `<remote.project_root>/runs/<run-id>/` directories with separate
`code/`, `config/`, `logs/`, `outputs/`, and `run.json`. Transfer into a temporary
staging directory, verify the payload manifest, and publish ready status only when
complete. Never launch a partially transferred snapshot or overwrite an existing
unknown run directory. Treat finalized run code as immutable.

Do not send `.git/`, `.wt/`, `.records/`, credential files, environments, or the
entire project by default. Check path containment and symlink targets on both
ends before transfer; lexical YAML validation is not a filesystem sandbox. Do not
use `rsync --delete` by default, follow escaping links, interpolate raw YAML strings
into shell commands, or silently overwrite conflicting files. A setting allowing
deletion is not permission to clean unrelated or unknown directories.

For datasets, record version/manifest and a stated integrity check. Large full-file
hashes are expensive; do not claim end-to-end hash verification if only sizes or a
subset were checked. Separate sensitive-data approval from compute approval.

Before fetching outputs, inspect expected size and local free space. Keep large
checkpoints remote unless requested, and record durable remote references instead.
Verify the final transfer before reporting collection complete.

## Launch, evidence and recovery

1. Verify approved resources, aggregate concurrent usage and fixed source revision.
2. Freeze the effective configuration and hash; prepare code/data/environment.
3. Deploy and verify an independent run directory.
4. Register the run centrally, then launch the approved command, preserving the
   submitted identity and external job identifier.
5. Retrieve status/logs only as needed, using available completion notifications
   rather than busy model-driven polling.
6. Confirm actual termination, retrieve approved outputs, finish the run registration,
   and write evidence/analysis to its existing `exprep`.

For a normal SSH server, use a durable launcher with a wrapper that captures start,
host, working directory, argument vector, process/session identity, logs, exit code,
and end time. `tmux` keeps a session alive through disconnects but enforces neither
quotas nor wall time. Prefer an existing Slurm scheduler on a cluster: submit CPU,
RAM, GPU and time requests there, save the returned job ID, and never train on a
login node. Only cancel a job whose ownership and identity have been verified.

Keep a `run.json` evidence file with run ID, code commit and payload hash, effective
configuration/hash, data/environment versions, exact command, requested resources,
host/job ID, timestamps, exit status, actual measurements, and artifact paths.
Do not confuse registration with execution, process success with scientific support,
or configured limits with measured usage.

An SSH disconnect or lost submission response leaves status **unknown**. Reconcile
the existing run ID/job before any retry; do not launch a duplicate or release its
resource slot merely because a connection failed. Retrying result transfer must
not rerun the experiment. Failed experiments/retries consume the approved budget;
retain negative results and logs. Do not clean a workspace or remote directory
while task termination or artifact preservation is uncertain.
