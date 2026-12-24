# SplitGrid
# Copyright (c) 2026 KeithCu
#
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests for child_unpack_data, which WriterAgent's payload_codec does not have, and other SplitGrid-only checks."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

import splitgrid
import splitgrid.codec as codec
from splitgrid.codec import (
    PAYLOAD_CALC_RANGE,
    child_unpack_data,
    host_cython_status_line,
    host_pack_data,
    host_unpack_data,
    is_multi_data,
    is_split_grid,
    pack_multi_data_envelope,
    write_image_payload_to_temp,
)
from tests.serialization_ab_support import flatten_semantic_cells


def test_every_exported_name_resolves() -> None:
    assert [name for name in splitgrid.__all__ if not hasattr(splitgrid, name)] == []


# --- child_unpack_data ---


def test_child_unpack_imports_numpy_for_the_first_list() -> None:
    """A numeric list becomes an ndarray even when nothing has imported NumPy yet."""
    pytest.importorskip("numpy")
    code = (
        "import sys; from splitgrid import child_unpack_data; "
        "assert 'numpy' not in sys.modules; "
        "print(type(child_unpack_data([[1.0, 2.0]])).__name__)"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "ndarray"


def test_child_unpack_plain_python_without_numpy() -> None:
    """Without NumPy, lists and dicts still materialize and a numeric list stays a list."""
    text = [["pays", "paid"]]
    with patch.dict(sys.modules, {"numpy": None}):
        assert child_unpack_data(text) == text
        assert child_unpack_data({"changes": text}) == {"changes": text}
        assert child_unpack_data([1.0, 2.0]) == [1.0, 2.0]


def test_child_unpack_calc_range_returns_inner_grid() -> None:
    """calc_range unpacks to its inner grid, for a split_grid body and a list body."""
    np = pytest.importorskip("numpy")
    grid = [[1.5, 2.5], [3.5, 4.5]]
    for force in ("always", "never"):
        wire = {
            "__wa_payload__": PAYLOAD_CALC_RANGE,
            "shape": [2, 2],
            "address": "A1:B2",
            "data": host_pack_data(grid, force=force),
        }
        out = child_unpack_data(wire)
        assert isinstance(out, np.ndarray)
        assert out.tolist() == grid


def test_child_unpack_single_cell_becomes_scalar() -> None:
    """One flat cell or a one-element array is a scalar of its own type; [[x]] stays 2D."""
    np = pytest.importorskip("numpy")
    for wire, expected in (
        ([100000.0], 100000.0),
        ([3.14], 3.14),
        (["hello"], "hello"),
        ([True], True),
        (np.array([100000.0]), 100000.0),
    ):
        out = child_unpack_data(wire)
        assert out == expected
        assert type(out) is type(expected)
    assert isinstance(child_unpack_data([1.0, 2.0]), np.ndarray)
    assert child_unpack_data([[100000.0]]) == [[100000.0]]


def test_child_unpack_blank_strings_stay_a_list() -> None:
    """Blank strings pass the numeric gate but float64 cannot hold them."""
    pytest.importorskip("numpy")
    grid = [[1.0, "   "], [2.0, ""]]
    assert child_unpack_data(grid) == grid


def test_child_unpack_non_sequence_row_raises_valueerror() -> None:
    for grid in ([[1, 2], 3], [[1, 2], "ab"]):
        with pytest.raises(ValueError, match="not a list or tuple"):
            child_unpack_data(grid)


def test_child_unpack_plain_dict_unpacks_nested_split_grid() -> None:
    """A split_grid nested in a plain dict unpacks. A nested list stays a list."""
    np = pytest.importorskip("numpy")
    grid = [[float(i)] for i in range(4)]
    out = child_unpack_data({"label": host_pack_data(grid, force="always")})
    assert isinstance(out["label"], np.ndarray)
    assert out["label"].shape == (4, 1)
    assert child_unpack_data({"changes": [[1.0, 2.0]]}) == {"changes": [[1.0, 2.0]]}


def test_child_unpack_cycle_raises_valueerror() -> None:
    wire: dict = {}
    wire["self"] = wire
    with pytest.raises(ValueError, match="maximum recursion depth"):
        child_unpack_data(wire)


# --- Behavior WriterAgent's own payload_codec tests do not pin ---


def test_multi_data_roundtrip() -> None:
    grids = [[], [1.5, 2.5], [[1.0, "x"], [None, True]]]
    envelope = pack_multi_data_envelope([host_pack_data(grid, force="always") for grid in grids])
    assert is_multi_data(envelope)
    # An empty grid stays a list even with force="always".
    assert [is_split_grid(item) for item in envelope["items"]] == [False, True, True]
    unpacked = host_unpack_data(envelope)
    for got, src in zip(unpacked, grids, strict=True):
        assert flatten_semantic_cells(got) == flatten_semantic_cells(src)
    assert host_unpack_data(pack_multi_data_envelope([])) == []


@pytest.mark.parametrize(("extra", "suffix"), [({"format": "SVG"}, ".svg"), ({"format": "png"}, ".png"), ({}, ".png")])
def test_write_image_payload_to_temp_suffix(extra: dict[str, str], suffix: str) -> None:
    path = Path(write_image_payload_to_temp({"data": b"img", **extra}))
    try:
        assert path.suffix == suffix
        assert path.read_bytes() == b"img"
    finally:
        path.unlink()


def test_host_cython_status_line_shows_inactive_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(codec, "fast_flatten_grid_2d", None)
    monkeypatch.setattr(codec, "_CYTHON_ACCELERATOR_INACTIVE_REASON", "not found")
    assert "not found" in host_cython_status_line()
