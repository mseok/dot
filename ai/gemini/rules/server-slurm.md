---
trigger: model_decision
description: SSH remote server execution (messi), login/controller node scan limits, compute allocations, and Slurm job submission, monitoring, and cancellation rules. Activate before running ssh, scp, rsync, sbatch, srun, squeue, sacct, or scancel.
---

# Server and Slurm Execution Rules

- Read the target host's `~/.codex/host-context.md` before the first heavy command there; its site norms override defaults. Missing facts require a narrow bounded check or one question, never a cluster-wide audit. On this Mac mini, sandboxed SSH to `messi` uses `ssh -o BatchMode=yes -o ConnectTimeout=10 -o ControlMaster=no -o ControlPath=none -o ClearAllForwardings=yes messi ...` (or escalate if sandboxed socket creation is denied).
- Minimize CPU, GPU, memory and shared-storage load on controller and login hosts: run only short, bounded metadata reads (`find` with `-maxdepth 2` or less on narrow paths). Never scan `/` or shared mounts (`find /`, recursive `grep`/`rg`, `du`, `ls -R`, `tree` without `-L <=2`) or extract archives (`tar -x`, `unzip`, `gunzip` without `-c`) on a login node (`agy-agent-guard` enforces `login-scan`). Use manifests and explicit paths, widening only when narrow lookup fails.
- Heavy computation, data preprocessing and archive extraction go to a compute allocation. Direct compute-node work requires user or site authorization and allocation evidence; ask inline once before submitting a small data-collection job needed for a requested analysis. Note from `messi` host-context: when a CPU partition rejects `--mem`, cap memory inside the job script with `ulimit -v`.
- Scheduler jobs (`sbatch`, `srun`, install/download/probe jobs, array jobs):
  - Poll via a lightweight background watcher, `schedule` timer, or `~/dot/bin/agent-detach`, never manual busy-loops, and notify only on state change. Retain job IDs; a command timeout never authorizes a duplicate submission.
  - Before reporting a job array or campaign as progressing, open at least one completed task's output artifact (`verification-before-completion`).
  - Cancelling (`scancel`) or replacing a running job, or touching any job not submitted in this task, requires explicit user approval naming that exact job ID.
