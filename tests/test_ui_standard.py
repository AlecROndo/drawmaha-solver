"""The site moves the way web/DESIGN.md says it does, on every stylesheet.

The standard has a mechanical half — which curve, how long, what a press
does, what reduced motion keeps — and this is where it is enforced, because
the next edit to a minified `<style>` block or a copied theme is exactly the
kind of thing a reviewer reads past. What is checked, per stylesheet:

- the motion tokens exist in every `:root` and hold the standard's values;
- no `transition: all`, no `ease-in`, and no hard-coded curve outside the
  tokens except in a figure that is allowlisted with its reason;
- nothing in the chrome runs over 300 ms, and only `transform`/`opacity`
  move, with the same allowlist for the figures that are the exception;
- every pressable has a press (`translateY(1px)` on `:active`, with
  `transform` in its transition), and no press moves by anything else; the
  archived Cover keeps the press it was built with, a scale of 0.95 to 0.98;
- the colours keep their jobs: the accent is never an action's ink, the
  three actions are told apart, and every ink reads at 4.5:1 on its ground;
- a hover that moves something is gated behind `(hover: hover)`;
- the reduced-motion block exists, is not the nuclear `* { none }`, turns
  off every pressable's press by name, and names every rule that pulses
  (`animation`) or travels (a `transform` transition that is not the press).

Durations are read as every `<n>s` / `<n>ms` in a declaration, delays
included: a 300 ms delay is a wait the user feels just as a 300 ms slide is.

The static pages link the apps' theme (`/theme.css`), so a page is read as its
inline `<style>` blocks plus the theme; the archived Cover still inlines the
old chrome and is read alone.

Adding motion that breaks a rule on purpose means adding its selector to
`EXPLANATORY` with a one-line reason, the way the existing ones are.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"

APPS = ("rung0-viz", "rung1-viz", "rung2-viz", "rung3-viz", "solver-viz")
PAGES = ("rules.html", "benchmarks.html", "releases.html", "wiki.html", "cover.html")

TOKENS = ("--ease-out", "--ease-in-out", "--t-press")
TOKEN_VALUES = {
    "--ease-out": "cubic-bezier(0.23,1,0.32,1)",
    "--ease-in-out": "cubic-bezier(0.77,0,0.175,1)",
    "--t-press": "120ms",
}
# The page change, the one piece of chrome over `MAX_UI_MS`: the new page coming up, and the old one letting go sooner.
PAGE_MS = {"--t-page": 460, "--t-page-out": 280}
# The archived Cover inlines the chrome of its day, its slower press included.
ARCHIVED_VALUES = {**TOKEN_VALUES, "--t-press": "160ms"}

MAX_UI_MS = 300
# How a press moves: one pixel down, the way a key does.
PRESS = "translateY(1px)"
# The archived Cover's press is a scale, and stays a small one.
ARCHIVED_PRESS_RANGE = (0.95, 0.98)

# Selectors whose motion is explanatory rather than chrome: a figure drawing
# itself, a section arriving on scroll, a status pulse. Each is allowed to
# exceed 300 ms, to own a curve, or to animate a layout property — and each
# says why. A key is found inside the rule's selector at a selector boundary
# on both sides, so `.c-draw` covers `.c-draw.on` but not `.c-drawer`. An
# entry must still match a rule that moves; the first test below refuses a
# ghost.
EXPLANATORY = {
    ".live i": "the archived Cover's live dot, a 2 s constant pulse",
    ".st::before": "the archived Cover's in-progress dot pulse on its ladder",
    ".c-draw": "a chart drawing its lines once as it comes into view, 700 ms",
    ".rungs-menu": "the old chrome's Rungs menu animates width on purpose; only the archived Cover still inlines it",
}

# The arrival: the one entrance every page plays. Opacity only, so nothing in
# the chrome moves on load; one-shot; the ease-out token; under the 300 ms
# every other piece of chrome keeps, because a reader changes page often; and
# the same fade under reduced motion, because a fade is the gentler variant,
# not the thing to remove.
ARRIVAL = ("main", "footer")
ARRIVAL_MS = 260
# A conditional operator right before `<main`, across lines: how JSX renders a
# tag only sometimes (`{open && (` newline `<main`, `{x ? <main`, `: <main`).
# A `?` or `:` inside the tag's own attributes is after `<main` and does not
# match; `test_the_conditional_main_pattern_reads_jsx_conditionals` pins both
# sides.
CONDITIONAL_MAIN = re.compile(r"(&&|\?|:)\s*\(?\s*<main\b")

# Every pressable thing, per stylesheet. A pressable has `.x:active` with the
# press and `transform` in its base transition list.
PRESSABLES = {
    "theme": (".btn", ".navbtn", ".view", ".seg button", ".radios label", ".rail a"),
    # rung 0's switches are the theme's .seg and rung 1's unlock its .btn
    "rung0-viz": (),
    "rung1-viz": (),
    "rung2-viz": (".tl button.stn", ".next button", ".lockbtn"),
    # Learn and Play; the write-up's contents rail is the theme's .rail
    "rung3-viz": (".tool .act", ".tool .switch button", ".tool .sorts button", ".tool .textbtn", ".tool .menu button", ".tool .box", ".tool .close", ".tool .class", ".tool .fit", ".tool .pick", ".tool .vbox"),
    # the range interface: the score's chips, the header's controls, the filter
    # chips, the grid's cells, the ledger's rows, the ribbon's keys, the deck,
    # the grid's headers where they filter (the one-window layouts), and the
    # hand so far's steps, options, board cards and picker cards
    "solver-viz": (".score .act", ".hbtn", ".cell", ".lrow", ".key", ".dcard", ".axbtn", ".sofar .tok", ".sofar .opt", ".sofar .bp", ".sofar .pk"),
    # the pages read their chrome from the linked theme; the Cover, kept as an
    # archive, still inlines the old chrome and its Rungs menu
    "rules.html": (".btn", ".navbtn"),
    "benchmarks.html": (".btn", ".navbtn"),
    "releases.html": (".btn", ".navbtn", ".file"),
    # the wiki's tabs and both its rails are the theme's .view and .rail a
    "wiki.html": (".btn", ".navbtn", ".wk-card", ".wk-pager a"),
    "cover.html": (".btn", ".navbtn", ".rmain", ".racts a"),
}

# The tokens of the two looks the site left (the black field's `--yellow`,
# `--pink`, `--field`, `--ivory` and `--ox` pair; the paper theme's `--serif`):
# gone from every sheet but the archived Cover.
RETIRED_TOKENS = ("--yellow", "--pink", "--field", "--ivory", "--ox", "--ox-lit", "--serif")
ARCHIVED = ("cover.html",)


# ---------------------------------------------------------------- the CSS


THEME_LINK = 'href="/theme.css"'
# The sheet the three small games share; rung 0 keeps it, rungs 1 and 2 import it.
BENCH = WEB / "rung0-viz" / "src" / "bench" / "bench.css"
BENCH_READERS = ("rung1-viz", "rung2-viz")


def _sheets() -> dict[str, str]:
    """One sheet per app, plus the theme, plus what each static page is styled by.

    An app's sheet is every stylesheet under its `src/` but the shared theme,
    so a rule moved into a component's own file is still held to the standard.

    A page that links `/theme.css` (the build serves the apps' theme at that
    path) is read as its inline `<style>` blocks followed by the theme, so its
    tokens are found and its pressables resolve to the theme's rules. A page
    that still inlines its own chrome is read as its `<style>` blocks alone.
    """
    theme = (WEB / APPS[0] / "src" / "theme.css").read_text()
    sheets = {"theme": theme}
    for app in APPS:
        src = WEB / app / "src"
        own = sorted(path for path in src.rglob("*.css") if path.name != "theme.css")
        if app in BENCH_READERS:
            own.append(BENCH)
        assert src / "index.css" in own, f"{app} has no index.css"
        sheets[app] = "\n".join(path.read_text() for path in own)
    for page in PAGES:
        html = (WEB / "cover" / page).read_text()
        styles = re.findall(r"<style>(.*?)</style>", html, re.DOTALL)
        linked = THEME_LINK in html
        assert styles or linked, f"{page} has no <style> block and links no theme — the regex stopped matching"
        sheets[page] = "\n".join([*styles, theme] if linked else styles)
    return sheets


SHEETS = _sheets()


def _exempts(key: str, selector: str) -> bool:
    """Whether an `EXPLANATORY` key reaches a rule's selector.

    The key is found inside the selector at a selector boundary on both
    sides, so `.c-draw` reaches `.c-draw.on`, not `.c-drawer`.
    """
    return re.search(rf"(?<![\w-]){re.escape(key)}(?![\w-])", selector) is not None


class Rule:
    def __init__(self, media: str | None, selector: str, body: str) -> None:
        self.media = media
        self.selector = selector
        self.body = body

    def __repr__(self) -> str:
        return f"{self.media + ' ' if self.media else ''}{self.selector}"

    def declarations(self, prop: str) -> list[str]:
        """Values of `prop` (exact name, not a `prop-*` longhand)."""
        return [
            m.group(1).strip()
            for m in re.finditer(rf"(?:^|[;{{\s]){re.escape(prop)}\s*:\s*([^;}}]+)", self.body)
        ]

    @property
    def explanatory(self) -> bool:
        return any(_exempts(key, self.selector) for key in EXPLANATORY)


def _rules(css: str, keyframes: dict[str, str] | None = None) -> list[Rule]:
    """Every `selector { body }` with the @media it sits in, comments stripped.

    `@keyframes` blocks are not rules: their `from` / `to` / `50%` steps are
    kept aside in `keyframes` by name, so a reduced-motion check can read
    what a keyframe moves, and the duration that matters stays on the
    `animation` that uses it.
    """
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    out: list[Rule] = []
    frames = keyframes if keyframes is not None else {}

    def walk(s: str, media: str | None) -> None:
        i = 0
        while True:
            j = s.find("{", i)
            if j < 0:
                return
            head = s[i:j].strip()
            depth, k = 1, j + 1
            while depth:
                depth += (s[k] == "{") - (s[k] == "}")
                k += 1
            body = s[j + 1 : k - 1]
            if head.startswith(("@media", "@supports")):
                walk(body, head)
            elif head.startswith(("@keyframes", "@-webkit-keyframes")):
                frames[head.split()[-1]] = body
            else:
                out.append(Rule(media, head, body))
            i = k

    walk(css, None)
    assert out, "no rules parsed — the tokenizer stopped matching"
    return out


KEYFRAMES: dict[str, dict[str, str]] = {name: {} for name in SHEETS}
RULES = {name: _rules(css, KEYFRAMES[name]) for name, css in SHEETS.items()}


def _reduced(rule: Rule) -> bool:
    """Inside `@media (prefers-reduced-motion: reduce)`, not `no-preference`."""
    return bool(rule.media and re.search(r"prefers-reduced-motion\s*:\s*reduce", rule.media))


def _durations_ms(value: str) -> list[float]:
    """Every `<n>s` / `<n>ms` in a transition or animation value, in ms."""
    out = []
    for num, unit in re.findall(r"(\d*\.?\d+)(ms|s)\b", value):
        out.append(float(num) * (1 if unit == "ms" else 1000))
    return out


def _motion_values(rule: Rule) -> list[str]:
    values = []
    for prop in ("transition", "animation", "transition-duration", "animation-duration"):
        values.extend(rule.declarations(prop))
    return values


# ------------------------------------------------------------ the allowlist


@pytest.mark.parametrize("key", sorted(EXPLANATORY))
def test_every_allowlisted_selector_names_a_rule_that_moves(key: str) -> None:
    """An entry that exempts nothing is a ghost, and a ghost hides the next real exception."""
    moving = [
        f"{name}: {rule!r}"
        for name, rules in RULES.items()
        for rule in rules
        if _exempts(key, rule.selector) and _motion_values(rule)
    ]
    assert moving, f"EXPLANATORY names {key!r}, which matches no rule that moves; delete the entry"


# ------------------------------------------------------------- the arrival


def _arrival_rules(name: str, reduced: bool) -> list[Rule]:
    """The rules of a sheet that name every `ARRIVAL` selector and animate."""
    return [
        r
        for r in RULES[name]
        if _reduced(r) is reduced
        and set(ARRIVAL) <= _parts(r.selector)
        and any(v.strip() != "none" for v in r.declarations("animation"))
    ]


def test_the_page_fades_in_once_on_arrival() -> None:
    """One theme rule fades `main` and `footer` in on arrival, and only fades them.

    Every surface renders one `main` under the still top bar (the generator's
    shell and the five apps' `App.tsx`), so the rule reaches the whole site
    from the theme. It is opacity only, so nothing in the chrome *moves* on
    load; it is one-shot, on the ease-out token, `ARRIVAL_MS` long;
    it fills `backwards`, never forwards, because `to` is the page's own state
    and an animation still filling keeps `main` a stacking context, under
    which nothing inside it could rise above the top bar; and under reduced
    motion the same selectors keep a fade-only keyframe rather than going
    dark, because the standard quiets by name and a fade is the gentler
    variant.
    """
    frames = KEYFRAMES["theme"]
    moving = "|".join(MOVING_IN_KEYFRAMES)
    for reduced in (False, True):
        rules = _arrival_rules("theme", reduced)
        where = "under reduced motion" if reduced else "in the chrome"
        assert rules, f"theme: no rule animates {ARRIVAL} {where}"
        for rule in rules:
            for value in rule.declarations("animation"):
                keyframe, loops = _animation_name_and_loops(value)
                assert not loops, f"theme: {rule!r} loops; the arrival plays once"
                assert "var(--ease-out)" in value, f"theme: {rule!r} does not read var(--ease-out)"
                assert _durations_ms(value) == [ARRIVAL_MS], (
                    f"theme: {rule!r} runs `{value}`; the arrival is {ARRIVAL_MS} ms with no delay"
                )
                assert not re.search(r"\b(forwards|both)\b", value), (
                    f"theme: {rule!r} fills forwards; `to` is the page's own state, so the arrival "
                    "ends and lets go (`backwards`)"
                )
                body = frames.get(keyframe)
                assert body is not None, f"theme: @keyframes {keyframe} is not defined in the theme"
                assert "opacity" in body, f"theme: @keyframes {keyframe} does not fade"
                assert not re.search(rf"(?:^|[;{{\s])({moving})\s*:", body), (
                    f"theme: @keyframes {keyframe} moves something; the arrival is opacity only"
                )


def test_a_page_change_is_one_movement_under_a_bar_that_holds_still() -> None:
    """The theme animates the way between two pages, and it is the one piece of chrome over 300 ms.

    Every page links the theme, so `@view-transition` there opts the whole site
    in. The bar is its own layer and does not animate; the page under it
    dissolves on the two page tokens, read by name so the durations test above
    cannot be passed by a longer literal; the picture of the change takes no
    press, so the new page is usable from its first frame; and under reduced
    motion the change is one 120 ms fade with nothing gliding.
    """
    assert re.search(r"@view-transition\s*\{\s*navigation:\s*auto;?\s*\}", SHEETS["theme"]), "theme: no page opts in to page changes"
    for token, ms in PAGE_MS.items():
        assert re.search(rf"{token}:\s*{ms}ms;", SHEETS["theme"]), f"theme: {token} is not {ms} ms (see web/DESIGN.md)"
    by_selector = {(sel, _reduced(r)): r for r in RULES["theme"] for sel in _parts(r.selector)}

    def animation(selector: str, reduced: bool = False) -> str:
        rule = by_selector.get((selector, reduced))
        assert rule is not None, f"theme: no rule for {selector}{' under reduced motion' if reduced else ''}"
        return " ".join(rule.declarations("animation"))

    assert "var(--t-page-out)" in animation("::view-transition-old(root)")
    assert "var(--t-page)" in animation("::view-transition-new(root)")
    assert animation("::view-transition-group(nav)").strip() == "none", "theme: the bar moves during a page change"
    assert "pointer-events: none" in " ".join(
        f"{k}: {v}" for r in RULES["theme"] if r.selector.strip() == "::view-transition" for k in ("pointer-events",) for v in r.declarations(k)
    ), "theme: the picture of a page change takes presses meant for the new page"
    for selector in ("::view-transition-old(root)", "::view-transition-new(root)"):
        assert _durations_ms(animation(selector, reduced=True)) == [120], f"theme: {selector} is not a 120 ms fade under reduced motion"
    assert animation("::view-transition-group(here)", reduced=True).strip() == "none", "theme: the rule glides under reduced motion"
    assert ".top" in {sel for r in RULES["theme"] if r.declarations("view-transition-name") == ["nav"] for sel in _parts(r.selector)}


@pytest.mark.parametrize("name", sorted(SHEETS))
def test_no_sheet_quiets_the_arrival(name: str) -> None:
    """No rule on `main` or `footer`, in any sheet or media block, sets the animation to `none`.

    The arrival test above finds a rule that animates and stops there; a later
    `animation: none` on the same selector, in the theme's reduced-motion
    block or in an app's own sheet (which loads after the theme and wins),
    would cut the fade without failing it. The fade is already the gentler
    variant, so nothing is allowed to switch it off.
    """
    for rule in RULES[name]:
        if not _parts(rule.selector) & set(ARRIVAL):
            continue
        for prop in ("animation", "animation-name"):
            for value in rule.declarations(prop):
                assert value.strip() != "none", (
                    f"{name}: {rule!r} sets `{prop}: none`; the arrival is kept, not quieted"
                )


def test_every_surface_renders_one_main_and_one_footer() -> None:
    """The premise of one theme rule: every surface has exactly one `main` and one `footer`.

    A tripwire over the source text, not a render: comments stripped, each
    surface's shell (an app's `App.tsx` with its `ui/site.tsx`; a static
    page) opens exactly one `<main` and one `<footer`, the `<main` carries no
    `key=`, and no conditional operator (`&&`, `?`, `:`) stands right before
    it, across lines, which is how JSX renders a tag conditionally. That is
    what the text can show. A second `main`, or a `main` inside a `footer`,
    would compound two fades; a keyed or conditional `main` would replay the
    fade on a view change. A `<main>` rendered by a child component would
    escape this test; the arrival test's docstring states the premise so a
    reader knows to keep it.
    """
    comments = re.compile(r"<!--.*?-->|/\*.*?\*/", re.DOTALL)
    shells = {page: (WEB / "cover" / page).read_text() for page in PAGES}
    for app in APPS:
        src = WEB / app / "src"
        shells[app] = (src / "App.tsx").read_text() + (src / "ui" / "site.tsx").read_text()
    for name, text in shells.items():
        text = comments.sub("", text)
        for t in ARRIVAL:
            found = re.findall(rf"<{t}\b", text)
            assert len(found) == 1, f"{name}: {len(found)} <{t}> tags; the arrival expects exactly one"
        assert not re.search(r"<main\b[^>]*\bkey=", text), (
            f"{name}: <main> is keyed, so React would remount it and replay the arrival"
        )
        hit = CONDITIONAL_MAIN.search(text)
        assert hit is None, (
            f"{name}: <main> is rendered conditionally (`{' '.join(hit.group(0).split())}`); "
            "it mounts once, always"
        )


@pytest.mark.parametrize(
    ("text", "conditional"),
    [
        ('{open && <main className="wrap">', True),
        ("{open && (\n        <main className=\"wrap\">", True),
        ("{ready ? (<main>", True),
        ("{x ? <main> : null}", True),
        (": <main>}", True),
        ('<main className="wrap">', False),
        ('<main data-q="a?b" href="/x?y=1">', False),
        ("<main className={`wrap rung3 on-${tab}`}>", False),
        ('<main className={tab === "play" ? "a" : "b"}>', False),
        ("return (\n    <>\n      <TopBar />\n\n      <main className=\"wrap\">", False),
    ],
)
def test_the_conditional_main_pattern_reads_jsx_conditionals(text: str, conditional: bool) -> None:
    """The probes behind `CONDITIONAL_MAIN`, kept so a later edit cannot loosen it unnoticed."""
    assert bool(CONDITIONAL_MAIN.search(text)) is conditional


# -------------------------------------------------------------- the tokens


@pytest.mark.parametrize("name", ["theme", *PAGES])
def test_the_motion_tokens_are_declared_and_agree(name: str) -> None:
    roots = [r for r in RULES[name] if r.selector == ":root"]
    assert roots, f"{name}: no :root block"
    body = " ".join(r.body for r in roots)
    for token in TOKENS:
        m = re.search(rf"{re.escape(token)}\s*:\s*([^;]+);", body)
        assert m, f"{name}: {token} is not declared in :root (see web/DESIGN.md)"
        got = re.sub(r"\s+", "", m.group(1))
        got = re.sub(r"(?<![\d.])\.(\d)", r"0.\1", got)  # .23 → 0.23
        want = (ARCHIVED_VALUES if name in ARCHIVED else TOKEN_VALUES)[token]
        assert got == want, f"{name}: {token} is {got}, the standard says {want}"


def test_retired_tokens_are_gone() -> None:
    """No sheet but the archived Cover names a token of a look the site left."""
    offenders = {}
    for name, css in SHEETS.items():
        if name in ARCHIVED:
            continue
        found = sorted(t for t in RETIRED_TOKENS if re.search(rf"{re.escape(t)}(?![\w-])", css))
        if found:
            offenders[name] = found
    assert not offenders, f"retired tokens still named: {offenders}"


# ------------------------------------------------------------ the colours

# Every ink the theme sets text in, with the grounds it is set on. Prose and
# links also stand on the tint (`--paper-2`); an action's name or a suit
# stands on the page or a card, and where a cell is tinted with the action's
# own ink its name is mixed darker (`.cell .dom` in the solver's sheet).
PROSE_INKS = ("--ink", "--ink-2", "--ink-3", "--accent")
MARK_INKS = ("--act-bet", "--act-call", "--act-check", "--act-fold", "--act-draw", "--act-pat", "--suit-red")
INK_GROUNDS = [(i, g) for i in PROSE_INKS for g in ("--paper", "--paper-2")] + [(i, "--paper") for i in MARK_INKS]
MIN_CONTRAST = 4.5


def _token_colours() -> dict[str, str]:
    """The theme's `:root` colours as `#rrggbb`, each `var()` followed to its value."""
    body = " ".join(r.body for r in RULES["theme"] if r.selector == ":root")
    raw = {m.group(1): m.group(2).strip() for m in re.finditer(r"(--[\w-]+)\s*:\s*([^;]+);", body)}

    def follow(value: str) -> str:
        m = re.fullmatch(r"var\((--[\w-]+)\)", value)
        return follow(raw[m.group(1)]) if m else value.lower()

    return {token: follow(value) for token, value in raw.items()}


def _luminance(colour: str) -> float:
    """WCAG relative luminance of a `#rrggbb` colour."""
    channels = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


@pytest.mark.parametrize(("ink", "ground"), INK_GROUNDS)
def test_every_ink_reads_on_its_ground(ink: str, ground: str) -> None:
    """Text set in a theme ink has at least 4.5:1 on each ground it is set on."""
    colours = _token_colours()
    lo, hi = sorted((_luminance(colours[ink]), _luminance(colours[ground])))
    ratio = (hi + 0.05) / (lo + 0.05)
    assert ratio >= MIN_CONTRAST, f"{ink} on {ground} is {ratio:.2f}:1; text needs {MIN_CONTRAST}:1"


def test_the_accent_is_not_an_action_and_the_actions_are_told_apart() -> None:
    """Blue is where you are and what you can follow; red, green and slate are what a hand does.

    Check and call share one ink on purpose (neither puts a raise in); every
    other pair of actions differs, and none of them is the accent.
    """
    colours = _token_colours()
    actions = {t: colours[t] for t in ("--act-bet", "--act-call", "--act-fold", "--act-draw", "--act-pat")}
    assert colours["--act-check"] == colours["--act-call"]
    assert len(set(actions.values())) == len(actions), f"two actions share an ink: {actions}"
    assert colours["--accent"] not in actions.values(), "an action is drawn in the accent"


# -------------------------------------------------------------- the card


# The theme's `.cardface` and every surface class that wears it. A card's
# rank is its own `<b>` and its pip its own `<i>`, both direct children.
CARD_CLASSES = (".cardface", ".cf", ".dcard", ".pcard", ".cardglyph", ".pc")
_CARD = "|".join(re.escape(c) for c in CARD_CLASSES)
# a card class (whole, so `.cf` is not `.cfx`), any further classes or
# pseudo-classes on the same element, then a *descendant* `b` or `i`
DESCENDANT_PIP = re.compile(rf"(?:{_CARD})(?![\w-])[\w.:()-]*\s+[bi](?![\w-])")


@pytest.mark.parametrize("name", sorted(SHEETS))
def test_a_card_reaches_only_its_own_rank_and_pip(name: str) -> None:
    """Every rank or pip rule on a card is `card > b` / `card > i`, never `card b`.

    A descendant selector would reach every `<b>` and `<i>` a surface nests
    inside a card for its own purpose, and draw it as a pip: absolutely
    positioned past the card's lower-right edge, at pip size, under the card's
    `overflow: hidden`. The solver's deck tile carries its pot-lift bar that
    way, `<span class="bar"><i></i></span>`, and that fill was pushed out of
    the card and clipped until the rules were scoped to direct children.
    """
    offenders = [
        rule.selector
        for rule in RULES[name]
        for part in rule.selector.split(",")
        if DESCENDANT_PIP.search(part.strip())
    ]
    assert not offenders, f"{name}: a card rule reaches a descendant, not a child: {offenders}"


# ------------------------------------------------------------ the curves


@pytest.mark.parametrize("name", sorted(SHEETS))
def test_no_transition_all_and_no_ease_in(name: str) -> None:
    for rule in RULES[name]:
        for value in _motion_values(rule):
            assert not re.match(r"all\b", value), (
                f"{name}: {rule!r} transitions `all`; name the property"
            )
            assert not re.search(r"\bease-in\b(?!-out)", value), (
                f"{name}: {rule!r} uses ease-in; entrances use var(--ease-out)"
            )


@pytest.mark.parametrize("name", sorted(SHEETS))
def test_chrome_reads_the_easing_tokens_rather_than_writing_a_curve(name: str) -> None:
    for rule in RULES[name]:
        if rule.selector == ":root" or rule.explanatory:
            continue
        for value in _motion_values(rule):
            assert "cubic-bezier(" not in value, (
                f"{name}: {rule!r} hard-codes a curve; use var(--ease-out) / "
                "var(--ease-in-out), or allowlist the figure in EXPLANATORY"
            )


# ---------------------------------------------------------- the durations


@pytest.mark.parametrize("name", sorted(SHEETS))
def test_chrome_motion_stays_under_300ms(name: str) -> None:
    for rule in RULES[name]:
        if rule.explanatory:
            continue
        for value in _motion_values(rule):
            for ms in _durations_ms(value):
                assert ms <= MAX_UI_MS, (
                    f"{name}: {rule!r} runs {ms:g} ms (`{value}`); the chrome stays "
                    f"under {MAX_UI_MS} ms, or the figure goes in EXPLANATORY with a reason"
                )


LAYOUT_PROPS = ("width", "height", "padding", "margin", "top", "left", "right", "bottom")


@pytest.mark.parametrize("name", sorted(SHEETS))
def test_only_transform_and_opacity_move_in_the_chrome(name: str) -> None:
    for rule in RULES[name]:
        if rule.explanatory:
            continue
        parts = [p for v in rule.declarations("transition") for p in v.split(",")]
        parts += [p for v in rule.declarations("transition-property") for p in v.split(",")]
        for part in parts:
            prop = part.strip().split()[0] if part.strip() else ""
            assert prop not in LAYOUT_PROPS, (
                f"{name}: {rule!r} animates `{prop}`, which lays out and paints; "
                "move it with transform, or allowlist it in EXPLANATORY"
            )


# --------------------------------------------------------------- the press


def _press(body: str) -> str | None:
    """What a rule sets `transform` to, spaces removed; None where it sets nothing."""
    m = re.search(r"(?:^|[;{\s])transform\s*:\s*([^;}]+)", body)
    return re.sub(r"\s+", "", m.group(1)) if m else None


def _is_press(name: str, value: str) -> bool:
    """Whether a transform is the press the standard asks of this sheet."""
    if name not in ARCHIVED:
        return value == PRESS
    m = re.fullmatch(r"scale\((\d*\.?\d+)\)", value)
    return bool(m) and ARCHIVED_PRESS_RANGE[0] <= float(m.group(1)) <= ARCHIVED_PRESS_RANGE[1]


@pytest.mark.parametrize("name", sorted(PRESSABLES))
def test_every_pressable_answers_a_press(name: str) -> None:
    rules = RULES[name]
    for sel in PRESSABLES[name]:
        actives = [
            r
            for r in rules
            if r.media is None
            and any(
                re.fullmatch(rf"{re.escape(sel)}:active(:not\([^)]*\))?", s.strip())
                for s in r.selector.split(",")
            )
        ]
        assert actives, f"{name}: {sel} has no :active rule; a press has to be heard"
        assert any(_is_press(name, _press(r.body) or "") for r in actives), (
            f"{name}: {sel}:active does not move; the standard is {PRESS}"
        )

        bases = [r for r in rules if r.media is None and sel in [s.strip() for s in r.selector.split(",")]]
        assert bases, f"{name}: no base rule for {sel}"
        transitions = " ".join(v for r in bases for v in r.declarations("transition"))
        assert re.search(r"\btransform\s+var\(--t-press\)\s+var\(--ease-out\)", transitions), (
            f"{name}: {sel}'s transition list does not carry "
            "`transform var(--t-press) var(--ease-out)`, so the press would snap"
        )


@pytest.mark.parametrize("name", sorted(SHEETS))
def test_a_press_is_the_standard_one(name: str) -> None:
    """No `:active` rule moves its element by anything but the press."""
    for rule in RULES[name]:
        value = _press(rule.body)
        if ":active" not in rule.selector or value in (None, "none"):
            continue
        assert _is_press(name, value), f"{name}: {rule!r} presses with `{value}`; the standard is {PRESS}"


# --------------------------------------------------------------- the hover


@pytest.mark.parametrize("name", sorted(SHEETS))
def test_a_hover_that_moves_something_is_gated_on_a_real_pointer(name: str) -> None:
    for rule in RULES[name]:
        if ":hover" not in rule.selector:
            continue
        moves = [v for v in rule.declarations("transform") if v.strip() != "none"]
        if not moves:
            continue
        assert rule.media and "hover: hover" in re.sub(r"\s*:\s*", ": ", rule.media), (
            f"{name}: {rule!r} moves on hover outside `@media (hover: hover) and "
            "(pointer: fine)`; a tap would leave it stuck"
        )


# ------------------------------------------------------- reduced motion


@pytest.mark.parametrize("name", sorted(SHEETS))
def test_reduced_motion_is_fewer_and_gentler_not_none(name: str) -> None:
    reduced = [r for r in RULES[name] if _reduced(r)]
    # A sheet whose only motion is colour (its presses are the theme's, it
    # animates and travels nothing) has nothing to quiet and needs no block.
    travels = any(
        re.search(r"\btransform\b", v) or "animation" in v or rule.declarations("animation")
        for rule in RULES[name]
        if not _reduced(rule)
        for v in rule.declarations("transition") + [""]
    )
    assert reduced or not (travels or PRESSABLES.get(name)), (
        f"{name}: no @media (prefers-reduced-motion: reduce) block"
    )
    for rule in reduced:
        if rule.selector.strip() == "*":
            assert "!important" not in rule.body, (
                f"{name}: reduced motion is `* {{ none !important }}`; remove the "
                "travel and the pulse by name and keep colour and opacity"
            )
    # the press is one of the things that goes quiet, for every pressable
    quiet = [
        s.strip()
        for r in reduced
        if re.search(r"transform\s*:\s*none", r.body)
        for s in r.selector.split(",")
    ]
    for sel in PRESSABLES[name]:
        assert any(
            re.fullmatch(rf"{re.escape(sel)}:active(:not\([^)]*\))?", q) for q in quiet
        ), f"{name}: {sel}'s press is not turned off under reduced motion"


def _parts(selector: str) -> set[str]:
    return {re.sub(r"\s+", " ", s.strip()) for s in selector.split(",")}


TRAVEL_PROPS = ("transform", "translate", "scale", "rotate")
MOVING_IN_KEYFRAMES = TRAVEL_PROPS + LAYOUT_PROPS
TIME = re.compile(r"^\d*\.?\d+m?s$")
EASING = re.compile(r"^(ease(-in|-out|-in-out)?|linear|step-(start|end)|steps\(|cubic-bezier\(|var\()")
PLAYBACK = {"normal", "reverse", "alternate", "alternate-reverse", "none", "forwards", "backwards", "both", "running", "paused"}


def _travels(rule: Rule, press_is_quiet: bool = True) -> list[str]:
    """The transition parts of a rule that move it.

    The press (`transform var(--t-press) ...`) is excepted when reading a
    base rule, because the per-pressable check owns it; it is a travel like
    any other when reading the rule that is supposed to quiet one.
    """
    parts = [p for v in rule.declarations("transition") for p in v.split(",")]
    parts += [p for v in rule.declarations("transition-property") for p in v.split(",")]
    out = []
    for part in parts:
        words = part.strip().split()
        if not words or words[0] not in TRAVEL_PROPS:
            continue
        if press_is_quiet and "--t-press" in part:
            continue
        out.append(part.strip())
    return out


def _animation_name_and_loops(value: str) -> tuple[str, bool]:
    """From an `animation` shorthand (or `animation-name`), the keyframe name
    and whether it loops. The name is the one token that is not a time, a
    curve, a playback keyword or a count; the count is a bare number, and
    anything above one loops."""
    name, loops = "", False
    for word in value.replace(",", " ").split():
        if word == "infinite":
            loops = True
        elif TIME.match(word) or EASING.match(word) or word in PLAYBACK and word != "none":
            continue
        elif re.fullmatch(r"\d*\.?\d+", word):
            loops = loops or float(word) > 1
        elif not name:
            name = word
    return name, loops


def _quiets_a_pulse(rule: Rule, frames: dict[str, str]) -> bool:
    """`animation: none`, or a one-shot keyframe defined in this sheet that only fades.

    A looping animation is a pulse however gentle its keyframe, so `infinite`
    (or an iteration count above one, in the shorthand or the longhand)
    never counts as quiet; a keyframe that moves anything — a transform or
    a layout property — is not a fade.
    """
    loops = any(
        _animation_name_and_loops(v)[1] for v in rule.declarations("animation-iteration-count")
    )
    for value in rule.declarations("animation") + rule.declarations("animation-name"):
        name, loops_here = _animation_name_and_loops(value)
        if name == "none":
            return True
        if loops or loops_here:
            continue
        body = frames.get(name)
        moving = "|".join(MOVING_IN_KEYFRAMES)
        if body is not None and not re.search(rf"(?:^|[;{{\s])({moving})\s*:", body):
            return True
    return False


def _quiets_a_travel(rule: Rule) -> bool:
    """`transform: none`, or a transition that no longer lists a travel."""
    if any(v.strip() == "none" for v in rule.declarations("transform")):
        return True
    transitions = rule.declarations("transition")
    return bool(transitions) and not _travels(rule, press_is_quiet=False)


@pytest.mark.parametrize("name", sorted(SHEETS))
def test_every_pulse_and_travel_is_quieted_under_reduced_motion(name: str) -> None:
    """Reduced motion is by name, so every name has to be there.

    A rule that animates, or transitions a transform for anything other than
    the press, needs a reduced-motion rule for the same selector that
    actually quiets it: `animation: none`, or a keyframe this sheet defines
    with no transform in it (for a token the code waits on via
    `animationend`); `transform: none`, or a transition with the travel
    taken out.
    """
    rules = RULES[name]
    frames = KEYFRAMES[name]
    reduced = [r for r in rules if _reduced(r)]
    quiet_anim = {
        sel for r in reduced if _quiets_a_pulse(r, frames) for sel in _parts(r.selector)
    }
    quiet_move = {
        sel for r in reduced if _quiets_a_travel(r) for sel in _parts(r.selector)
    }
    for rule in rules:
        if _reduced(rule):
            continue
        pulses = [
            v
            for v in rule.declarations("animation") + rule.declarations("animation-name")
            if v.strip() != "none"
        ]
        travels = _travels(rule)
        for sel in _parts(rule.selector):
            if pulses:
                assert sel in quiet_anim, (
                    f"{name}: {sel} animates (`{pulses[0]}`) and no reduced-motion rule "
                    "quiets it; set `animation: none` by name, or swap in a keyframe "
                    "that only fades"
                )
            if travels:
                assert sel in quiet_move, (
                    f"{name}: {sel} travels (`{travels[0]}`) and no reduced-motion rule "
                    "quiets it; set its transform to none, or its transition to none "
                    "or to the non-moving properties, by name"
                )
