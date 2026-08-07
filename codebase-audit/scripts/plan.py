#!/usr/bin/env python3
"""Compute the agent budget for an audit run, and say how long it will look like nothing.

Multi-agent audits stall for one boring reason: they ask for far more agents than the
runtime will run at once, so most of the fleet sits in a queue while the user watches
silence and assumes it has hung. This prints the fan out, the number of waves it will
take at the real concurrency limit, and refuses to plan a run that exceeds the ceiling.

    python3 plan.py --files 812 --dimensions 14
    python3 plan.py --files 812 --dimensions 14 --concurrency 8 --ceiling 40

Exit 0 when the plan fits, 1 when it does not and the run should be split.
"""
import argparse
import math
import sys

# A finder needs enough files to be worth its own agent. Below this, dimensions merge.
FILES_PER_FINDER = 8
MIN_FINDERS = 3
VERIFIERS_PER_DIMENSION = 3
SECOND_ROUND_FRACTION = 0.25
# Rough wall clock for one agent doing one dimension of real reading, in minutes.
MINUTES_PER_WAVE = 4


def plan(files, dimensions, concurrency, ceiling):
    out = {}

    # Finders. A lens with more dimensions than the corpus can feed merges the smallest.
    supportable = max(MIN_FINDERS, files // FILES_PER_FINDER)
    finders = min(dimensions, supportable)
    out["finders"] = finders
    out["merged"] = dimensions - finders

    # Verifiers. Worst case every dimension produces candidates; a dimension that returns
    # nothing spends nothing, so this is a ceiling rather than a forecast.
    verifiers = finders * VERIFIERS_PER_DIMENSION
    out["verifiers_max"] = verifiers

    orient = 1
    critic = 1
    first_round = orient + finders + verifiers + critic
    second = math.ceil(first_round * SECOND_ROUND_FRACTION)
    total = first_round + second

    out["orient"] = orient
    out["critic"] = critic
    out["first_round"] = first_round
    out["second_round_cap"] = second
    out["total_max"] = total

    out["waves"] = math.ceil(total / concurrency) if concurrency > 0 else 0
    out["minutes_est"] = out["waves"] * MINUTES_PER_WAVE
    out["fits"] = total <= ceiling
    return out


def main():
    ap = argparse.ArgumentParser(description="Agent budget for one audit lens.")
    ap.add_argument("--files", type=int, required=True,
                    help="file count in the corpus AFTER exclusions")
    ap.add_argument("--dimensions", type=int, required=True,
                    help="number of dimensions in the chosen lens")
    ap.add_argument("--concurrency", type=int, default=16,
                    help="how many agents the runtime will actually run at once (default 16)")
    ap.add_argument("--ceiling", type=int, default=80,
                    help="hard cap on total agents for one run (default 80). Lower it if your\n                         runtime caps workflow size, and it will tell you to split instead")
    args = ap.parse_args()

    if args.files < 1 or args.dimensions < 1:
        print("files and dimensions must both be at least 1", file=sys.stderr)
        return 2

    p = plan(args.files, args.dimensions, args.concurrency, args.ceiling)

    print()
    print(f"  corpus                {args.files} files")
    print(f"  lens dimensions       {args.dimensions}")
    print()
    print(f"  phase 0  orient       {p['orient']}")
    print(f"  phase 1  finders      {p['finders']}"
          + (f"   ({p['merged']} dimension(s) merged: too few files to justify their own agent)"
             if p["merged"] else ""))
    print(f"  phase 2  verifiers    {p['verifiers_max']} at most"
          f"   ({VERIFIERS_PER_DIMENSION} per dimension that finds anything)")
    print(f"  phase 3  critic       {p['critic']}")
    print(f"  phase 4  second round {p['second_round_cap']} at most   (one round only, then stop)")
    print(f"  {'-' * 52}")
    print(f"  total                 {p['total_max']} at most   (ceiling {args.ceiling})")
    print()
    print(f"  at {args.concurrency} concurrent, that is {p['waves']} wave(s),"
          f" roughly {p['minutes_est']} minutes of real work.")
    print("  Log the start of every wave. A long run with no output is indistinguishable")
    print("  from a hung one, and a user watching silence will kill a healthy run.")
    print()

    if not p["fits"]:
        over = p["total_max"] - args.ceiling
        print(f"  OVER CEILING by {over} agents.")
        print("  Do not raise the ceiling to make this go away. Either split the run by file")
        print("  set, which is two runs over disjoint halves of the corpus and one merged")
        print("  report, or drop the dimensions least relevant to this codebase and record")
        print("  the drop in SCOPE.md. Both beat one run whose fleet spends its life queued.")
        print()
        return 1

    print("  Plan fits. Partition finders by FILE, not by finding, and give each a disjoint set.")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
