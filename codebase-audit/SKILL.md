---
name: codebase-audit
description: Run a rigorous multi-agent audit of a codebase through one of eleven lenses, where every candidate finding is adversarially verified by three independent reviewers before it reaches the report. The lenses are security, bugs, durability, failure, scale, buffering, operability, cost, change-cost, product, and ux-ui. Use when the user says "run an audit", "audit this codebase", "security audit", "bug audit", "find bugs", "check for vulnerabilities", "pen test", "data loss audit", "can we lose data", "failure audit", "resilience audit", "what happens if the database goes down", "scale audit", "will this survive traffic", "audit for N+1", "performance audit", "why is the app slow", "bundle size", "operability audit", "observability audit", "monitoring", "would we know if the site broke", "cost audit", "what is this costing me", "tech debt audit", "maintainability audit", "find dead code", "what should we clean up", "product audit", "what should I delete", "what features are unused", "UX audit", "UI audit", "accessibility audit", "WCAG", "review the design", or otherwise asks for a systematic sweep of a codebase for defects, risk, waste or usability problems.
---

# Codebase audit

Eleven lenses over one method. Each lens asks a different question, and the answers do not
overlap, which is the point: an audit that tries to find everything finds nothing in particular
and cannot be verified.

The method is the valuable part. Finders are told their default posture is doubt, every candidate
faces three independent reviewers on a two of three refutation rule, and nothing reaches the
report without an exact `file:line` and real quoted code. That machinery exists because sweeps
without it reliably produce reports where a meaningful fraction of the findings turn out to be
already fixed, already handled by a library, or a misreading. Each wrong finding costs the reader
an afternoon and a little of their trust, which is why this method prefers few true findings to
many plausible ones.

## The eleven lenses

| Lens | The question it asks | ID prefix |
|---|---|---|
| `security` | Who can abuse this? | `SEC` |
| `bug` | What is simply wrong? | `BUG` |
| `durability` | What does this lose, and never mention? | `DUR` |
| `failure` | What happens when something it depends on is down? | `FAIL` |
| `scale` | What is correct once, and wrong a thousand times? | `SCL` |
| `buffering` | What makes the user wait? | `BUF` |
| `operability` | When this breaks at 3am, who finds out? | `OPS` |
| `cost` | What am I paying for while nobody is using it? | `COST` |
| `change-cost` | What will be dangerous to touch in six months? | `CHG` |
| `product` | What is here that nobody uses? | `PROD` |
| `ux-ui` | What is correct, and still fails the person using it? | `UX` |

Dimension counts, which `scripts/plan.py` needs as its `--dimensions` argument:

| security | bug | durability | failure | scale | buffering | operability | cost | change-cost | product | ux-ui |
|---|---|---|---|---|---|---|---|---|---|---|
| 12 | 14 | 14 | 15 | 14 | 12 | 14 | 12 | 14 | 11 | 8 |

The full dimension list for each is in `references/LENSES.md`. The boundaries between them are in
that file too, and they matter: most bad findings in this family are findings filed under the
wrong lens, where the verification panel is not tuned to catch them.

## How to invoke

- `codebase-audit <lens>` runs one lens. This is the normal case.
- `codebase-audit all` runs every lens in sequence. It is very large. Confirm before starting.
- `codebase-audit` with no argument prints the table above and asks which lens. If the session is
  unattended and no lens was given, run `bug` and say so at the top of the report, because it is
  the lens whose findings are actionable without any outside information.

A user who names a symptom rather than a lens should be routed, not interrogated. "The site feels
slow" is `buffering` if they mean the browser and `scale` if they mean under load; ask which, once.

## Steps

**1. Establish the target and the ground truth.**

Find the repository root. If the code is on the user's machine rather than in this workspace, copy
it in as a single archive rather than file by file, because per-file snapshots go stale and most
bridges cap the number of files per transfer. Exclude `node_modules`, build output, lockfiles and
any generated directory, then state every exclusion in the scope file so the omission does not
read as coverage.

If the code cannot be reached at all, STOP and say so plainly. Do not produce an audit from
memory. A fabricated audit is worse than no audit, because it gets believed.

**2. Read `references/METHOD.md` in full.** It carries the corpus rules, the agent budget
arithmetic, the verification panel, the severity rubric, the output format and the degraded modes.
It is the source of truth for everything that is not lens specific.

**3. Read your lens in `references/LENSES.md`.** Read only your lens plus the boundaries section.
Reading all eleven wastes context and blurs the lens you are running.

**4. Establish the baseline and pick the mode.** Look for a previous audit directory for this lens
(`<LENS>_AUDIT_*`). If one exists, read its findings file for the highest existing finding number
so numbering continues, and read its "known and accepted" list so nothing is re-reported as new.
Then choose delta mode (scope to what changed since the baseline, plus any pass the lens marks
mandatory) or full mode. Go full when roughly 200 or more files changed, when a subsystem was
rewritten, when the last full sweep was over six months ago, or when the user asks for fresh eyes.
No previous directory means full mode.

**5. Gather what the repository cannot tell you.** Several lenses need a fact that does not exist
in source: bills, row counts, build output, whether an alert is actually received. `references/LENSES.md`
names the prerequisite per lens. Ask for it **once**, in a single message, then proceed on the
degraded path described in `METHOD.md` rather than waiting. Never block a run on an answer.

**6. Run the audit.** Compute the agent budget with `scripts/plan.py`, then run the fan out
described in `METHOD.md`. Log the start of every phase so a long run is visibly progressing rather
than apparently hung.

**7. Deliver.** Write `<LENS>_AUDIT_<YYYY-MM-DD>/` containing `AUDIT.md`, `findings.jsonl` and
`SCOPE.md`, in the format `METHOD.md` specifies. Send the files to the user, and if they came from
the user's own machine, write them back there too. A file that is not delivered never reaches
anybody. Then post a short summary: counts by severity, how many candidates were refuted during
verification, any regressions against prior finding IDs, and the ranked "fix these first" list
ordered by damage undone per hour of work.

**8. Update the lens runbook.** Write or refresh `<LENS>_AUDIT_RUNBOOK.md` next to the audit
directory with the reusable artifact for that lens, the dimensions as actually executed, the
baseline, the accepted-by-decision list, and everything the run could not reach. Bump its revision
and date it. Stale facts in a runbook become fabricated facts in the next report, so an unrefreshed
runbook is worse than none.

## Rules that are not negotiable

- **Static analysis only.** Nothing live is probed, attacked or modified. No database, dashboard,
  DNS or billing changes. Anything that must run against real infrastructure is written up as a
  proposal in an appendix for the owner to run deliberately, on a non-production environment.
- **Never fabricate.** No invented line numbers, function names, measurements or behavior. Every
  finding cites an exact `file:line` and quotes the real code. Anything not fully traced is marked
  `SUSPECTED` together with the specific fact that could not be established.
- **Never estimate a measured quantity.** A bill, a chunk size, a row count and a query plan are
  either measured and cited, or absent and declared absent. A modeled number is allowed only when
  it is labeled as modeled and shows its arithmetic.
- **Prefer few true findings to many plausible ones.** A wrong finding costs more than a missing
  one.
- **Assessment only.** Do not fix anything during the run unless separately asked. An audit that
  edits the code it is auditing cannot report honestly on what it found.
- **Do not weaken a control to satisfy a finding from another lens.** A usability fix does not get
  to remove a guard. When two lenses conflict, report the conflict and let a human decide.
- **US English, and zero em-dashes in delivered files.** Check with
  `EMDASH=$(printf '\xe2\x80\x94'); grep -c -- "$EMDASH" FILE || true`. The `|| true` matters:
  `grep -c` exits nonzero when the count is zero, which is the passing case.

## Files

- `references/METHOD.md`: the shared machinery. Read in full before running anything.
- `references/LENSES.md`: the eleven lenses, their dimensions, their verification angles, their
  prerequisites and the boundaries between them. Read only your lens.
- `scripts/plan.py`: computes the agent budget from the size of the corpus and enforces the
  ceiling. Run before launching the fan out.
- `scripts/contrast.py`: computes WCAG contrast ratios from a stylesheet. Used by the `ux-ui`
  lens. It discovers whatever color tokens the target project actually defines rather than
  assuming a palette, and it reports what it could not parse instead of passing silently.
