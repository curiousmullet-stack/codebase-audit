#!/usr/bin/env python3
"""Compute WCAG contrast ratios for whatever color tokens a project actually defines.

There is no palette in this file. It does not know what your tokens are called, how many
themes you have, or which color format you write them in. It reads the stylesheet, finds
the custom properties, resolves var() chains, works out which pairs are meant to sit on
top of each other from their names, and computes the arithmetic.

Contrast is arithmetic, not opinion. A finding that eyeballs a contrast failure is not a
finding. Every contrast claim in an audit ships a computed ratio and the two resolved
colors it came from, which is what this prints.

    python3 contrast.py src/index.css
    python3 contrast.py src/styles/*.css --pair brand-ink:brand-paper
    python3 contrast.py theme.css --list          # just dump the resolved tokens
    python3 contrast.py theme.css --strict        # unresolved tokens are failures too

Formats understood: #hex (3, 4, 6 or 8 digit), rgb()/rgba(), hsl()/hsla(), a bare
"H S% L%" triple with optional "/ alpha" (the shadcn convention), oklch(), and the CSS
named colors in common use. var() references are followed, including across themes, with
cycle detection. Anything it cannot resolve is REPORTED, never silently skipped, because
a checker that quietly drops half the palette produces a clean run that means nothing.

Exit 0 when every discovered pair passes, 1 when any pair fails, 2 on usage error.
"""
import argparse
import math
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Color parsing
# ---------------------------------------------------------------------------

NAMED = {
    "black": (0, 0, 0), "white": (255, 255, 255), "red": (255, 0, 0),
    "green": (0, 128, 0), "blue": (0, 0, 255), "gray": (128, 128, 128),
    "grey": (128, 128, 128), "silver": (192, 192, 192), "maroon": (128, 0, 0),
    "olive": (128, 128, 0), "lime": (0, 255, 0), "aqua": (0, 255, 255),
    "teal": (0, 128, 128), "navy": (0, 0, 128), "fuchsia": (255, 0, 255),
    "purple": (128, 0, 128), "yellow": (255, 255, 0), "orange": (255, 165, 0),
    "transparent": None,
}

NUM = r"[-+]?[\d.]+(?:e[-+]?\d+)?"


def _clamp255(v):
    return max(0, min(255, int(round(v))))


def hsl_to_rgb(h, s, l):
    h, s, l = h % 360, max(0.0, min(1.0, s / 100.0)), max(0.0, min(1.0, l / 100.0))
    c = (1 - abs(2 * l - 1)) * s
    x = c * (1 - abs((h / 60.0) % 2 - 1))
    m = l - c / 2
    r, g, b = [(c, x, 0), (x, c, 0), (0, c, x),
               (0, x, c), (x, 0, c), (c, 0, x)][int(h // 60) % 6]
    return tuple(_clamp255((v + m) * 255) for v in (r, g, b))


def oklch_to_rgb(L, C, H):
    """OKLCh to sRGB. L may arrive as 0..1 or as a percentage already divided out."""
    hr = math.radians(H)
    a, b = C * math.cos(hr), C * math.sin(hr)
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    lin = (
        +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
    )
    def enc(v):
        v = max(0.0, min(1.0, v))
        return 1.055 * (v ** (1 / 2.4)) - 0.055 if v > 0.0031308 else 12.92 * v
    return tuple(_clamp255(enc(v) * 255) for v in lin)


def parse_color(value):
    """Return (r, g, b) or None. Raises ValueError with a reason when it cannot parse."""
    v = value.strip().rstrip(";").strip()
    if not v:
        raise ValueError("empty value")

    low = v.lower()
    if low in NAMED:
        got = NAMED[low]
        if got is None:
            raise ValueError("transparent has no contrast")
        return got

    # #rgb #rgba #rrggbb #rrggbbaa
    m = re.fullmatch(r"#([0-9a-fA-F]{3,8})", v)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h[:3])
        elif len(h) in (6, 8):
            h = h[:6]
        else:
            raise ValueError(f"odd hex length: #{m.group(1)}")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

    # rgb() / rgba(), comma or space separated
    m = re.fullmatch(rf"rgba?\(\s*({NUM})%?[\s,]+({NUM})%?[\s,]+({NUM})%?\s*(?:[,/].*)?\)",
                     v, re.I)
    if m:
        parts = []
        for raw in m.groups():
            f = float(raw)
            parts.append(_clamp255(f * 2.55) if "%" in v and f <= 100 and "." not in raw and False else _clamp255(f))
        return tuple(parts)

    # hsl() / hsla()
    m = re.fullmatch(rf"hsla?\(\s*({NUM})(?:deg)?[\s,]+({NUM})%[\s,]+({NUM})%\s*(?:[,/].*)?\)",
                     v, re.I)
    if m:
        return hsl_to_rgb(float(m.group(1)), float(m.group(2)), float(m.group(3)))

    # oklch()
    m = re.fullmatch(rf"oklch\(\s*({NUM})%?\s+({NUM})%?\s+({NUM})(?:deg)?\s*(?:/.*)?\)", v, re.I)
    if m:
        L = float(m.group(1))
        if "%" in v.split()[0] or L > 1.5:
            L = L / 100.0
        C = float(m.group(2))
        if C > 1.0:            # a percentage form of chroma
            C = C / 100.0 * 0.4
        return oklch_to_rgb(L, C, float(m.group(3)))

    # Bare "H S% L%" triple, the convention where the stylesheet wraps it in hsl() at use.
    m = re.fullmatch(rf"({NUM})\s+({NUM})%\s+({NUM})%(?:\s*/.*)?", v)
    if m:
        return hsl_to_rgb(float(m.group(1)), float(m.group(2)), float(m.group(3)))

    # Bare "R G B" triple, the same convention for rgb().
    m = re.fullmatch(rf"({NUM})\s+({NUM})\s+({NUM})(?:\s*/.*)?", v)
    if m:
        vals = [float(g) for g in m.groups()]
        if all(0 <= x <= 255 for x in vals) and any(x > 1 for x in vals):
            return tuple(_clamp255(x) for x in vals)

    if "color-mix" in low or "light-dark" in low:
        raise ValueError("computed at render time, cannot be resolved statically")
    raise ValueError(f"unrecognized color syntax: {v[:60]}")


# ---------------------------------------------------------------------------
# Stylesheet parsing
# ---------------------------------------------------------------------------

DECL = re.compile(r"--([\w-]+)\s*:\s*([^;}]+)")
VAR = re.compile(r"var\(\s*--([\w-]+)\s*(?:,\s*([^)]*))?\)")


def strip_comments(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def blocks(css):
    """Yield (selector, body) for every brace block, matching braces properly.

    A regex that stops at the first closing brace truncates any block containing a
    nested rule or a media query, which silently drops most of a modern stylesheet.
    """
    css = strip_comments(css)
    i, n = 0, len(css)
    while i < n:
        j = css.find("{", i)
        if j < 0:
            return
        selector = css[i:j]
        # Drop anything before the last statement terminator: a preceding statement
        # at-rule such as "@tailwind base;" is not part of this block's selector.
        for stop in (";", "}"):
            cut = selector.rfind(stop)
            if cut >= 0:
                selector = selector[cut + 1:]
        selector = re.sub(r"\s+", " ", selector.replace("\n", " ")).strip()
        depth, k = 1, j + 1
        while k < n and depth:
            if css[k] == "{":
                depth += 1
            elif css[k] == "}":
                depth -= 1
            k += 1
        body = css[j + 1:k - 1]
        if selector and not selector.startswith("@"):
            yield selector, body
        elif selector.startswith("@"):
            # Descend into at-rules so tokens inside a media or layer block are found.
            for s, b in blocks(body):
                # Name the block by its own selector. An at-rule wrapper such as
                # @layer or @media is context, not identity, and folding it into the
                # name stops :root from being recognized as the base theme.
                yield s, b
        i = k


def collect(paths):
    """Return {theme_selector: {token: raw_value}} across every input file."""
    themes = {}
    for p in paths:
        css = Path(p).read_text(encoding="utf-8", errors="replace")
        for selector, body in blocks(css):
            found = {}
            # Only take declarations at this block's own level, not from nested blocks.
            flat = re.sub(r"\{[^{}]*\}", "", body)
            for name, value in DECL.findall(flat):
                found[name] = value.strip()
            if found:
                themes.setdefault(selector, {}).update(found)
    return themes


def base_theme(themes):
    """The theme other themes fall back to: the root selector, else the largest."""
    for want in (":root", "html", ":host", "*"):
        for sel in themes:
            parts = [p.strip() for p in sel.split(",")]
            if want in parts:
                return sel
    return max(themes, key=lambda s: len(themes[s])) if themes else None


def resolve(token, theme, themes, base, seen=None):
    """Resolve one token to (r,g,b). Raises ValueError with a reason."""
    seen = seen or set()
    key = (theme, token)
    if key in seen:
        raise ValueError(f"var() cycle at --{token}")
    seen.add(key)

    raw = themes.get(theme, {}).get(token)
    if raw is None and base:
        raw = themes.get(base, {}).get(token)
    if raw is None:
        raise ValueError("not defined in this theme or the base theme")

    # Check for a function we cannot compute BEFORE following var(). Otherwise a
    # color-mix() containing a var() silently resolves to the unmixed color, which is
    # a confident wrong answer, and those are worse than a reported gap.
    low = raw.lower()
    for fn in ("color-mix(", "light-dark(", "image(", "gradient("):
        if fn in low:
            raise ValueError(f"{fn.rstrip('(')}() is computed at render time,"
                             " cannot be resolved statically")

    m = VAR.search(raw)
    if m:
        inner = raw[:m.start()].strip() + raw[m.end():].strip()
        try:
            return resolve(m.group(1), theme, themes, base, seen)
        except ValueError:
            fallback = (m.group(2) or "").strip()
            if fallback:
                return parse_color(fallback)
            if inner:
                return parse_color(inner)
            raise
    return parse_color(raw)


# ---------------------------------------------------------------------------
# Contrast
# ---------------------------------------------------------------------------

def luminance(rgb):
    def ch(v):
        v /= 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = map(ch, rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def hexs(rgb):
    return "#%02x%02x%02x" % rgb


# ---------------------------------------------------------------------------
# Pair discovery. No palette is assumed; pairs come from the token names.
# ---------------------------------------------------------------------------

FG_SUFFIXES = ("-foreground", "-fg", "-text", "-content", "-ink")
FG_PREFIXES = ("on-",)
SURFACE_WORDS = ("background", "bg", "surface", "card", "popover", "panel", "sheet",
                 "canvas", "paper", "base", "muted", "subtle", "elevated", "overlay")
CONTROL_WORDS = ("border", "input", "ring", "outline", "divider", "separator", "focus",
                 "stroke", "track", "handle")
STATUS_WORDS = ("primary", "secondary", "accent", "destructive", "danger", "error",
                "warning", "caution", "success", "positive", "negative", "info",
                "critical", "brand", "link")


def _looks_like(name, words):
    parts = set(re.split(r"[-_]", name))
    return any(w in parts or name == w or name.startswith(w + "-") or name.endswith("-" + w)
               for w in words)


def _fg_base(name):
    """If this token names a foreground, return the token it sits on, else None."""
    for suf in FG_SUFFIXES:
        if name.endswith(suf) and name != suf.lstrip("-"):
            return name[: -len(suf)]
    for pre in FG_PREFIXES:
        if name.startswith(pre):
            return name[len(pre):]
    return None


def _is_fg(name):
    return _fg_base(name) is not None or name in ("foreground", "fg", "text", "ink")


def _is_primitive(name):
    """A token like brand-600 or slate-50 is a raw palette entry, not a semantic role.

    Primitives are still resolved and still usable with --pair. They are kept out of
    automatic pairing because a palette tier crossed with every surface produces a
    large number of pairs that nothing in the product ever puts together.
    """
    tail = name.rsplit("-", 1)[-1]
    return tail.isdigit()


def discover_pairs(tokens):
    """Return [(fg, bg, required_ratio, why)] from naming convention alone.

    Three rules, in order of how much they can be trusted:

      1. A token that names a foreground sits on its base. This is the strongest
         signal there is and it covers every convention that spells the relationship
         in the name at all.
      2. Generic text, meaning a foreground whose base is a surface or which has no
         base, can land on any surface, so it is checked against all of them.
      3. Controls and status fills are checked against surfaces at the non text
         threshold, because a warning that cannot be told apart from the panel it
         sits on has stopped being a warning.

    A foreground token is never treated as a surface. That mistake produces pairs
    like "foreground on card-foreground", which is noise, and enough of it will bury
    the real failures.
    """
    names = set(tokens)
    pairs = {}

    def add(fg, bg, need, why):
        if fg == bg:
            return
        k = (fg, bg)
        if k not in pairs or need > pairs[k][0]:
            pairs[k] = (need, why)

    surfaces = sorted(n for n in names
                      if _looks_like(n, SURFACE_WORDS) and not _is_fg(n) and not _is_primitive(n))

    # 1. Explicit pairing convention.
    for n in sorted(names):
        base = _fg_base(n)
        if base and base in names:
            add(n, base, 4.5, "paired by name")

    # 2. Generic text against every surface.
    for t in sorted(n for n in names if _is_fg(n) and not _is_primitive(n)):
        base = _fg_base(t)
        if base is None or base in surfaces:
            for s in surfaces:
                add(t, s, 4.5, "text on surface")

    # 3. Controls and focus indicators.
    for c in sorted(n for n in names if _looks_like(n, CONTROL_WORDS) and not _is_fg(n) and not _is_primitive(n)):
        for s in surfaces:
            add(c, s, 3.0, "non text control")

    # 4. Status and accent fills.
    for st in sorted(n for n in names
                     if _looks_like(n, STATUS_WORDS) and not _is_fg(n) and not _is_primitive(n)):
        for s in surfaces:
            add(st, s, 3.0, "status fill on surface")

    return [(fg, bg, need, why) for (fg, bg), (need, why) in sorted(pairs.items())]


# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("css", nargs="+", help="one or more stylesheets defining color tokens")
    ap.add_argument("--pair", action="append", default=[], metavar="FG:BG[:RATIO]",
                    help="add a pair the naming convention missed; repeatable")
    ap.add_argument("--only", action="append", default=[], metavar="SELECTOR",
                    help="restrict to themes whose selector contains this; repeatable")
    ap.add_argument("--list", action="store_true", help="print resolved tokens and stop")
    ap.add_argument("--strict", action="store_true",
                    help="treat an unresolvable token as a failure")
    ap.add_argument("--max-pairs", type=int, default=400,
                    help="guard against a combinatorial explosion (default 400)")
    args = ap.parse_args()

    themes = collect(args.css)
    if not themes:
        print("No custom properties found. Check the path, and check that colors are")
        print("declared as custom properties rather than inline in rules.", file=sys.stderr)
        return 2

    base = base_theme(themes)
    selected = [s for s in themes
                if not args.only or any(o in s for o in args.only)]
    if base and base not in selected:
        selected.insert(0, base)

    print()
    print(f"  {len(themes)} theme block(s) found. Base theme: {base}")
    for s in sorted(themes, key=lambda x: -len(themes[x])):
        print(f"    {len(themes[s]):3d} tokens   {s[:70]}")

    if args.list:
        for s in selected:
            print(f"\n=== {s} ===")
            for t in sorted(themes[s]):
                try:
                    print(f"  --{t:28s} {hexs(resolve(t, s, themes, base))}   {themes[s][t]}")
                except ValueError as e:
                    print(f"  --{t:28s} UNRESOLVED   {e}")
        return 0

    # Union of token names across selected themes, so a token defined only in one theme
    # is still checked there. A one sided token is a real defect: anything depending on
    # it in the theme that lacks it gets an invalid color.
    all_names = set()
    for s in selected:
        all_names |= set(themes[s])
    pairs = discover_pairs(all_names)

    for spec in args.pair:
        bits = spec.split(":")
        if len(bits) not in (2, 3):
            print(f"bad --pair {spec}, want FG:BG or FG:BG:RATIO", file=sys.stderr)
            return 2
        need = float(bits[2]) if len(bits) == 3 else 4.5
        pairs.append((bits[0], bits[1], need, "requested"))

    if len(pairs) > args.max_pairs:
        print(f"\n  {len(pairs)} pairs discovered, above the guard of {args.max_pairs}.")
        print("  Narrow with --only, or raise --max-pairs deliberately.")
        return 2

    fails = unresolved = checked = 0
    one_sided = []

    for theme in selected:
        print(f"\n=== {theme} ===")
        rows = []
        for fg, bg, need, why in pairs:
            in_theme = fg in themes[theme] or bg in themes[theme]
            try:
                a = resolve(fg, theme, themes, base)
                b = resolve(bg, theme, themes, base)
            except ValueError as e:
                if in_theme:
                    unresolved += 1
                    rows.append(("SKIP", 0.0, need, fg, bg, f"{e}", why))
                continue
            checked += 1
            r = ratio(a, b)
            ok = r >= need
            if not ok:
                fails += 1
            rows.append(("PASS" if ok else "FAIL", r, need, fg, bg,
                         f"{hexs(a)} on {hexs(b)}", why))

        for status, r, need, fg, bg, detail, why in sorted(rows, key=lambda x: (x[0] != "FAIL", x[1])):
            if status == "SKIP":
                print(f"  SKIP        --{fg} / --{bg}: {detail}")
            else:
                print(f"  {status} {r:6.2f}  (need {need:.1f})  --{fg} on --{bg}"
                      f"   {detail}   [{why}]")

        # One sided tokens: defined here and not in the base, or the reverse.
        if base and theme != base:
            only_here = set(themes[theme]) - set(themes[base])
            if only_here:
                one_sided.append((theme, "defined only here", sorted(only_here)))

    broken = []
    for theme in selected:
        for t in sorted(themes[theme]):
            try:
                resolve(t, theme, themes, base)
            except ValueError as e:
                broken.append((theme, t, str(e)))
    if broken:
        print("\n=== tokens that could not be resolved ===")
        print("  Reported rather than skipped. A checker that quietly drops part of the")
        print("  palette produces a clean run that means nothing.")
        for theme, t, why in broken:
            print(f"  {theme[:36]:36s} --{t:24s} {why}")
        unresolved += len(broken)

    if one_sided:
        print("\n=== one sided tokens ===")
        print("  A token that exists in one theme and not another is a real defect: anything")
        print("  referencing it in the theme that lacks it resolves to nothing.")
        for theme, kind, names in one_sided:
            print(f"  {theme[:40]}: {kind}: {', '.join('--' + n for n in names[:12])}"
                  + (" ..." if len(names) > 12 else ""))

    print()
    print(f"  {checked} pair(s) checked, {fails} failure(s), {unresolved} unresolvable.")
    if unresolved:
        print("  Unresolvable tokens are reported, not skipped silently. Resolve them by hand")
        print("  or with --pair before claiming the palette passes.")
    print()

    if fails:
        return 1
    if unresolved and args.strict:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
