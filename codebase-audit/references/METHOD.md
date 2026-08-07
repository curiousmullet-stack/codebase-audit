# The shared method

Everything in this file applies to all eleven lenses. The lens only supplies the question, the
dimensions, two of the three verification angles, and the ranking rule. The machinery is here.

Read this file in full before starting a run. It is deliberately self contained: nothing in this
method depends on a document that lives inside the repository being audited. Earlier versions of
this skill family put the method in a runbook inside the target repo, and every audit then failed
in the same way when that file was missing, encrypted, or stale.

---

## 1. The corpus

The audit reads a snapshot, not a live filesystem, so that every finding cites something that
still says what the finding claims.

**Build it as a single archive.** If the code is on a remote or bridged machine, tar it there and
transfer the one archive. Do not copy file by file: most bridges cap the number of files per
call, and a file staged an hour ago no longer matches a file the user has since edited.

**Exclude, always:** `node_modules`, `vendor`, `.venv`, `target`, `build`, `dist`, `out`,
`coverage`, `.next`, `.turbo`, `.git`, lockfiles, minified bundles, and any directory whose
contents are generated. Generated files distort every count in the audit, and in the change-cost
lens they will dominate the churn ranking outright.

**Include, always:** application source, server or serverless function source, database migrations
and schema, configuration and deployment definitions, environment variable declarations (not
values), CI definitions, and the dependency manifest. Several lenses have most of their answer
outside the application code.

**Record the corpus in `SCOPE.md`:** the archive checksum, the file count, the total size, every
exclusion, and the date. If a dimension could not be run because its input was not in the corpus,
say so there by name. Silence reads as coverage.

If a required input turns out to be missing after the fan out has started, widen the corpus and
restart the affected finders. Do this at most once. A second widening means the scope was never
established, and the run should stop and say so rather than iterating.

---

## 2. The agent budget

This is where multi-agent audits go wrong, so it is specified precisely.

A workflow runs a limited number of agents at once, typically around sixteen. Requesting eighty
agents does not make the run wider, it makes the queue longer. An overnight run that appears to
hang is almost always a run that asked for five times the concurrency available and then blocked
on something in the middle of the queue.

**Compute the budget, do not assume it.** Run:

```
python3 scripts/plan.py --files <N> --dimensions <D>
```

where `N` is the number of files in the corpus after exclusions and `D` is the number of
dimensions in the chosen lens. It prints the finder count, the verifier count, the second round
allowance and the total, and it enforces a hard ceiling.

The shape it produces:

- **One finder per dimension**, except that a lens with more dimensions than the corpus can
  support merges the smallest dimensions. A finder assigned to a dimension with four relevant
  files is not worth an agent.
- **Three verifiers per dimension that actually produced candidates.** Each verifier reads that
  dimension's whole candidate list and judges every candidate from one angle. That gives three
  independent judgments per candidate without spending one agent per candidate, which is what
  makes the panel affordable. **A dimension that returned nothing consumes no verifiers**, so
  verification scales with what was found rather than with what was looked for.
- **One completeness critic.**
- **One bounded second round**, capped at a quarter of the first round and run exactly once. The
  original version of this method said "a targeted second round on the gaps it names" with no
  limit, which is how a run becomes unbounded.

**Total is capped.** The ceiling in `plan.py` is deliberate. If the arithmetic wants more, the
lens is too broad for the corpus and should be split across two runs by file set, which is
cheaper and produces better findings than one enormous run.

**Partition by file, never by finding.** Findings cluster in a handful of central files, and if
every finder is allowed to read them, every finder reports the same three things. Give each
finder a disjoint file set. Any sweep that must touch every file runs last, and alone.

**Log every phase.** Emit a line when the corpus is built, when each phase starts, how many
candidates each phase produced, and when verification begins. A long run with no output is
indistinguishable from a hung one, and a user watching silence will kill a healthy run.

---

## 3. The fan out

Five phases, in this order. Use a pipeline so that each dimension verifies as soon as its finder
returns, rather than waiting for the slowest finder. Do not use a barrier between finding and
verifying: there is no cross dimension dependency there.

**Phase 0, orient.** One agent, alone, before anything else. It enumerates the surface the lens
cares about (routes, tables, functions, dependencies, whatever the lens names), reads the
configuration, and writes down the corpus facts every later agent will need. **It reports no
findings.** Its output is the shared map, and skipping it makes every later finder rediscover the
same structure badly.

**Phase 1, find.** One agent per dimension, in parallel, each on a disjoint file set. Each finder:

- works only its assigned dimension and file set,
- reports at most eight candidates, strongest first,
- records what it read and, separately, **what held up**. The "what held up" half is not optional.
  An audit that only ever reports failure teaches nobody where the floor is, and a reader who
  cannot tell a thin pass from a clean one learns nothing from a short section.

**Phase 2, verify.** Three independent verifiers per dimension that produced candidates, one per
angle, each judging every candidate in that dimension's list. Two of three refutation: a candidate
that two angles refute is dead and does not appear in the report, not even as a downgrade. Angles
are in section 4.

**Phase 3, critique.** One completeness critic, which reads the corpus map, the dimensions and
the surviving findings and answers one question: what was not looked at? Not "what else might be
wrong", which invites speculation, but specifically which files, which dimensions and which
declared inputs never got read.

**Phase 4, second round.** One pass over exactly the gaps the critic named, capped by `plan.py`.
Findings from this round go through the same verification panel. Then stop. There is no third
round; if the second round produces a large number of new findings, that fact belongs in the
report as a statement about coverage, not as a reason to keep going.

---

## 4. The verification panel

Three angles per candidate. A finding dies when two of the three refute it.

**Angle 1 is always the same, in every lens: does the code say what the finding says?**

Open the cited file at the cited line. Is the quote verbatim? Does the code actually do what the
claim describes? A finding that cannot be located in the code is refuted. This single angle kills
the largest category of bad findings in every lens, which is a fluent and plausible description of
code that does not exist.

**Angles 2 and 3 are lens specific** and are listed with each lens in `LENSES.md`. Across the
family they are almost always variations on two questions, and it is worth understanding why:

- *Does it actually happen?* Reachability, exploitability, the volume at which it breaks, whether
  the failure propagates to a user, whether the data is genuinely unrecoverable. Most false
  positives in this family are real code doing a real thing that nothing ever calls.
- *Is it already handled, and is the fix worth it?* An existing index, a guard further up the
  stack, a library that already normalizes the input, a limit applied by the caller. And on the
  other side: a saving of two dollars a month for four hours of work is a negative finding, and
  fifty new alerts make a system less observable rather than more.

**Verifiers are told to refute.** Their default posture is that the finding is wrong. This is
asymmetric on purpose. The cost of a false positive in an audit is much higher than the cost of a
false negative, because a false positive is acted on.

**Verifiers must be independent.** Do not give a verifier the other verifiers' conclusions, and do
not give it the finder's confidence. Three agents that can see each other's votes are one agent.

---

## 5. The severity rubric

Severity is **task failure and blast radius**, not how alarming the code looks.

- **Critical.** The system loses data it cannot recover, exposes data to someone who should not
  have it, takes money incorrectly, or makes a core task impossible. Anything a user cannot work
  around and cannot detect. A safety, security or compliance signal that fails silently.

- **High.** A core path reliably costs a wrong turn, a retry, a support contact or manual repair.
  Data loss that is recoverable but only by someone with database access. A failure whose blast
  radius is larger than the feature that caused it. A defect that is invisible in monitoring, so
  it persists until a user reports it.

- **Medium.** Real user visible harm with a workaround, or real operator cost with a workaround.
  Inconsistency between two places that do the same thing. Something that will break at a volume
  the project can plausibly reach.

- **Low.** Correct today, costly later. Cosmetic drift. A pattern that is wrong in principle and
  harmless in practice. True even when there are hundreds of them.

**Density rule.** Low findings arrive in bulk, particularly from the ux-ui and change-cost lenses.
Do not report two hundred Lows individually. Report the **class**, the **measured count**, the
**worst three instances** with file and line, and **one fix that closes the class**. A finding
earns its own entry only when fixing it is its own decision.

**Ranking is separate from severity, and the report leads with the ranking.** Each lens supplies
its own ranking rule (damage per hour, dollars per hour, milliseconds per hour, rows at risk times
irrecoverability). Severity tells the reader how bad something is; the ranking tells them what to
do on Monday. A report sorted only by severity puts a six month project above a five minute index.

---

## 6. What a finding must contain

Every finding, in every lens:

- **ID**: `<PREFIX>-<n>`, continuing the numbering from previous runs of that lens.
- **Title**: one line, specific, naming the thing rather than the category.
- **Severity**, from the rubric above.
- **Location**: exact `file:line`, and the real code quoted verbatim.
- **What goes wrong**, concretely. Not "this is racy" but the interleaving: two actors, ordered
  steps, the wrong end state. Not "this is slow" but the volume at which it hurts. Not "this is
  insecure" but who can do what, from where.
- **Who is harmed, doing what.** Name the user and the path. An anonymous visitor on a landing
  page and an administrator on a monthly report are not the same finding even when the code is.
- **The fix**, at the level of a decision rather than a patch, plus its reversibility.
- **Status markers where applicable**: `SUSPECTED` when the code was not fully traced, naming the
  specific fact that could not be established. `UNMEASURED` when a required number was unavailable,
  naming the number.

Findings that rest on preference rather than a rule go in a clearly separated opinions appendix.
Taste is not worthless; it is just not a finding, and mixing the two is how an audit loses its
reader. A finding is admissible when it cites a standard, a measured number, a stated project
convention, or a named heuristic. Otherwise it is an opinion, and it is labeled as one.

---

## 7. Output

Write `<LENS>_AUDIT_<YYYY-MM-DD>/` containing exactly three files.

**`AUDIT.md`**: executive summary, then the ranked "fix these first" list, then findings grouped
by severity, then the opinions appendix. The summary states what was audited, what was not, and
how many candidates were refuted during verification. That last number is the audit's own quality
signal and belongs near the top.

**`findings.jsonl`**: one JSON object per line, one line per finding, with the fields from section
6. This is what a later fix campaign reads, so it must be machine readable and stable across runs.

**`SCOPE.md`**: the corpus and its checksum, the file count, every exclusion, which dimensions ran,
which did not and why, which prerequisites were unavailable, and an explicit statement of anything
that was never observed running. For lenses whose subject is behavior rather than structure, that
last statement carries more weight than anything else in the file.

Deliver the files to the user directly. If the code came from the user's own machine, write the
audit back there as well. A file that exists only in a workspace the user cannot browse has not
been delivered.

---

## 8. Prerequisites, and never blocking on them

Several lenses need a fact that no repository contains: a bill, a row count, a build output,
whether an alert is actually received by a human. These are real prerequisites and the lens is
weaker without them. They are not a reason to stall.

**Ask once, in one message, then proceed.** State exactly what you need, state what the audit will
do without it, and continue on the degraded path in the same turn if no answer arrives. Do not
ask a second time. Do not wait. An audit that is blocked on a question nobody is awake to answer
has produced nothing at all, which is strictly worse than an audit with a declared gap.

**The degraded path is always the same shape:** run every dimension that source alone can answer,
mark every dimension that needed the missing fact as `UNMEASURED` rather than guessing at it, and
put the missing input at the top of the report as the cheapest thing the reader could do to make
the next run better. Never substitute an estimate for a measurement. A modeled figure is
permitted only when labeled as modeled and shown with its arithmetic.

**Do not let a gate refute its own findings.** When a lens requires a threshold ("no threshold, no
finding") and the numbers were unavailable, a threshold expressed as a formula satisfies the gate.
Verifiers are told this explicitly, or an unmeasured run will refute everything it produces.

---

## 9. Repeat runs

The second run of a lens is worth more than the first, but only if the first left something behind.

**Read before writing.** Find the previous `<LENS>_AUDIT_*` directory. Take the highest finding
number so numbering continues rather than colliding. Read the accepted-by-decision list so a
candidate the owner already declined is not proposed again as though it were new. Read the
confirmed false positives so they are not rediscovered.

**Regressions are the highest yield check in a repeat run**, in every lens. Something fixed six
months ago that is now broken again is worth more than a new finding of the same severity, because
it proves the fix had no test behind it. Report a regression with the prior finding ID.

**The runbook is per lens and holds the reusable artifact**, which differs by lens: a dependency
inventory, a cascade graph, an index list with row counts and their date, an instrumentation
inventory, a surface inventory, a churn table, a measured spend baseline with every price dated.
That artifact is often worth more than the findings, because the next run starts from a position
instead of re-establishing one.

**Write the runbook conditionally.** If it does not exist, create it at revision 1. If it exists,
read it first, then refresh it and bump the revision. Do not treat every run as a first run.

---

## 10. How this method fails

Worth knowing, because each of these has happened.

- **Findings filed under the wrong lens.** The verification angles are tuned per lens, so a scale
  finding smuggled into a security audit gets the wrong three reviewers and survives when it
  should not. Read the boundaries section in `LENSES.md`.
- **The confident restatement.** A finder describes a page, a function or a flow fluently and it
  does not exist. Angle 1 exists solely for this.
- **The already fixed finding.** Re-reported because nobody read the previous audit. Section 9
  exists solely for this.
- **Coverage implied by silence.** A dimension that could not run, omitted rather than declared,
  reads as a dimension that found nothing.
- **The unbounded second round.** Section 2 caps it.
- **The blocking question.** Section 8 forbids it.
- **Volume mistaken for rigor.** Sixty findings of which fifteen are wrong is a worse report than
  twenty findings of which none are. The refutation count in the summary is there to keep this
  visible.
