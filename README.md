# SplitGrid

[![PyPI](https://img.shields.io/pypi/v/splitgrid.svg)](https://pypi.org/project/splitgrid/)

Asymmetric **split-grid** serialization for rectangular numeric and mixed-type grids.

This package was **pulled out of [WriterAgent](https://github.com/KeithCu/writeragent)** (LibreOffice Writer/Calc/Draw AI extension). It is the host flatten + child unpack codec that lived in `plugin.scripting.payload_codec`, plus the optional Cython flatten accelerator from `native/writeragent_vec`.

## Why this exists

A spreadsheet host often cannot import NumPy: LibreOffice’s embedded Python is a different interpreter from the user’s venv, and loading the user’s C extensions into the host is an ABI footgun. Heavy compute therefore runs in a **child** process that *does* have NumPy. The range still has to cross that boundary.

On the wire, a Calc-style range is a nested list: `list[list[float | int | str | None]]`. Standard pickle walks **one heap object per cell**. On a 20,000 × 5 grid that is ~12 ms for dump + load. Pack the same numbers into a contiguous `float64` buffer and Pickle Protocol 5 moves the bytes in ~0.015 ms; the child can `np.frombuffer` in ~0.002 ms.

Almost all of the remaining time is **host flatten** — turning nested Python objects into that buffer without NumPy (~8.3 ms pure Python on that shape; ~3 ms with the Cython helper). SplitGrid is that flatten/unpack. Length-prefixed Pickle 5 framing stays in the application; this package is the codec only.

Column-wise blobs and JSON + Base64 were tried first. Transposing columns on the host builds extra object graphs; Base64 and per-column reconstructs lose the `frombuffer` win. One row-major float64 buffer plus a sparse string map is faster and simpler.

## How it works

The path is **asymmetric**:

- **Host pack** (stdlib only) flattens a 1D or 2D rectangular grid into a contiguous `float64` buffer plus a sparse **integer-keyed** `strings` map. Empty cells become `NaN`. Zip codes like `"02138"` stay strings — they are never parsed as floats.
- **Child unpack** (NumPy) materializes a **pure-numeric** grid (`strings == {}`) with `np.frombuffer` (ndarray). Mixed grids use a vectorized object-masking path and return nested lists, restoring `None` for NaN holes.
- **Host unpack** preserves `float('nan')` from the buffer (does **not** coerce holes to `None`). That is the locked egress policy: NaN becomes a spreadsheet error, not a silent blank.

Grids with fewer than **100 cells** (`BINARY_MIN_CELLS`) stay nested Python lists. Force `"always"` / `"never"` overrides that threshold (used by A/B tests).

Wire envelope (Pickle5-friendly dict):

```python
{
    "__wa_payload__": "split_grid",
    "dtype": "float64",
    "column_kinds": ["int", "float"],  # per column: int / float / bool
    "shape": [rows, cols],             # or [n] for 1D
    "buffer": b"...",                  # row-major float64 bytes
    "strings": {7: "banana"},          # integer keys, not str(idx)
}
```

| Cell value | `buffer` (float64) | `strings` |
|------------|--------------------|-----------|
| `None` (empty cell) | `NaN` | — |
| `int` / `float` that `float()` accepts | numeric value (ints past ±2^53 round) | — |
| `int` that `float()` rejects (`10**400`) | `NaN` | decimal text |
| `bool` | `0.0` / `1.0` | — |
| `str` (including `"02138"`) | `NaN` | text by flat index |
| Python `complex` or a NumPy complex scalar | `NaN` | `str(val)`; imaginary part kept |

Column kinds are `int`, `float`, or `bool`. A column that mixes bool and int is `int` (`True` and `1` are the same float64). A bool next to a float stays `float`. One kind for every column, and an empty `strings` map, is the `frombuffer` path; mixed kinds stay one float64 ndarray in the child. Host unpack still restores per-column Python types, and it keeps buffer `NaN` as `float('nan')`.

There is **no datetime lane** on the float64 buffer. Python `datetime` objects stringify into `strings`. `datetime64` / `timedelta64` ndarrays raise from `child_pack_split_grid` instead of becoming Unix-epoch units. Do not add a `'date'` column kind.

Other rules (detail in [docs/serialization.md](docs/serialization.md)):

- Rank is 1 or 2. Rank 3+ packs as a list of planes.
- Jagged 2D grids raise `ValueError`. A row that is not a list or tuple does too.
- String-map keys must be integers. Two keys that stringify to the same index raise. `wire_str_key` raises on dict keys that collide when stringified.
- Recursive pack, unpack, and `wire_cell_count` stop at depth 128.
- A plain dict is walked so a nested envelope unpacks. `calc_range` unpacks the inner grid (no CalcRange wrapper).
- Only `buffer` bytes make a `split_grid`; a Base64 `b64` string is not decoded.
- Image envelopes can be found, replaced with `"<image>"`, and written with `find_image_payloads` / `strip_image_payloads` / `write_image_payload_to_temp`.

## Numbers

Median timings from an asymmetric bench (host = stdlib pack; child = deserialize + materialize).

Ingress, **20,000 × 5** (100k cells):

| Format | Pack | Dump | Load | Materialize | Total |
|--------|------|------|------|-------------|-------|
| JSON nested lists | 6.2 ms | 22.8 ms | 14.6 ms | 2.1 ms | 45.7 ms |
| Pickle 5 nested lists | 6.1 ms | 1.4 ms | 2.9 ms | 2.0 ms | 12.4 ms |
| **Pickle 5 + split-grid** | 8.3 ms | **0.013 ms** | **0.015 ms** | **0.002 ms** | **8.3 ms** |

Child materialize of a **100 × 100** numeric grid: nested-list pickle then `np.array` ~0.6 ms; split-grid `frombuffer` ~**0.016 ms**. Below 100 cells the envelope is not worth it — that is why `BINARY_MIN_CELLS` exists. Host pack still dominates large ingress; Cython only speeds that loop.

## Python vs Cython

Host flatten is an optimized **pure-Python** loop:

- identity type checks (`type(val) is float`, `val is None`)
- bound-method capture (`buf_append = buf.append`)
- `None` as NaN on the fast path
- lazy column-state upgrades
- rectangular validation before the hot loop

The optional **Cython** module `splitgrid.pack` exposes `fast_flatten_grid_1d` / `fast_flatten_grid_2d`. It is loaded dynamically and **canary-tested** at import. If the extension is missing or fails the canary, the codec uses pure Python. Importing `splitgrid` never requires a compiler. Extension builds use release flags (`-O3 -DNDEBUG -g0` on Unix, `/O2 /DNDEBUG` on Windows).

## Install

```bash
pip install splitgrid
```

PyPI wheels include the compiled Cython flatten accelerator. From a source checkout (Cython is built if a compiler is available):

```bash
pip install .
pip install -e ".[test]"      # editable + pytest, hypothesis, deal, numpy
pip install -e ".[numpy]"     # child unpack/pack
pip install -e ".[verify]"    # crosshair-tool
```

Host pack stays NumPy-free. Child `child_unpack_*` / `child_pack_*` import NumPy locally.

## Test

```bash
pytest                  # default: -m "not slow"
pytest -m "not slow"    # same
pytest -m slow          # CrossHair subprocess checks (optional)
make verify             # deal contracts + hypothesis round-trips, no CrossHair
```

Default pytest **does not require** the compiled extension. When `splitgrid.pack` is built, `tests/test_cython_parity.py` compares Cython and Python flatten components on the same grids.

## Bench

Requires NumPy (and the optional Cython extension if you want the accelerated pack row). From a source checkout:

```bash
python scripts/bench_serialization.py --direction both
python scripts/bench_serialization.py --child-only
python scripts/bench_unpacking_opt.py
python scripts/profile_pack.py
python scripts/profile_nones.py
python scripts/run_serialization_ab.py --all
make bench
```

## Public API

```python
from splitgrid import (
    BINARY_MIN_CELLS,
    host_pack_split_grid,
    host_unpack_split_grid,
    child_unpack_split_grid,
    child_pack_split_grid,
    host_pack_data,
    host_unpack_data,
    child_unpack_data,
    child_pack_result,
    is_split_grid,
    pack_dataframe_envelope,
    pack_image_envelope,
    pack_multi_data_envelope,
    find_image_payloads,
    strip_image_payloads,
    write_image_payload_to_temp,
    wire_str_key,
    load_cython_accelerator,
    host_cython_status_line,
)
```

`host_pack_data(..., force="auto"|"always"|"never")` chooses split-grid vs nested list. For several grids, pass a list of `host_pack_data` results to `pack_multi_data_envelope`.

SplitGrid's codec is a subset of WriterAgent's, plus one function WriterAgent does not have: `child_unpack_data`. WriterAgent uses its `CalcRange` there.

Wire contract: [docs/serialization.md](docs/serialization.md). Deal / CrossHair notes: [docs/serialization-verification.md](docs/serialization-verification.md).

## License

GPL-3.0-or-later.
