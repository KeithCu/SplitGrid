# SplitGrid - Deal contract shim (from WriterAgent plugin.framework.deal_shim)
# Copyright (c) 2026 KeithCu
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""Deal contract shim.

Provides actual ``deal`` decorators when deal is installed, or no-op stubs
when it is absent (PyPI install without extras).

``DEAL_MAX_*`` are finite ``@deal.pre`` domains, not production limits.
Pytest binds the wide table (Calc-sized row/column, shape_dim=256 so 100×100
pack tests fit). CrossHair binds the short table when ``SPLITGRID_CROSSHAIR=1``
or ``WRITERAGENT_CROSSHAIR=1`` at import. Do not sniff ``sys.modules["crosshair"]``
or branch inside ``@deal.pre`` lambdas.

Only the maxima the codec uses live here. WriterAgent's full table (paths,
URLs, HTML) stays in that project.
"""

from __future__ import annotations

import os
from types import SimpleNamespace
from typing import Any, NamedTuple

CROSSHAIR_ENV_PRIMARY = "SPLITGRID_CROSSHAIR"
CROSSHAIR_ENV_ALIAS = "WRITERAGENT_CROSSHAIR"


class DealMaxima(NamedTuple):
    """Finite ``@deal.pre`` domains. Pytest is product-faithful; CrossHair is tiny."""

    shape_dim: int
    shape_rank: int
    row_index: int
    col_index: int


def deal_maxima(*, crosshair: bool) -> DealMaxima:
    """Return the pytest (wide) or CrossHair (tiny) ``DEAL_MAX_*`` table.

    Import-time only. Do not call from inside ``@deal.pre`` lambdas.
    """
    if crosshair:
        return DealMaxima(
            shape_dim=4,  # 100×100 pack tests are pytest-only
            shape_rank=2,
            row_index=20,
            col_index=25,  # A–Z
        )
    return DealMaxima(
        shape_dim=256,  # 100×100 pack tests fit; CrossHair uses 4
        shape_rank=4,  # ndarray rank; grids are 2-D, pytest uses up to 4
        row_index=1_048_575,  # Calc max 0-based row
        col_index=26 + 26**2 + 26**3 - 1,  # 18277, A–ZZZ
    )


_CROSSHAIR = os.environ.get(CROSSHAIR_ENV_PRIMARY) == "1" or os.environ.get(CROSSHAIR_ENV_ALIAS) == "1"
_MAXIMA = deal_maxima(crosshair=_CROSSHAIR)
DEAL_MAX_SHAPE_DIM = _MAXIMA.shape_dim
DEAL_MAX_SHAPE_RANK = _MAXIMA.shape_rank
DEAL_MAX_ROW_INDEX = _MAXIMA.row_index
DEAL_MAX_COL_INDEX = _MAXIMA.col_index


def _noop_contract(*args: Any, **kwargs: Any) -> Any:
    """No-op decorator for deal contracts."""
    return lambda f: f


deal: Any

try:
    import deal as _deal  # type: ignore[no-redef]
    deal = _deal
except ImportError:
    deal = SimpleNamespace(
        pre=_noop_contract,
        post=_noop_contract,
        ensure=_noop_contract,
        raises=_noop_contract,
    )


# A nested inverse ``@deal.ensure`` is live under pytest and a no-op under CrossHair.
# Bound at import: CrossHair would explore both branches of an ``if`` in a lambda.
inverse_ensure = _noop_contract if _CROSSHAIR else deal.ensure
