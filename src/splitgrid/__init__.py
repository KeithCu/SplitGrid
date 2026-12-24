# SplitGrid - split-grid serialization extracted from WriterAgent
# Copyright (c) 2026 KeithCu
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""Asymmetric split-grid codec: host flatten (stdlib) + optional Cython, child NumPy unpack.

Names shared with WriterAgent's ``plugin.scripting.payload_codec`` behave the same and
use the same wire dict. The only extra codec function is ``child_unpack_data``.
"""

from splitgrid.codec import (
    BINARY_MIN_CELLS,
    HOST_UNPACK_ERRORS,
    PAYLOAD_CALC_RANGE,
    PAYLOAD_DATAFRAME,
    PAYLOAD_IMAGE,
    PAYLOAD_MULTI_DATA,
    PAYLOAD_SPLIT_GRID,
    SPLIT_GRID_WIRE_DTYPE,
    ForceBinary,
    _flatten_append_cell_slow,
    _flatten_grid_to_components,
    _iter_split_grid_cells,
    _verify_accelerator,
    cell_count,
    child_pack_result,
    child_pack_split_grid,
    child_unpack_data,
    child_unpack_split_grid,
    describe_wire_value,
    envelope_column_kinds,
    find_image_payloads,
    grid_from_nested_list,
    host_cython_status_line,
    host_pack_data,
    host_pack_split_grid,
    host_unpack_data,
    host_unpack_split_grid,
    invalidate_host_cython_accelerator,
    is_calc_range_payload,
    is_dataframe_payload,
    is_image_payload,
    is_multi_data,
    is_ndarray,
    is_numeric_grid,
    is_numeric_wire_kind,
    is_only_image_payloads,
    is_split_grid,
    load_cython_accelerator,
    numpy_scalar_item,
    pack_dataframe_envelope,
    pack_image_envelope,
    pack_multi_data_envelope,
    should_use_binary_envelope,
    strip_image_payloads,
    type_module_root,
    wire_cell_count,
    wire_str_key,
    write_image_payload_to_temp,
)

__version__ = "0.3.0"


def __getattr__(name: str):
    """Bind accelerator function names to codec globals (may be None until load)."""
    if name in ("fast_flatten_grid_1d", "fast_flatten_grid_2d"):
        from splitgrid import codec as _codec

        return getattr(_codec, name)
    raise AttributeError(f"module 'splitgrid' has no attribute {name!r}")

__all__ = [
    "BINARY_MIN_CELLS",
    "HOST_UNPACK_ERRORS",
    "PAYLOAD_CALC_RANGE",
    "PAYLOAD_DATAFRAME",
    "PAYLOAD_IMAGE",
    "PAYLOAD_MULTI_DATA",
    "PAYLOAD_SPLIT_GRID",
    "SPLIT_GRID_WIRE_DTYPE",
    "ForceBinary",
    "__version__",
    "_flatten_append_cell_slow",
    "_flatten_grid_to_components",
    "_iter_split_grid_cells",
    "_verify_accelerator",
    "cell_count",
    "child_pack_result",
    "child_pack_split_grid",
    "child_unpack_data",
    "child_unpack_split_grid",
    "describe_wire_value",
    "envelope_column_kinds",
    "fast_flatten_grid_1d",
    "fast_flatten_grid_2d",
    "find_image_payloads",
    "grid_from_nested_list",
    "host_cython_status_line",
    "host_pack_data",
    "host_pack_split_grid",
    "host_unpack_data",
    "host_unpack_split_grid",
    "invalidate_host_cython_accelerator",
    "is_calc_range_payload",
    "is_dataframe_payload",
    "is_image_payload",
    "is_multi_data",
    "is_ndarray",
    "is_numeric_grid",
    "is_numeric_wire_kind",
    "is_only_image_payloads",
    "is_split_grid",
    "load_cython_accelerator",
    "numpy_scalar_item",
    "pack_dataframe_envelope",
    "pack_image_envelope",
    "pack_multi_data_envelope",
    "should_use_binary_envelope",
    "strip_image_payloads",
    "type_module_root",
    "wire_cell_count",
    "wire_str_key",
    "write_image_payload_to_temp",
]
