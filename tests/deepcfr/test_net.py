"""The net: a 136 -> 7 MLP, its chunked prediction, and its save file.

What is pinned here, and why:

- The default is the spec's `136 -> 64 -> 64 -> 64 -> 7` with 17,543
  parameters, and width and depth are run parameters — one trainer must
  serve the size sweep.
- `predict` equals a plain forward pass, chunk by chunk, and returns float32
  NumPy — the shape `materialise` writes from.
- The wrong feature width is refused by name, not left to a matmul error.
- A saved net comes back with the same size and the same outputs.
- `predict_by_point` walks the 141 public points in walk order and yields
  each point's outputs at its legal columns: the one loop `materialise`,
  Π's freeze and the distillation freeze share, checked key by key against
  the reference encoder.

Every test here skips without torch: the default suite runs without the
`deep` extra.
"""

from __future__ import annotations

import numpy as np
import pytest

torch = pytest.importorskip("torch")

from drawmaha_solver.deepcfr import net as net_module  # noqa: E402
from drawmaha_solver.deepcfr.net import (  # noqa: E402
    Net,
    load_net,
    predict,
    predict_by_point,
    save_net,
)
from drawmaha_solver.minidrawmaha.rules.enumeration import (  # noqa: E402
    private_keys,
    public_decision_points,
)
from drawmaha_solver.minidrawmaha.rules.features import encode, layout  # noqa: E402
from drawmaha_solver.minidrawmaha.rules.game import InfoSet  # noqa: E402
from drawmaha_solver.minidrawmaha.rules.settings import POT_LIMIT_26

# ---------------------------------------------------------------------------
# The shape
# ---------------------------------------------------------------------------

def test_default_net_is_three_by_sixty_four():
    net = Net()
    linears = [m for m in net.modules() if isinstance(m, torch.nn.Linear)]
    assert [(m.in_features, m.out_features) for m in linears] == [
        (136, 64),
        (64, 64),
        (64, 64),
        (64, 7),
    ]
    # 136·64+64 + 2·(64·64+64) + 64·7+7 = 8,768 + 8,320 + 455.
    assert sum(p.numel() for p in net.parameters()) == 17_543
    assert (net.width, net.depth) == (64, 3)

def test_width_and_depth_are_parameters():
    net = Net(width=128, depth=4)
    linears = [m for m in net.modules() if isinstance(m, torch.nn.Linear)]
    assert len(linears) == 5
    assert linears[0].out_features == 128
    assert linears[-1].out_features == 7

def test_net_refuses_a_nonpositive_size():
    with pytest.raises(ValueError, match="width"):
        Net(width=0)
    with pytest.raises(ValueError, match="depth"):
        Net(depth=0)

def test_outputs_are_signed():
    # Regrets are signed, so the head has no activation: over random inputs
    # some outputs must come out negative.
    torch.manual_seed(0)
    x = torch.randn(256, 136)
    assert (Net()(x) < 0).any()

# ---------------------------------------------------------------------------
# Prediction
# ---------------------------------------------------------------------------

def test_predict_matches_forward_and_chunks(monkeypatch):
    net = Net()
    x = np.random.default_rng(0).standard_normal((1_000, 136)).astype(np.float32)
    monkeypatch.setattr(net_module, "PREDICT_CHUNK", 300)  # four chunks, the last short
    out = predict(net, x)
    assert out.shape == (1_000, 7) and out.dtype == np.float32
    np.testing.assert_allclose(out, net(torch.from_numpy(x)).detach().numpy(), rtol=1e-6)

def test_predict_of_nothing_is_an_empty_batch():
    assert predict(Net(), np.zeros((0, 136), dtype=np.float32)).shape == (0, 7)

def test_predict_refuses_the_wrong_width():
    with pytest.raises(ValueError, match="136"):
        predict(Net(), np.zeros((3, 92), dtype=np.float32))
    with pytest.raises(ValueError, match="136"):
        predict(Net(), np.zeros(136, dtype=np.float32))

# ---------------------------------------------------------------------------
# One forward pass per public point
# ---------------------------------------------------------------------------

def test_predict_by_point_matches_encode_key_by_key():
    # Two keys on every public point: the first and the middle of its shape
    # (restated from test_policy.py: test modules never import one another).
    net = Net(width=16, depth=2)
    built = layout(POT_LIMIT_26)
    points = public_decision_points(POT_LIMIT_26)
    yielded = list(predict_by_point(net))
    assert [p for p, _ in yielded] == list(range(len(points)))
    for p, outputs in yielded:
        point = points[p]
        shape = private_keys(board_cards=point.board_cards, discards=point.discards)
        rows = built.row_offset[p + 1] - built.row_offset[p]
        assert outputs.shape == (rows, built.width[p]) and outputs.dtype == np.float32
        for position in (0, len(shape) // 2):
            hole, thrown, board = shape[position]
            key = InfoSet(
                player=point.player, hole=hole, discarded=thrown, board=board,
                draws=point.draws, betting=point.betting,
                settings=POT_LIMIT_26,
            )
            expected = predict(net, encode(key)[None])[0][[int(a) for a in key.legal_actions()]]
            # A one-row and a batched matmul round differently in the last
            # float32 bit (about 1e-8 here); the values, not the bits, are pinned.
            np.testing.assert_allclose(outputs[position], expected, rtol=1e-5, atol=1e-6)

# ---------------------------------------------------------------------------
# The save file
# ---------------------------------------------------------------------------

def test_save_and_load_round_trip(tmp_path):
    net = Net(width=32, depth=2)
    save_net(net, tmp_path / "net.pt")
    back = load_net(tmp_path / "net.pt")
    assert (back.width, back.depth) == (32, 2)
    x = np.ones((5, 136), dtype=np.float32)
    np.testing.assert_array_equal(predict(back, x), predict(net, x))
