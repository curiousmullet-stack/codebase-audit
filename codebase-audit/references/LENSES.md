# The eleven lenses

Read your lens and the boundaries section at the end. Reading all eleven blurs the one you are
running.

Each lens gives you: the question, the prerequisite (if any), the dimensions to fan out over,
verification angles 2 and 3 (angle 1 is always code accuracy, see `METHOD.md` section 4), the
ranking rule for the "fix these first" list, and the reusable artifact its runbook must carry.

Dimensions are written for a general codebase. Where a check only applies to a particular kind of
system, it says so. Skip what does not apply and record the skip in `SCOPE.md`; do not stretch a
dimension to fit.

---

## security

**Question:** who can abuse this?

**Prerequisite:** none. This lens is entirely static by design. Anything requiring a live probe is
written up as a proposal in an appendix for the owner to run against a non-production environment,
deliberately. Never probe, attack or modify a running system as part of an audit.

**Dimensions**

1. **Authentication.** Registration, login, logout, password reset, token issuance and refresh,
   session lifetime and revocation. Whether a session survives a password change. Whether logout
   invalidates anything server side. Multi-factor state: what a partially authenticated token can
   still do.
2. **Object level authorization.** For every route, endpoint and query that accepts an identifier,
   is ownership checked, and is it checked server side? Enumerate identifiers and ask what happens
   when one belonging to another user is substituted. This is the single most common real hole.
3. **Function level authorization.** Administrative and privileged operations: is the check on the
   server, or is it the absence of a button? List every privileged operation and where its check
   lives.
4. **Database level access control.** Where the database enforces access itself (row policies,
   grants, views), read every policy. Tables with enforcement enabled but no policy, tables with
   no enforcement at all, policies that are permissive where they read as restrictive, and any
   path that reaches the data with credentials that bypass the policy layer entirely.
5. **Elevated server side functions.** Anything that runs with more privilege than its caller.
   For each: what does it trust from its arguments, and can a caller reach a row it could not
   reach directly? Include the search path or equivalent resolution context, which is a classic
   escalation vector.
6. **Injection.** SQL and query construction from user input, command execution, template
   rendering, path traversal in file operations, and any interpreter reached with concatenated
   input. Include second order injection, where the value is stored safely and used unsafely later.
7. **Outbound requests and SSRF.** Any user influenced URL that the server fetches. Check the
   allowlist, redirect following, DNS rebinding, and access to internal addresses and metadata
   endpoints. Check every such site, not the one with the shared guard.
8. **Secrets and configuration.** Credentials in source, in client bundles, in logs, in error
   responses, in version control history. Keys with more scope than the caller needs. Distinguish
   a public identifier from a secret carefully: reporting a publishable key as a leak is the
   classic false positive here.
9. **The client trust boundary.** Every rule enforced only in client code. Price, quantity,
   permission, status transition, validation. Anything the API can be asked for directly is not
   protected by a form.
10. **Input handling and output encoding.** Deserialization of untrusted data, file upload type
    and size handling, rendering of user content, and any place unescaped content reaches a
    browser, a document generator or a message.
11. **Privacy and retention.** What personal data is collected, where it is duplicated, how long
    it is kept, what an account deletion actually removes, and what leaves the system in logs,
    analytics and third party calls.
12. **Regression pass, mandatory on every run.** Diff every security relevant definition changed
    since the baseline against its previous version: policies, grants, privileged functions,
    middleware, route guards. A redefinition that silently drops a guard added earlier is the
    highest yield check in the whole lens, it is invisible to a normal review, and it is the
    failure mode that repeat audits exist to catch.

**Verification angle 2, exploitability and reachability.** Who can actually do this, from where,
and with what preconditions? A hole behind an authentication check that nobody can pass is not the
same finding. State the attacker, their starting position and the steps.

**Verification angle 3, already defended or already known.** Is there a guard further up, a
framework default, a library that already normalizes this input, or a policy that already blocks
it? Check the accepted-by-decision list before reporting anything as new.

**Ranking:** damage per hour of work.

**Runbook artifact:** the authorization map (every privileged operation and where its check lives)
and the accepted-by-decision list, which for this lens is unusually important because several real
holes stay open on purpose and re-reporting them each run destroys the report's credibility.

---

## bug

**Question:** what is simply wrong?

**Prerequisite:** none.

**Dimensions**

1. **Arithmetic and units.** Every calculation involving money, quantity, percentage, weight,
   volume or duration. Unit mismatches, rounding applied at the wrong step, floating point where
   exactness matters, division without a zero guard. **Compute it. Do not assert that math is
   wrong; show the before and after numbers.**
2. **Null and absent values.** Optional values used without a guard, defaults that mask a real
   absence, the difference between missing, empty and zero being conflated. Particularly where the
   value arrives from a database column that is nullable and typed as though it were not.
3. **Boundaries.** Off by one, inclusive versus exclusive ranges, empty collection handling, single
   item handling, the last page of a paginated set.
4. **Asynchronous correctness.** Promises never awaited, results used before they arrive, cleanup
   that never runs, cancellation that does not cancel, ordering assumptions between independent
   calls, and any place a slow response and a fast one produce different results.
5. **State and caching.** Stale closures over changing values, effect dependencies that are wrong
   in either direction, cache keys that omit a discriminator, state that is derived in one place
   and duplicated in another.
6. **Error handling that changes behavior.** A catch that returns a default and continues as
   though it succeeded. A fallback that silently produces different output. A retry that is
   applied to something not idempotent.
7. **Serialization round trips.** Parse then serialize then parse: what is lost? Encoding, escaping,
   precision, ordering, and any field dropped by a schema that has drifted from its data.
8. **Date and time.** Timezone assumptions, daylight saving arithmetic, date only versus instant,
   comparisons across formats, and anything that computes a duration by subtracting strings.
9. **Comparison and equality.** Reference versus value comparison, loose equality, case and
   whitespace sensitivity where the data has neither, and sorting a mixed type collection.
10. **Conditional logic.** Inverted conditions, unreachable branches, conditions that are always
    true or always false given their inputs, and precedence errors in compound expressions.
11. **Copy paste divergence.** The same operation implemented several times where one copy was
    fixed and the others were not. Whenever you find a good pattern, immediately search for its
    siblings. This is one of the highest yield moves available in any real codebase.
12. **Features that do nothing.** A control that saves a value nothing reads. A setting never sent
    to the server. A handler wired to the wrong element. The symptom is a control that gives
    feedback and changes nothing.
13. **Sorting, filtering and pagination.** Whether the sort is stable, whether a filter and its
    count agree, whether pagination can skip or duplicate rows when the underlying data changes
    between pages.
14. **Regression pass on a repeat run.** Re-test the specific defects the previous audit reported
    as fixed. A regression outranks a new finding of the same severity.

**Verification angle 2, does it actually produce a wrong result?** Trace the inputs that trigger
it and state the wrong output concretely. A theoretically incorrect branch that no input reaches
is dead code, which is a change-cost finding.

**Verification angle 3, is it already handled?** A guard upstream, a schema that rejects the input,
a library call that already normalizes it, a database constraint that already prevents it.

**Ranking:** users affected times how wrong the result is, per hour of work.

**Runbook artifact:** the list of defect archetypes this specific codebase actually produces.
Every codebase has a handful, they recur, and knowing them is worth more than any single finding.

---

## durability

**Question:** what does this lose, and never mention?

A bug returns a wrong answer and someone can see it. This returns no answer ever again, and
usually nobody notices for weeks.

**Prerequisite:** the backup configuration and recovery point objective, and approximate row counts
for the largest tables. Ask once; without them, mark recoverability claims `UNMEASURED` and report
the destructive path anyway, because the path is provable from source even when the recovery
position is not.

**Dimensions**

1. **Destructive schema changes.** Every dropped table or column, every type narrowing, every
   constraint added without a safe backfill, every migration that discards rows. State what was
   discarded and whether it was recoverable at the time.
2. **Cascade reach.** Build the delete cascade graph. For each delete a user can trigger, state how
   far it propagates. The finding is never the cascade itself; it is the cascade whose reach would
   surprise the person who wrote it.
3. **Unbounded deletes and updates.** Any write without a scoping filter, or scoped only by an
   access policy that a privileged credential bypasses. Destructive controls with no confirmation.
4. **Unchecked write errors.** Every write whose error is never read, every fire and forget call,
   every optimistic update that reports success before the server agreed. In most codebases this
   is the largest single category in this lens.
5. **Partial multi step writes.** Dependent writes not wrapped in a transaction. State the exact
   residue: which rows exist, in what inconsistent state, when step two of four fails.
6. **Idempotency.** Double submitted forms, retried webhooks, replayed jobs. Is there a natural key
   and a unique constraint, or does a retry create a second row?
7. **Constraint gaps.** Invariants enforced in application code and nowhere else. Anything the data
   layer can be asked for directly is not protected by a form.
8. **Overwrite races.** Two tabs, two devices or two people on the same record. Read, modify, write
   with no version column or timestamp guard. Silent last write wins.
9. **Client only state treated as durable.** Drafts in memory, in local storage, or in a cache with
   no server write. State the cost of a refresh, a crash or an expired session.
10. **Blob and file storage.** Objects orphaned when their record is deleted, and records pointing
    at objects already gone. Check both directions.
11. **Backup, restore and blast radius.** Using the prerequisite answers: the real recovery point,
    and whether one user's data can be reconstructed without restoring everything.
12. **Account deletion and retention.** On a user delete: what goes, what is orphaned, what is
    silently kept.
13. **Export.** Can a user get their own data out in a usable form? It is the cheapest durability
    control that exists.
14. **Regression pass, mandatory.** Diff every constraint, trigger, policy and function redefined
    since the baseline against its previous definition, looking for a guard silently dropped.

**Verification angle 2, is it actually unrecoverable?** A destructive path with a verified backup
is a lower severity finding, not the same finding. If recoverability is unknown, say unknown
rather than assuming either way.

**Verification angle 3, reachability.** Can this path execute in production, by whom, how often? A
destructive branch nothing calls is dead code, which belongs to change-cost.

**Ranking:** rows at risk multiplied by irrecoverability, not by severity label. A path that loses
one recoverable row a day matters less than a path that loses one table once and forever.

**Runbook artifact:** the cascade graph and the recovery position, both dated.

---

## failure

**Question:** what happens when something it depends on is down?

Every other lens implicitly tests the happy path of infrastructure. This one turns each dependency
off, on paper, and traces what the user sees.

**Prerequisite:** none, though knowing the hosting platform's own retry and timeout defaults
improves several dimensions.

**Dimensions**

0. **The dependency inventory.** Built first, by a dedicated agent, as phase 0. Enumerate every
   external thing the application needs: the database, the API layer in front of it, authentication,
   file storage, any realtime channel, the function or server runtime, every third party API,
   email or messaging delivery, DNS, and whatever serves the front end. For each: what it is used
   for, which code paths touch it, how the application finds out it failed, and what the user sees.
   This is the spine of the audit and the artifact worth keeping.
1. **Timeouts.** Every outbound call. A bounded timeout, or a promise that hangs forever behind a
   spinner that never resolves? An unbounded wait is worse than an error, because the user cannot
   tell it from slowness.
2. **Retries and backoff.** Configured defaults, hand rolled retry loops, retries applied to
   operations that are not idempotent, and anything that retries hard enough to worsen a struggling
   dependency.
3. **Non success responses.** For every call site: behavior on client error, unauthorized,
   forbidden, rate limited, server error, and a network failure with no response at all. The rate
   limit case and the no response case are the ones usually missing.
4. **Authentication failure mid flight.** Token refresh failing, a session expiring between page
   load and submit, a race between refresh and an in flight request. Does the user lose unsaved
   work, and are they told or just bounced?
5. **Blast radius in the interface.** Does one failing query blank an entire screen? Map the error
   boundaries: where they are, what they cover, what has none. A dead secondary panel should not
   take the page down with it.
6. **Fallback quality.** Where a failure is handled, what replaces the content: a blank area, a raw
   error string, or something that tells the user what to do next.
7. **Server and function failure paths.** Cold starts, missing configuration at runtime, upstream
   timeouts inside the handler, and non success returns the client does not model. Also what the
   handler does when it fails halfway through its own work.
8. **Message and email delivery failure.** An error from the provider, rate limiting, or silent
   acceptance of a message that never arrives. Where a notification is the only signal a user gets,
   a dropped message is an outage nobody sees.
9. **Realtime and streaming disconnects.** Dropped subscriptions, events missed while offline, and
   whether the interface refetches on reconnect or sits confidently displaying stale data.
10. **Rate limits and quota exhaustion.** Connection ceilings, API limits, provider quotas. Behavior
    at the limit, and whether it is distinguishable from a bug.
11. **Offline and flaky networks.** Half loaded screens, asset load failures after a deploy,
    connectivity handling, and the second of three sequential writes failing.
12. **Poison state.** Any failure that leaves the client in a state only a full reload fixes. These
    are the highest annoyance findings in the lens and they almost never appear in a bug report,
    because the user reloads and moves on.
13. **Startup and configuration.** A missing or wrong configuration value: does it fail loudly at
    boot, or silently at three in the afternoon when someone reaches the one feature that uses it?
14. **Recovery.** When the dependency returns, does the application heal on its own or need a
    reload? Self healing is the difference between a five minute incident and a five hour one.

**Verification angle 2, propagation.** Does the failure actually reach the user as described, or is
it caught upstream by a boundary, a default, or a platform behavior the finder did not look for?
This angle kills most of the false positives in this lens.

**Verification angle 3, plausibility and cost.** Is the failure realistic, and is the proposed
handling worth its complexity? Handling for a failure that cannot happen is a change-cost finding.

**Ranking:** likelihood of the failure times how bad the resulting experience is. A common
dependency failing gracelessly usually outranks a rare one failing catastrophically.

**Runbook artifact:** the dependency inventory. It should never be rebuilt from scratch.

---

## scale

**Question:** what is correct once, and wrong a thousand times?

**Discipline that defines this lens: every finding states the multiplier.** Not "this query is
inefficient" but "this scans the whole table, so at ten thousand rows it costs roughly N where
today it costs roughly M". A scale finding with no threshold is an opinion about style.

**Prerequisite:** row counts for the largest tables, the current index list read from the live
database rather than from migrations (it catches indexes created by hand), and a slow query report
if one exists. Ask once. Without them, express every threshold as a formula, mark the affected
dimensions `UNMEASURED`, and tell verifiers explicitly that a formula satisfies the threshold gate.

**Dimensions**

1. **Per item request patterns.** Loops issuing one request per element, per row data hooks inside
   a mapped list, any component whose request count is a function of how many things it displays.
   State the request count at a realistic list length.
2. **Missing indexes.** Extract every column used in a filter, join or sort across the whole query
   surface and cross check against declared indexes. Report the gaps, and also the reverse:
   declared indexes nothing uses, which cost write throughput for nothing.
3. **Unbounded queries.** Any read with no limit and no pagination, and any query whose cost grows
   with total table size rather than with what is displayed.
4. **Over fetching.** Selecting every column on wide rows, fetching a collection to compute a count
   or a sum in application code, loading full records where a projection would do.
5. **Exact counts.** Exact counts on tables that grow are usually a full scan, and usually render a
   number nobody reads precisely.
6. **Access policy cost.** Policies containing subqueries, joins or function calls evaluated once
   per row. Correct and cheap at a hundred rows can dominate the plan at a hundred thousand. Also
   check function volatility: a volatile function in a policy cannot be hoisted and runs per row.
7. **Read modify write races.** Values read into application code, changed, written back. Counters
   incremented client side, stock decremented after a check, status transitions guarded by a prior
   read. **State the interleaving concretely, with two actors and ordered steps.**
8. **Missing atomicity.** Where a race is found, check whether an atomic update, a unique
   constraint, a row lock or a database function would remove it. Also flag long transactions
   holding locks.
9. **Connection pressure.** Code opening a connection per invocation, pooler configuration, and
   anything that would exhaust the connection ceiling under a spike rather than under sustained
   load.
10. **Hot rows.** A single record every request touches: a global counter, a settings row that is
    updated rather than read. Contention on one row shows up in no per query metric.
11. **Realtime fan out.** Subscriptions created per component or per row, channel count as a
    function of list length, and the message volume a single write produces across connected
    clients.
12. **Cache key collisions under concurrency.** Cache keys that omit a discriminator and so collide
    between users, tenants or filters. A correctness bug that appears only under concurrent use.
13. **Background jobs.** Jobs whose runtime grows linearly with a table, jobs with no overlap
    protection, jobs that will silently start taking longer than their own interval.
14. **Growth math.** For the largest tables, state today's size and the multiplier at which each
    finding above starts to hurt. Close the report with one sentence answering: at what number of
    users or rows does something break first, and which thing is it?

**Verification angle 2, does it break, and at what volume?** Refute anything with no stated
threshold, and refute anything whose threshold is far beyond plausible growth. A full scan of a
table that will never exceed two hundred rows is not a finding. A threshold given as a formula
counts when row counts were unavailable.

**Verification angle 3, is it already handled?** An existing index, a limit applied further up, a
unique constraint that already prevents the race, a cache that already absorbs the repetition.
This angle catches the most common false positive in this lens.

**Ranking:** what breaks soonest at measured volumes, not how bad the pattern looks. An index that
takes five minutes to add and removes the nearest cliff outranks an elegant restructuring of
something with years of headroom. Index proposals ship the exact statement so the fix is a paste.

**Runbook artifact:** the index inventory and the row counts, both dated, so the next run sees
growth rather than re-establishing a position.

---

## buffering

**Question:** what makes the user wait?

**Prerequisite, and this one is load bearing:** a real production build with per artifact sizes,
and a bundle analysis output if the toolchain produces one. A sandbox usually cannot reproduce the
project's real build. Ask once for the build output. Without it, run only the source level
dimensions, mark every size dimension `UNMEASURED`, and **never estimate an artifact size**.

**Dimensions**

1. **Entry weight.** What the browser must download and parse before anything renders. State the
   measured number.
2. **Artifact inventory.** Every generated bundle with its measured size, sorted. **Never diagnose
   an artifact by its filename.** Bundlers name a chunk after an arbitrary member of it, so the
   large chunk called after a marketing module is routinely something else entirely. Open it.
3. **Splitting correctness.** Which routes pay for which artifact. A heavy dependency reached by
   one rare screen but bundled into the entry is the classic finding.
4. **Request waterfalls.** Sequential dependent requests where parallel would do. Count the round
   trips on the critical path of the two or three most used screens.
5. **Blocking data on first paint.** What must resolve before the user sees anything real, and
   whether any of it could be deferred, streamed or prefetched.
6. **Loading treatment.** Spinner, skeleton, nothing, or layout shift? Is it consistent between two
   screens doing the same thing? A skeleton that matches the eventual layout removes a reflow as
   well as an anxiety.
7. **Lazy loading correctness.** Every deferred import: is there a boundary with something in it,
   and does it retry? A plain lazy import with no retry white screens any tab left open across a
   deploy, which is a real and frequently missed defect.
8. **Images and media.** Dimensions declared, modern formats, responsive sources, lazy attributes
   below the fold, and anything full size where a thumbnail is displayed.
9. **Fonts.** Loading strategy, and whether there is a period where text is invisible.
10. **Render cost.** Components that re-render on every keystroke, expensive work in a render path,
    large lists without virtualization.
11. **Caching and revalidation.** Cache headers on static assets, refetch behavior on focus and
    reconnect, and anything refetched that has not changed.
12. **Regression against the recorded baseline.** Compare every measured number against the
    previous run's table. A number that grew is a finding on its own.

**Verification angle 2, does the measurement support the claim?** Refute anything asserted without
a number, and refute anything where the number is real but the conclusion overstates it.

**Verification angle 3, who feels it and where?** An anonymous first time visitor on a landing page
and a signed in administrator on a monthly report are not the same finding. Refute anything that
does not name the audience and the screen.

**Ranking:** milliseconds saved per hour of work.

**Runbook artifact:** the measured size table, dated, and the list of optimizations already done so
they are not re-proposed. Refresh it every run, or the next run compares against fiction.

---

## operability

**Question:** when this breaks at 3am, who finds out?

The other lenses find defects. This one finds the reason a defect stays in production for six
weeks. A bug nobody can see is functionally permanent, and a bug you can see but cannot trace
costs an evening every time it recurs.

**Prerequisite:** what the owner actually receives and actually reads. Ask once, and ask this
specific question, because it is worth more than half the static analysis: **how did they find out
about the last three real problems?** Without an answer, mark the alerting and detection dimensions
`UNCONFIRMED-RECEIVING-END` at the top of the report, and never infer that an absent integration
means an absent alert.

**Dimensions**

1. **Swallowed errors.** Empty catch blocks, catches that only write to the console, catches that
   return a default and continue, discarded promise rejections. Count them and rank by what the
   swallowed error would have told you.
2. **Client error reporting.** Is anything capturing browser errors and unhandled rejections at
   all? If so, what fraction of the application is inside coverage, and are errors sampled or
   filtered into invisibility?
3. **Server and function logging.** Structure, levels, and whether a line contains enough to
   identify the request. Flag any log line carrying personal data and cross reference the security
   lens rather than duplicating.
4. **Correlation.** Given one user saying "it broke around four", can the client error, the server
   request, the background job and the resulting message be tied together? A request identifier
   that exists but is not propagated is a real half finding worth reporting.
5. **Alerting.** What actually reaches a human, the current false alarm rate, and which alerts have
   been mentally filtered out. An alert nobody reads is worse than no alert, because it occupies
   the slot where a real one would go.
6. **Uptime and synthetic checks.** Would anything notice the site being entirely down before a
   user reported it? Include the case where the deploy succeeds and the application fails to load.
7. **The metrics that do not exist.** The most valuable dimension and the easiest to skip. Name the
   numbers nobody can currently answer: signup completion, checkout failure rate, message delivery
   rate, login failure rate, error rate by screen. For each, what it would take to have it and what
   decision it would inform.
8. **Where to look during an incident.** One place, or five dashboards and guessing? Write it from
   the position of a first responder who did not build the system.
9. **Deploy observability.** Can you tell which build is live, roll back quickly, and tie an error
   spike to a specific deploy? Untraceable deploys turn a ten minute fix into an archaeology
   session.
10. **Data layer observability.** Slow query visibility, index usage, connection saturation, and
    whether anything would surface a query that got slower after a schema change.
11. **Scheduled jobs.** The specific trap: a job that fails silently looks exactly like a job with
    nothing to do. For each scheduled task, how would a failed run be noticed, and would a missed
    run be noticed at all?
12. **Audit trail for privileged actions.** Administrative and destructive operations: is there a
    durable record of who did what and when? Report it here when the motivation is diagnosis.
13. **User facing error quality.** Does the message carry a code or reference that support can use?
    "Something went wrong" is unactionable at both ends.
14. **Written response coverage.** For the top failure modes, does a written response exist? Use the
    failure lens output if it exists; otherwise derive the top failure modes from the code.

**Verification angle 2, detection impact.** Does this gap actually delay detection, or is the same
failure already visible somewhere else? Duplicate visibility is common: an error swallowed on the
client may still appear as a server error in a platform log. This angle kills most of the false
positives here.

**Verification angle 3, signal to noise.** Would the proposed instrumentation be read? An audit
that recommends fifty new alerts has made the system less observable. Refute anything whose net
effect is more noise.

**Ranking:** time to detect and time to diagnose saved per hour of work. Open the report with the
shortest list that would most reduce the gap between a thing breaking and a human knowing.

**Runbook artifact:** the instrumentation inventory, meaning what exists today, plus what the owner
confirmed they actually receive.

---

## cost

**Question:** what am I paying for while nobody is using it?

A small system's bill is dominated by things that accrue at rest: storage nobody deleted, tables
that only grow, a poll every five seconds in an open tab, a subscription nobody canceled. Each is
individually reasonable, which is why none of them show up in code review.

**Prerequisite, and this lens is nearly useless without it:** the last two or three bills for every
paid service, two minimum for a trend and three to see acceleration, plus the provider usage panel
and the list of paid services including any suspected unused. Ask once. Then confirm current
published pricing from the vendor's own pricing page and **record the retrieval date beside every
figure**. Without bills, run in structural mode: report cost shapes and what grows with what, mark
every finding "dollar impact not measured", and **never estimate a bill**.

**Dimensions**

1. **Idle spend.** Everything that accrues at zero traffic: database size, storage, backups and
   their retention, reserved compute, log retention, per month platform fees. Open the report with
   this number. It is the floor.
2. **Growth curve per resource.** For each billed dimension, what in the application makes it grow
   and how fast. This mapping is the real product of the audit; the dollar figures illustrate it.
3. **Tables with no retention.** Event, log, audit, notification and analytics tables that only
   accumulate. State current size, growth rate, and whether anything ever reads rows older than a
   given age. The classic finding is a table nobody queries beyond thirty days and stores forever.
4. **Storage waste.** Orphaned objects with no owning record, duplicate uploads, originals kept
   alongside derived versions, and the absence of a lifecycle policy.
5. **Egress.** Unoptimized images, missing cache headers causing re-downloads, assets served from
   origin rather than an edge cache, and queries returning far more data than the interface renders.
6. **Polling and refetch.** Every timer that talks to the server. Compute requests per open tab per
   hour and multiply by a realistic number of tabs.
7. **Function invocation volume.** Chatty clients, functions called on every render, functions
   invoked to do what the client could cache. Price per invocation times realistic volume.
8. **Message and email volume.** Provider message count, duplicate sends from retries, notification
   rules fanning out more than intended, and whether current volume is near a tier boundary.
9. **Realtime cost.** Message and connection counts, and subscriptions staying open on screens that
   do not need them.
10. **Plan fit and the next threshold.** Is the current tier right? Where is the next threshold on
    each dimension, how far away is it, and what would trip it? A cost audit that fails to say "you
    are three months from the next storage tier" has missed the most useful thing it could say.
    This is a projection, so label it as modeled and show the arithmetic.
11. **Unused and duplicated services.** Anything paid for and not referenced anywhere. Verify "not
    referenced" carefully: a service used only from a dashboard or from DNS leaves no trace in
    source, and reporting it as unused is the classic false positive here.
12. **Cost per active user.** Total spend divided by real active users, with the trend across the
    bills provided. Belongs in the summary regardless of what else was found.

**Verification angle 2, provenance of every figure.** Is each number from a bill, a usage panel, or
a dated pricing page? Refute any finding containing a number whose source is not named. Default to
refuting when provenance is unclear.

**Verification angle 3, is the saving real net of effort, and what does it cost elsewhere?** Two
dollars a month for four hours of work is a negative finding; convert every saving to an annual
figure and compare honestly. And refute anything whose saving comes out of durability or
observability without saying so: shorter retention costs debuggability, aggressive caching costs
freshness, a cheaper tier costs headroom and backups.

**Ranking:** annual dollars saved per hour of work. Include a "leave it alone" section for things
that look wasteful and are worth their cost.

**Runbook artifact:** the measured spend baseline with its date, and every price used with the date
it was retrieved. An undated price becomes confident fiction within a quarter.

---

## change-cost

**Question:** what will be dangerous to touch in six months?

The only lens whose findings are about future velocity rather than current behavior, and therefore
the one most likely to produce nonsense, because "this code is bad" is an opinion. Every finding
must be anchored to evidence of cost: measured churn, a defect that already happened there, a rule
duplicated in places that have already disagreed, or a concrete change it would block.
**Aesthetics are not findings.**

**Prerequisite:** version control history. If it is unavailable, run in structural mode, mark the
churn dependent dimensions `UNMEASURED`, and do not substitute file size for churn. Say plainly
that the two most valuable dimensions did not run.

**Dimensions**

1. **Churn hot spots.** Rank files by commit count over the last six and twelve months, crossed
   with size. The top of that list is where every other dimension looks first.
2. **The fear map.** The intersection of high churn and no test coverage. This is the single most
   useful output of the lens and it should lead the report.
3. **Duplicated rules that must agree.** Duplicated decisions, not duplicated code: pricing,
   permission checks, formatting, validation, status transitions implemented in more than one
   place. Where the same rule exists in application code and in the database, check whether the
   two currently agree and quote both.
4. **Coupling and import structure.** Circular imports, modules reaching across layers, any file
   whose import list predicts that touching it touches everything.
5. **Oversized units.** Files past a threshold, components with very many props or pieces of local
   state, functions doing several unrelated jobs. **State the threshold you used**, rather than
   implying a universal one.
6. **Type escape hatches.** Unsafe casts, suppression comments, untyped responses from external
   calls, non null assertions on nullable values. Rank by whether the hatch is on a path handling
   real data.
7. **Generated artifact drift.** Generated types, clients or schemas compared against their source
   of truth. Stale generated types are a silent correctness risk as well as a change cost, because
   the compiler stops helping exactly where the schema moved.
8. **Dead code.** Exports never imported, unreachable routes, components with no render path,
   feature flags permanently on or off, commented out blocks kept just in case. Usually the best
   effort to value ratio in the whole report.
9. **Test coverage where blast radius is highest.** Not a global percentage. Coverage of the code
   flagged by the security, bug and durability lenses, and of the top churn files. A percentage is
   a vanity number; a named untested critical path is a finding.
10. **Migration hygiene.** Migrations that cannot be re-run, redefinitions with no check that the
    guard survived, out of order dependencies. If a fresh environment cannot be created from the
    migration directory alone, that is the top finding of the dimension.
11. **Dependency health.** Abandoned packages, majors behind, two libraries doing the same job,
    anything pinned to a version that blocks an upgrade elsewhere.
12. **Configuration sprawl.** Magic constants, values duplicated between application and database,
    configuration read in many places with different fallbacks.
13. **Competing conventions.** Two idioms for the same job. Report the split with counts on each
    side and a recommendation for which to converge on.
14. **One way doors.** Decisions already made that will be expensive to reverse. Name them plainly
    while reversal is still merely expensive.

**Verification angle 2, is this cost or is this taste?** Refute anything argued on ugly, outdated,
or not how I would write it. A finding survives only with measured churn, a real defect that
already occurred there, a rule that has already drifted out of agreement, or a concrete change it
would block. **Default to refuting.**

**Verification angle 3, is the fix worth more than the disruption?** A large refactor of untouched
code is a net loss. Rewriting a stable file is change cost, not change cost saved.

**Ranking:** future hours saved per hour of work. Open the report with the deletions.

**Runbook artifact:** the churn table as measured, dated.

---

## product

**Question:** what is here that nobody uses?

The only lens that can remove work, therefore the highest leverage and the highest risk of being
wrong. **The posture is inverted from every other lens.** Elsewhere the default is doubt that a
problem is real. Here the default is doubt that a thing is genuinely unused, and the burden of
proof sits on removal.

**Prerequisite:** any usage evidence at all (analytics, row counts per feature table, or a query
the owner can run), plus two questions only a human can answer: which features are deliberately
dormant, built ahead of a launch or kept for one customer, and whether anything is already known
to be dead. Ask once. Without the dormancy answer the audit will confidently recommend deleting
the thing the owner is about to announce, so if it is unavailable, downgrade every removal
recommendation to a question and say why at the top of the report.
**If no usage data exists at all, that is itself the headline finding.**

**Dimensions**

1. **The surface inventory.** Every route, feature, user facing setting, administrative tool,
   message type and scheduled job, with its entry point and its implementing code. This is the
   deliverable even if nothing else survives verification. Fan out widely here; everything
   downstream inherits its gaps.
2. **Reachability.** For each entry, the navigation path a real user would take. Flag anything
   reachable only by typing an address, anything behind a link that no longer renders, and any
   route with no inbound link.
3. **Usage evidence and its strength.** For each entry: real analytics, row counts, or nothing.
   **Report "no evidence available" as a distinct state from "no usage".** Conflating those two is
   the central failure mode of this lens.
4. **Near empty features.** Tables with very few rows, settings never changed from default, flows
   started far more often than completed. State the numbers.
5. **Duplicate paths.** Two ways to do the same thing, usually one older and one newer. Doubles the
   test surface, halves the clarity, and users find the wrong one.
6. **Half built work.** Features shipped incomplete, flags permanently off, gated branches,
   interface that renders and does nothing. For each: finish, remove, or decide later. "Decide
   later" is a valid answer and must be recorded rather than left implicit.
7. **Burden per feature.** The cost side of the ledger. For each entry: how much code, how many
   dependencies, how many migrations, and how many open findings from other lenses attach to it. A
   feature with three security findings, an unindexed query and no users writes its own argument.
   If other lenses have not run, say so and score burden on code and dependencies alone.
8. **Path to first value.** The shortest route from signup to the thing the product is for, counted
   in steps and decisions, with everything in the way named. The most common product finding in a
   small application is not a feature to delete but three steps to move.
9. **Naming and discoverability.** Features whose name does not say what they do, or that live
   where nobody would look. Report here only where the confusion is about what exists.
10. **Load bearing but invisible.** The inverse list, which protects the audit from doing harm:
    migrations depended on, administrative tools used once a year, templates referenced from the
    database, code paths reachable only from a webhook. **Every removal candidate is checked
    against this list before it is proposed.**
11. **Ranked removal candidates.** For each: what would be removed, the burden returned, the
    evidence it is unused and the strength of that evidence, what would break, and how reversible
    the removal is. Deleting a component is reversible from version control. Dropping a table is
    not. Those are never the same recommendation and must never appear at the same confidence.

**Verification angle 2, evidence strength.** Is "unused" backed by data, or by the absence of a
link and a feeling? **Default to refuting.** An unused claim with no data may be reported as an
evidence gap, never as a removal recommendation.

**Verification angle 3, the load bearing check.** A dedicated adversarial reviewer whose only job
is to find one caller, one migration, one webhook, one template that still depends on it. If it
finds anything at all, the candidate is downgraded from a recommendation to a question.

**Ranking:** burden returned per unit of risk. **Present every removal as a question, never as a
conclusion.** Removal decisions belong to the owner, one at a time.

**Runbook artifact:** the surface inventory, plus the decision the owner made on each removal
candidate, so a candidate already declined is never proposed twice.

---

## ux-ui

**Question:** what is correct, and still fails the person using it?

**Prerequisite:** the project's own design or content standards document, if one exists. It is not
required. Where it exists, roughly half of a run is mechanical compliance checking against it,
which is cheap and should be done first. Where it does not, that half of the lens becomes
consistency checking against the codebase's own most common pattern, and the report says so.

**A caveat this lens must state in every run:** this is static analysis of a subject that is
fundamentally about rendered pixels. Target size, focus obscuring, layout shift and every
responsive claim are render time facts being inferred from source. Say plainly, in `SCOPE.md`,
which findings were never observed rendered. For a visual audit that caveat carries more weight
than it does anywhere else in the family.

**Dimensions**

0. **Orient (phase 0, no findings).** Enumerate every route from the router, split into
   publicly reachable and authenticated; the public set is the front door and gets audited harder.
   Enumerate the navigation structure from the code rather than from any document. Read the design
   token layer end to end. Count and locate: literal color strings in markup, raw color values,
   focus styles that fire for mouse users, native browser dialogs used for confirmation, hand
   rolled overlays, and screens missing the shared page header.
1. **The token layer.** The highest leverage dimension, because everything downstream inherits it.
   **Run `scripts/contrast.py` before writing a single word about color.** Contrast is arithmetic;
   a finder that eyeballs a contrast failure has not made a finding. Every claim ships a computed
   ratio and the two resolved colors it came from. Check text pairs at 4.5:1, non text pairs
   including borders, inputs and focus rings at 3:1, and do it in **every theme the project
   defines**. The secondary theme is where this fails. Then: is there a type scale, or whatever
   step looked right at the time? Count the distinct sizes in use. Same test for spacing. Is depth
   expressed consistently? And find every literal color string, with file and line, because each
   one is a site a theme change will not reach.
2. **Accessibility, the criteria most projects miss.** Target size at 24 by 24 CSS pixels, where
   an icon in a tight button is the usual failure and padding counts. Any drag interaction needing
   a single pointer alternative. A repeated help mechanism appearing in the same relative position
   on every screen. Multi step flows that make the user retype something already entered. Any
   cognitive test required to authenticate with no alternative, of which a captcha is the textbook
   case. And focus never being entirely hidden by a sticky header, a toast layer or a drawer.
   Cite the criterion by number, and cite the exception when claiming one.
3. **Responsive and touch.** Every public screen at 320, 375, 768, 1024 and 1440. What happens to a
   wide table on a narrow phone: does it scroll, stack, or truncate silently? Can the confirm
   button be reached in a modal on a landscape phone? The navigation drawer. Anything with a fixed
   pixel width or a horizontal scroll container. Read the layout rules; do not guess, and mark
   every claim here as inferred rather than observed.
4. **The signed out surface and first run.** The highest business weight and the surface most
   likely to have drifted, because it is edited least and for different reasons. Every claim on a
   marketing screen must map to something that exists. Walk the entire registration path including
   every gate: invitation, age, region, disposable address, any verification step. **For each
   refusal, what does the user see and what can they do next?** A dead end here is Critical,
   because it is a person who wanted to pay you. Include any screen a stranger might reach from
   outside the product, such as a scanned code or a shared link, and audit those as a stranger
   rather than as a user.
5. **State, feedback and recovery.** Read branches, not happy paths. Empty states on every list,
   where "no data" is a finding. Loading treatment, and whether it is consistent between two
   screens doing the same thing. Error messages: can the user act on it, does it name the object,
   does it offer a retry? **Feedback that lies**, which is a success message over a write that
   failed or fell back, a spinner that never resolves, "saved" when it queued. Pending and
   optimistic states on every mutation. Destructive confirmation parity across every destructive
   path. Motion that is purposeful, interruptible, and honors reduced motion preference, including
   checking that nothing overrides the preference with inline styles or script driven animation,
   which a media query cannot reach.
6. **Perceived performance as experience.** Which screens pay for the heaviest artifacts, and does
   the user see anything while they load? Every deferred import having a boundary with something
   in it. Font loading. Cross reference the buffering lens rather than re-deriving its numbers; if
   it has not run, measure or declare unmeasured.
7. **Consistency sweep (runs last, and alone, because it touches every file).** The mechanical,
   gradeable half. Terminology and capitalization of product nouns. Sentence case, trailing
   punctuation in transient messages, apologetic filler. Orphan routes with no inbound link.
   Screens missing shared chrome. Raw color values. Hand rolled overlays and native dialogs.
   Focus styles that fire for mouse users. Click handlers with no keyboard path. Unlabeled
   controls, icon only buttons with no accessible name, heading order jumps. Missing help or
   translation entries where the project has such a system. **Report each as one finding with a
   count, not one finding per instance.**

**Ordering matters here and contradicts a naive parallel fan out.** Dimension 0 runs first and
alone. Dimensions 1 through 6 run in parallel on disjoint file sets. Dimension 7 runs last and
alone. Do not launch all eight at once.

**Verification angle 2, who is harmed, doing what, and can they reach it?** Name the user, the task
and the screen. "Low contrast on the secondary button" is not a finding. "A user checking a safety
limit on a phone cannot read the over limit warning, because the muted foreground on the card
surface computes to 3.9:1, and the screen is X" is a finding. Refute if the state is unreachable,
if the control is administrator only and the claim was about end users, or if no user is named.

**Verification angle 3, is it a standard, a preference, or already known?** Cite an accessibility
success criterion by number, a section of the project's own standards, or a named usability
heuristic. If a finding rests on none of those it is taste, and taste goes in the opinions
appendix where it can be ignored without guilt. Also refute restatements of a previous audit
unless it is a regression, in which case name the prior ID.

**Ranking:** severity is task failure, not ugliness. A hideous screen a user completes is a Low. A
beautiful screen they abandon is a Critical.

**A redesign never gets to break a safety signal.** Warnings about danger, compliance limits or
destructive actions must stay distinguishable by more than color alone, must pass contrast in every
theme, and must never share a color with ordinary decorative chrome.

**Runbook artifact:** the token inventory with computed ratios, dated, and the route inventory split
by reachability.

---

## Boundaries

Most bad findings in this family are findings filed under the wrong lens. The verification angles
are tuned per lens, so a misfiled finding gets the wrong three reviewers and survives when it
should not.

- Wrong answer the user can see is **bug**. No answer ever again is **durability**. Answer given to
  the wrong person is **security**.
- Slow in the browser is **buffering**. Slow under volume is **scale**. Expensive in dollars is
  **cost**, and it usually shares a fix with scale, so cross reference rather than counting the win
  twice.
- Code that is wrong today is **bug**. Code that is right today and wrong after the next edit is
  **change-cost**.
- A missing test hiding a live defect is **bug**. A missing test on a high churn file with no known
  defect is **change-cost**.
- Unreferenced code with no user facing capability behind it is **change-cost**. A working feature
  with no users is **product**. When both are true, report the removal case once in product and the
  cleanup once in change-cost, cross referenced by ID.
- A flag that no longer branches anything is **change-cost**. A flag hiding finished work awaiting
  a decision is **product**.
- A confusing or ugly feature is **ux-ui**. A feature that should not exist is **product**.
- An error message judged on clarity and what to do next is **ux-ui**. The same message judged on
  whether it carries a traceable identifier is **operability**.
- What happens when a dependency fails is **failure**. Whether anyone finds out is **operability**.
  They pair closely, and a finding that is really about detection belongs in operability.
- A missing index is **scale**. Nobody being able to see that the query got slower is
  **operability**.
- A scheduled job splits three ways: a failed run nobody notices is **operability**, runtime that
  grows with the table is **scale**, behavior when its dependency is down is **failure**. All three
  can be true of one job. Report each aspect once, in its own lens.
- A race splits three ways: reachable by one user acting alone is **bug**, needs two concurrent
  actors and the point is contention is **scale**, needs two actors and the point is that a write
  vanished without trace is **durability**.
- Retention splits three ways: what it costs to keep is **cost**, what is irrecoverably lost by
  shortening it is **durability**, what should not still be held at all is **security**. Check
  durability and operability before recommending a shorter window, because retention is also how
  incidents get diagnosed.
- Orphaned stored objects are **durability** when the concern is the broken reference and **cost**
  when the concern is the bill.
- A policy that returns the wrong rows is **security**. The same policy being expensive per row is
  **scale**.

When a finding is genuinely two lenses, report it once in the lens whose fix would be written
first, and cross reference from the other by finding ID. Never count the same win twice; a report
that inflates its own value is the fastest way to lose the reader.
