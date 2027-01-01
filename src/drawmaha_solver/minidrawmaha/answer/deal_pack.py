"""The deal pack: hands dealt in advance for the browser, with the strategy at every node.

`/rung3` plays the frozen strategy in a browser, and the browser cannot look
the strategy up. The table is 6,220,050 rows, its key is the joint canonical
suit relabelling of hole, discards and ordered board (`canonical_picture`),
and the site runs no Python on Vercel. Rung 2 could transcribe its 288-row
key; this one is the routine the repo most wants to exist exactly once.

So the lookup is done here, ahead of time. A deal is a **fixed deck order**:
P0's three cards, P1's three, board card 1, then the stub in the order it will
be consumed — a replacement for whoever draws, in draw order, then board card
2. For one deck order the hand has a finite tree of decisions — 8 in round 1,
21 at the draw, 28 per throw combination in round 2 — and this module walks
every one of them for BOTH players and records the strategy's mix there. The
browser then only has to follow the path it is on and read the vector. It
transcribes the betting grammar and nothing about the key.

What goes in a deal, beside the vectors:

* `order` — each player's three cards in the canonical low/mid/top order
  `draw_order` lays them out, so a throw names a physical card without the
  browser knowing what canonical means.
* `show` — the showdown of each of the 16 post-draw worlds: both final
  holdings, the board, who takes each half (`2` is a chop), and the category
  names. Hand ranking is not transcribed either.

Vectors are per-mille integers summing to 1000 (largest remainder), in
`legal_actions()` order. `d1` is keyed by P0's draw **count**, which is all
P1's infoset knows — and the export checks that, rather than assuming it: the
three single throws must read the same vector. A pack is written in chunks,
with a manifest that records the seed, the strategy's digest and provenance,
and its grade. The browser checks each chunk's deal count against the
manifest and every deal's shape against its own betting grammar; the digest
is what it can SAY about the strategy it is playing, so a re-export shows up
as a changed digest or seed rather than passing for the old one.

The strategy the pack deals against is a released one (`releases.py`;
`PACK_RELEASE` by default, rung 4's Deep CFR exact average from the
pot-normalised arm at iteration 200), fetched by digest, with its grade
copied from the committed grades file into the manifest the way `/explorer`'s
`index.json` carries its own — the same `strategy` and `grade` blocks, so the
Play tab says what it is facing in the words the Learn tab uses, read from
the one file it loads and never typed into the page. A local file that
hashes to a release is treated as that release; any other `--strategy` is an
experiment, packed with no grade, and `--out` must say where it goes so an
experiment never overwrites the shipped pack by default.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable, Mapping
from pathlib import Path

import numpy as np

from drawmaha_solver.minidrawmaha.rules.cards import DECK, Card
from drawmaha_solver.minidrawmaha.rules.game import (
    DRAW_ACTIONS,
    Action,
    MiniState,
    draw_order,
    line_symbol,
    throw_count,
)
from drawmaha_solver.minidrawmaha.rules.hands import Score, inner_score, outer_score
from drawmaha_solver.minidrawmaha.answer.releases import (
    RELEASES,
    Grade,
    Release,
    provenance_json,
    read_grade,
    release_of,
)
from drawmaha_solver.minidrawmaha.answer.strategy import (
    StrategyInfo,
    fetch_strategy,
    load_strategy,
    sha256_of,
)
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26

# The strategy the committed pack deals against, by its name in `RELEASES`.
PACK_RELEASE = "deep-pot-exact"
# Where the committed pack lives, relative to the repo root the CLI is run from.
PACK_DIR = Path("web/rung3-viz/public/deals")

PER_MILLE = 1000

# One letter per throw, the order `DRAW_ACTIONS` lists them.
THROW_CODE = {
    Action.THROW_NONE: "n",
    Action.THROW_LOW: "l",
    Action.THROW_MID: "m",
    Action.THROW_TOP: "t",
}

# Where the stub starts: two holes and the first board card are dealt first.
STUB = 7

# A side of the showdown: P0 won it, P1 won it, or it was chopped.
CHOP = 2

Deal = dict[str, object]

# ---------------------------------------------------------------------------
# Cards as the browser names them
# ---------------------------------------------------------------------------

def card_index(card: Card) -> int:
    """A card's position in `DECK`, which is `rank * 3 + suit`."""
    return DECK.index(card)

def indices(cards: tuple[Card, ...]) -> list[int]:
    return [card_index(card) for card in cards]

# ---------------------------------------------------------------------------
# Quantising a row
# ---------------------------------------------------------------------------

def per_mille(row: np.ndarray) -> list[int]:
    """`row` as integers summing to exactly 1000, by largest remainder.

    Rounding each entry separately can sum to 999 or 1001, and a sampler that
    reads the vector as a partition of 1000 would then either never choose the
    last action or choose it a thousandth too often. The floors are taken
    first and the shortfall is handed to the entries that lost the most.
    """
    values = np.asarray(row, dtype=np.float64)
    values = values / values.sum()
    scaled = values * PER_MILLE
    floors = np.floor(scaled).astype(int)
    short = PER_MILLE - int(floors.sum())
    for index in np.argsort(-(scaled - floors), kind="stable")[:short]:
        floors[index] += 1
    return floors.tolist()

# ---------------------------------------------------------------------------
# One deal
# ---------------------------------------------------------------------------

def deal_from_deck(deck: tuple[Card, ...]) -> MiniState:
    """The state after the private deal and board card 1, off `deck`'s top seven."""
    if sorted(deck) != sorted(DECK):
        raise ValueError("a deck order is a permutation of the fifteen cards")
    root = MiniState(holes=(tuple(sorted(deck[0:3])), tuple(sorted(deck[3:6]))), settings=POT_LIMIT_26)
    return root.apply_chance((deck[6],))

def export_deal(deck: tuple[Card, ...], strategies: Mapping) -> Deal:
    """Every reachable decision of the hand dealt from `deck`, with `strategies`' mix at each.

    The round-1 walk banks each node under its line; where round 1 closes it
    hands over to the draw, which enumerates P0's four throws, then P1's, each
    consuming the stub in order, then deals board card 2 and walks round 2.
    """
    root = deal_from_deck(deck)
    deal: Deal = {
        "deck": indices(deck),
        "order": [
            indices(draw_order(hole=root.holes[player], discarded=(), board=root.board))
            for player in (0, 1)
        ],
        "r1": {},
        "d0": {},
        "d1": {},
        "r2": {},
        "show": {},
    }

    def after_round_one(state: MiniState) -> None:
        line = line_symbol(state.betting[0])
        deal["d0"][line] = per_mille(strategies[state.infoset()])
        deal["d1"][line] = {}
        deal["r2"][line] = {}
        for first in DRAW_ACTIONS:
            after_first, stub = _draw(state, first, deck, STUB)
            # P1 sees how many cards P0 drew, never which: the three single
            # throws must land on one infoset and so one vector. Checked, not
            # assumed, so a change to the key cannot leave the pack lying.
            count = str(throw_count(first))
            vector = per_mille(strategies[after_first.infoset()])
            if deal["d1"][line].setdefault(count, vector) != vector:
                raise ValueError(
                    f"P1's draw vector after {line} depends on which card P0 threw, "
                    "not only on how many"
                )
            for second in DRAW_ACTIONS:
                after_second, stub2 = _draw(after_first, second, deck, stub)
                round_two = after_second.apply_chance((deck[stub2],))
                combo = THROW_CODE[first] + THROW_CODE[second]
                banked: dict[str, list[int]] = {}
                _walk_round(round_two, strategies, banked, on_close=None)
                deal["r2"][line][combo] = banked
                # The showdown depends on the cards alone, not on the line;
                # the first line banks it and every later one must agree.
                shown = showdown(round_two)
                if deal["show"].setdefault(combo, shown) != shown:
                    raise ValueError(f"the showdown of {combo} differs between lines")

    _walk_round(root, strategies, deal["r1"], on_close=after_round_one)
    return deal

def _draw(
    state: MiniState, throw: Action, deck: tuple[Card, ...], stub: int
) -> tuple[MiniState, int]:
    """Apply one player's throw and, if it threw, deal `deck[stub]` as the replacement.

    Whether the deck owes a replacement is read off the hole, not off the node
    kind: after the second player stands pat the next node is a chance node
    too, but it is board card 2, which the caller deals.
    """
    player = state.current_player
    after = state.apply(throw)
    if len(after.holes[player]) < len(state.holes[player]):
        return after.apply_chance((deck[stub],)), stub + 1
    return after, stub

def _walk_round(
    state: MiniState,
    strategies: Mapping,
    banked: dict[str, list[int]],
    *,
    on_close: Callable[[MiniState], None] | None,
) -> None:
    """Bank every decision of the betting round `state` is in, under its line.

    A fold ends the hand; a round that closes is handed to `on_close` (round 1,
    which leads to the draw) or is the showdown (round 2, nothing to bank).
    """
    if state.is_terminal():
        return
    if state.is_draw_decision():
        if on_close is not None:
            on_close(state)
        return
    banked[line_symbol(state.betting[-1])] = per_mille(strategies[state.infoset()])
    for action in state.legal_actions():
        _walk_round(state.apply(action), strategies, banked, on_close=on_close)

def showdown(state: MiniState) -> dict[str, object]:
    """Both final holdings, the board, and who takes each half of the pot."""
    inner = [inner_score(hole) for hole in state.holes]
    outer = [outer_score(hole, state.board) for hole in state.holes]
    return {
        "holes": [indices(hole) for hole in state.holes],
        "board": indices(state.board),
        "inner": _side(inner),
        "outer": _side(outer),
        "cats": [
            [_category(inner[player]), _category(outer[player])] for player in (0, 1)
        ],
    }

def _side(scores: list[Score]) -> int:
    if scores[0] > scores[1]:
        return 0
    if scores[1] > scores[0]:
        return 1
    return CHOP

def _category(score: Score) -> str:
    return score.category.name.lower().replace("_", " ")

# ---------------------------------------------------------------------------
# A pack
# ---------------------------------------------------------------------------

def random_decks(count: int, rng: np.random.Generator) -> list[tuple[Card, ...]]:
    """`count` deck orders, each a uniform permutation of the fifteen cards."""
    return [tuple(DECK[index] for index in rng.permutation(len(DECK))) for _ in range(count)]

def write_pack(
    deals: list[Deal],
    out: Path,
    *,
    chunk: int,
    seed: int,
    info: StrategyInfo,
    sha256: str,
    asset: str,
    release: Release | None = None,
    grade: Grade | None = None,
) -> dict[str, object]:
    """Write `deals` in chunks of `chunk` under `out`, with the manifest; returns the manifest.

    `asset` is the strategy file's name, `release` and `grade` its provenance
    when it is a shipped strategy, `None` for a stand-in or an experiment: the
    page then has a digest but no number to quote, and says so.

    Every file is staged beside its final name as `*.tmp`; a failure while
    staging removes the stage and leaves the previous pack untouched. Then
    the swap: the chunks are renamed in, the manifest after them, and last
    the `pack-*.json` files the new manifest does not name are removed — so
    the manifest on disk, old or new, never names a chunk that is missing.
    The swap is a run of renames and not one atomic step: killed inside it,
    the directory holds one whole manifest and every chunk it names, but the
    chunks may be a mix of the two exports until the run is repeated. One
    writer at a time: both sweeps of `*.tmp` assume the stage is this run's.

    An empty export or a non-positive chunk is refused here: the browser's
    `checkManifest` would refuse the manifest anyway, and the place to learn
    that is the export, not the page.
    """
    if not deals:
        raise ValueError("a pack needs at least one deal")
    if chunk <= 0:
        raise ValueError(f"a chunk holds a positive number of deals, not {chunk}")
    out.mkdir(parents=True, exist_ok=True)
    for orphan in out.glob("*.tmp"):
        orphan.unlink()
    names = []
    try:
        for number, start in enumerate(range(0, len(deals), chunk)):
            name = f"pack-{number:02d}.json"
            (out / f"{name}.tmp").write_text(
                json.dumps(deals[start : start + chunk], separators=(",", ":"))
            )
            names.append(name)
        manifest = _manifest(
            deals, names, chunk=chunk, seed=seed, info=info, sha256=sha256, asset=asset, release=release, grade=grade
        )
        (out / "index.json.tmp").write_text(json.dumps(manifest, indent=1))
    except BaseException:
        for staged in out.glob("*.tmp"):
            staged.unlink()
        raise
    for name in names:
        (out / f"{name}.tmp").replace(out / name)
    (out / "index.json.tmp").replace(out / "index.json")
    for stale in out.glob("pack-*.json"):
        if stale.name not in names:
            stale.unlink()
    return manifest

def _manifest(
    deals: list[Deal],
    names: list[str],
    *,
    chunk: int,
    seed: int,
    info: StrategyInfo,
    sha256: str,
    asset: str,
    release: Release | None,
    grade: Grade | None,
) -> dict[str, object]:
    """What the browser reads first: the pack's shape, where its strategy came from, and how it grades.

    The `strategy` and `grade` blocks are the ones `/explorer`'s `index.json`
    opens with (`provenance_json`, `Grade.as_json`), so the two pages read
    one shape and can share the words they say about a strategy.
    """
    return {
        "seed": seed,
        "deals": len(deals),
        "chunk": chunk,
        "chunks": names,
        "strategy": provenance_json(info, sha256=sha256, asset=asset, release=release),
        "grade": grade.as_json() if grade else None,
    }

def main(argv: list[str] | None = None) -> None:
    """Export a deal pack from a released strategy (`--release`, default `PACK_RELEASE`) or a local file (`--strategy`).

    A local file that hashes to a release's asset is treated as that release
    — the pack carries its grade — so a copy already on this machine needs no
    download. Any other file is an experiment: it gets no grade, and `--out`
    must say where it goes, so an experiment can never overwrite the shipped
    pack by default. Only `PACK_RELEASE` lands in `PACK_DIR` without `--out`;
    a pack of any other release, `/explorer`'s included, must be told where to
    go, so the committed pack is replaced on purpose or not at all.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--release",
        choices=sorted(RELEASES),
        help=f"which released strategy to fetch and deal against (default: {PACK_RELEASE})",
    )
    parser.add_argument(
        "--strategy",
        type=Path,
        help="a frozen strategy .npz instead of the download; a release's own file is known by its digest",
    )
    parser.add_argument("--out", type=Path, help=f"the pack directory; {PACK_DIR} for a released strategy")
    parser.add_argument("--deals", type=int, default=600)
    parser.add_argument("--chunk", type=int, default=100)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)

    if args.strategy:
        path = args.strategy
        digest = sha256_of(path)
        release = release_of(digest, RELEASES)
        if args.release and (release is None or release.name != args.release):
            raise ValueError(
                f"{path} hashes to {digest}, not to release {args.release}'s "
                f"{RELEASES[args.release].sha256}"
            )
    else:
        release = RELEASES[args.release or PACK_RELEASE]
        path = fetch_strategy(url=release.url, sha256=release.sha256)
        digest = release.sha256
    if args.out is None:
        if release is None:
            parser.error(f"{path} is not a released strategy; say where its pack goes with --out")
        if release.name != PACK_RELEASE:
            parser.error(
                f"release {release.name} is not the one the shipped pack deals against ({PACK_RELEASE}); "
                f"say where its pack goes with --out rather than replacing {PACK_DIR}"
            )
    out = args.out or PACK_DIR

    strategies = load_strategy(path)
    grade = read_grade(release, strategies.info) if release else None
    rng = np.random.default_rng(args.seed)
    deals = [export_deal(deck, strategies) for deck in random_decks(args.deals, rng)]
    manifest = write_pack(
        deals,
        out,
        chunk=args.chunk,
        seed=args.seed,
        info=strategies.info,
        sha256=digest,
        asset=path.name,
        release=release,
        grade=grade,
    )
    source = f"release {release.name} ({release.tag}/{release.asset})" if release else str(path)
    graded = f", exploitability {grade.exploitability:.4f}" if grade else ", no grade"
    print(f"strategy: {source}{graded}")
    print(f"wrote {manifest['deals']} deals in {len(manifest['chunks'])} chunks to {out}")

if __name__ == "__main__":
    main()
