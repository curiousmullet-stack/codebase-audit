# codebase-audit

A skill that runs a rigorous multi-agent audit of a codebase through one of eleven lenses, where
every candidate finding is adversarially verified by three independent reviewers before it reaches
the report.

It is deliberately generic. Nothing in it is tied to a particular stack, framework or repository,
and it does not depend on any document living inside the code being audited.

## Why it exists

Automated sweeps are easy to run and hard to trust. Run one without verification and a meaningful
fraction of what comes back turns out to be already fixed, already handled by a library, or a
plain misreading. Every wrong finding costs the reader an afternoon and a little of their trust.

So the machinery here spends most of its budget on doubt rather than discovery:

- Finders are told their default posture is doubt.
- Every candidate faces three independent reviewers on a two-of-three refutation rule.
- Nothing reaches the report without an exact `file:line` and real quoted code.
- Measured quantities are measured and cited, or declared absent. Never estimated.
- Few true findings beat many plausible ones.

The audit is assessment only. It reads a static snapshot, probes nothing live, and does not edit
the code it is auditing.

## The eleven lenses

| Lens | The question it asks | ID prefix | Dimensions |
|---|---|---|---|
| `security` | Who can abuse this? | `SEC` | 12 |
| `bug` | What is simply wrong? | `BUG` | 14 |
| `durability` | What does this lose, and never mention? | `DUR` | 14 |
| `failure` | What happens when something it depends on is down? | `FAIL` | 15 |
| `scale` | What is correct once, and wrong a thousand times? | `SCL` | 14 |
| `buffering` | What makes the user wait? | `BUF` | 12 |
| `operability` | When this breaks at 3am, who finds out? | `OPS` | 14 |
| `cost` | What am I paying for while nobody is using it? | `COST` | 12 |
| `change-cost` | What will be dangerous to touch in six months? | `CHG` | 14 |
| `product` | What is here that nobody uses? | `PROD` | 11 |
| `ux-ui` | What is correct, and still fails the person using it? | `UX` | 8 |

The lenses do not overlap, which is the point. An audit that tries to find everything finds
nothing in particular and cannot be verified. The boundaries between lenses are documented in
`codebase-audit/references/LENSES.md`, and they matter: most bad findings in this family are
findings filed under the wrong lens, where the verification panel is not tuned to catch them.

## Layout

```
codebase-audit/
├── SKILL.md                   the entry point: routing, steps, non-negotiable rules
├── references/
│   ├── METHOD.md              the shared machinery, applies to all eleven lenses
│   └── LENSES.md              per-lens dimensions, verification angles, boundaries
└── scripts/
    ├── plan.py                agent budget arithmetic, run before the fan out
    └── contrast.py            WCAG contrast ratios from a stylesheet (ux-ui lens)
```

`METHOD.md` is the source of truth for everything that is not lens specific: corpus rules, agent
budget, the verification panel, the severity rubric, the output format and the degraded modes.

## Install

Build the packaged skill and install it in the client of your choice:

```sh
./build.sh          # writes dist/codebase-audit.skill
```

A `.skill` file is a zip archive containing a single top-level `codebase-audit/` directory. Clients
that accept skill uploads will take the file directly. Clients that read skills from a directory
can point at the `codebase-audit/` folder in this repo, or symlink it:

```sh
ln -s "$PWD/codebase-audit" ~/.claude/skills/codebase-audit
```

## Use

```
codebase-audit <lens>     run one lens. This is the normal case.
codebase-audit all        run every lens in sequence. Very large; confirm before starting.
codebase-audit            print the lens table and ask which one.
```

A run delivers `<LENS>_AUDIT_<YYYY-MM-DD>/` containing:

- `AUDIT.md`: the report
- `findings.jsonl`: one JSON object per finding, for tooling
- `SCOPE.md`: corpus checksum, file count, every exclusion, and anything the run could not reach

plus a refreshed `<LENS>_AUDIT_RUNBOOK.md`. Successive runs read the previous audit directory so
finding numbers continue, accepted findings are not re-reported, and regressions against prior IDs
are called out.

## The scripts

Both are standalone Python 3, no dependencies.

```sh
# Agent budget for one lens. Exits 1 when the plan exceeds the ceiling and should be split.
python3 codebase-audit/scripts/plan.py --files 812 --dimensions 14
python3 codebase-audit/scripts/plan.py --files 812 --dimensions 14 --concurrency 8 --ceiling 40

# WCAG contrast, computed rather than eyeballed. Exits 1 when any pair fails.
python3 codebase-audit/scripts/contrast.py src/index.css
python3 codebase-audit/scripts/contrast.py theme.css --list
python3 codebase-audit/scripts/contrast.py src/styles/*.css --pair brand-ink:brand-paper --strict
```

`contrast.py` carries no palette. It reads the stylesheet, finds the custom properties, resolves
`var()` chains across themes with cycle detection, and reports what it could not resolve instead
of silently dropping it. A checker that quietly skips half the palette produces a clean run that
means nothing.

## Contributing

Adding a lens means adding its dimensions, its two lens-specific verification angles, its ranking
rule, its prerequisites and its boundaries against the neighbouring lenses to `LENSES.md`, then
adding its row to the tables in `SKILL.md`. The shared machinery in `METHOD.md` should not need to
change; if it does, the new lens is probably two lenses.

Delivered files are US English with zero em-dashes.

## Licence

MIT. See [LICENSE](LICENSE).
