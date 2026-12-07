"""Columnar transposition cipher with an inspectable transformation trace.

The web UI calls the small HTTP server in ``server.py``.  Keeping the cipher
logic here makes the algorithm independently testable and keeps the browser
focused on rendering each stage of the transformation.
"""

from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional


ASCII_LETTER = re.compile(r"[A-Z]")


def _clean_text(text: str, text_mode: str) -> str:
    if text_mode == "letters":
        return "".join(char.upper() for char in text if ASCII_LETTER.fullmatch(char.upper()))
    if text_mode == "all":
        return text
    raise ValueError("Text mode must be 'letters' or 'all'.")


def _clean_key(key: str, text_mode: str) -> str:
    if text_mode == "letters":
        cleaned = "".join(char.upper() for char in key if ASCII_LETTER.fullmatch(char.upper()))
    elif text_mode == "all":
        # A key is a set of column labels, so whitespace-only labels are not
        # useful.  Non-whitespace symbols are still valid in this exploratory
        # mode and are ranked using their case-insensitive representation.
        cleaned = "".join(char for char in key if not char.isspace())
    else:
        raise ValueError("Text mode must be 'letters' or 'all'.")
    if not cleaned:
        raise ValueError("Enter a key with at least one usable character.")
    return cleaned


def _key_columns(key: str, column_order: str) -> Dict[str, Any]:
    if column_order == "left_to_right":
        order = list(range(len(key)))
    elif column_order == "alphabetical":
        order = sorted(range(len(key)), key=lambda index: (key[index].upper(), index))
    else:
        raise ValueError("Column order must be 'left_to_right' or 'alphabetical'.")
    rank_by_index = {index: rank + 1 for rank, index in enumerate(order)}
    columns = [
        {
            "index": index,
            "label": key[index],
            "rank": rank_by_index[index],
        }
        for index in range(len(key))
    ]
    return {"columns": columns, "order": order}


def _build_grid(data: str, column_count: int) -> List[List[str]]:
    return [list(data[start : start + column_count]) for start in range(0, len(data), column_count)]


def _column_lengths(data_length: int, column_count: int) -> List[int]:
    row_count = math.ceil(data_length / column_count)
    remainder = data_length % column_count
    if remainder == 0:
        return [row_count] * column_count
    return [row_count if index < remainder else row_count - 1 for index in range(column_count)]


def transform(
    text: str,
    key: str,
    operation: str = "encrypt",
    text_mode: str = "letters",
    padding: Optional[str] = None,
    trim_padding: bool = True,
    column_order: str = "alphabetical",
) -> Dict[str, Any]:
    """Transform text and return both the result and every displayable step.

    ``letters`` matches the lecture's traditional classroom format: all
    non-letters are removed and letters are uppercased.  ``all`` is an
    explicit exploratory mode in which spaces and punctuation travel through
    the grid like any other character.
    """

    if operation not in {"encrypt", "decrypt"}:
        raise ValueError("Operation must be 'encrypt' or 'decrypt'.")

    clean_key = _clean_key(key, text_mode)
    data = _clean_text(text, text_mode)
    if not data:
        raise ValueError("Enter a message with at least one usable character.")

    if padding in {None, "", "none"}:
        pad_char: Optional[str] = None
    else:
        pad_char = str(padding)[0]
        if text_mode == "letters":
            pad_char = pad_char.upper()
            if not ASCII_LETTER.fullmatch(pad_char):
                raise ValueError("Letter mode uses an alphabetic padding character.")

    key_info = _key_columns(clean_key, column_order)
    order = key_info["order"]
    column_count = len(clean_key)
    padding_added = 0
    padding_removed = 0

    if operation == "encrypt":
        working = data
        if pad_char:
            padding_added = (column_count - (len(working) % column_count)) % column_count
            working += pad_char * padding_added

        grid = _build_grid(working, column_count)
        chunks = []
        output_parts = []
        for index in order:
            chunk = "".join(row[index] for row in grid if index < len(row))
            output_parts.append(chunk)
            column = key_info["columns"][index]
            chunks.append({**column, "text": chunk})
        result = "".join(output_parts)
        stage_description = (
            "Read columns left-to-right."
            if column_order == "left_to_right"
            else "Read columns from lowest key rank to highest."
        )
        normalized_for_trace = working
    else:
        ciphertext = data
        lengths = _column_lengths(len(ciphertext), column_count)
        row_count = math.ceil(len(ciphertext) / column_count)
        grid = [[""] * column_count for _ in range(row_count)]
        chunks = []
        cursor = 0
        for index in order:
            length = lengths[index]
            chunk = ciphertext[cursor : cursor + length]
            cursor += length
            for row_index, char in enumerate(chunk):
                grid[row_index][index] = char
            column = key_info["columns"][index]
            chunks.append({**column, "text": chunk})

        result = "".join(char for row in grid for char in row if char)
        if pad_char and trim_padding:
            while result.endswith(pad_char):
                result = result[:-1]
                padding_removed += 1
        stage_description = (
            "Place column chunks left-to-right, then read rows."
            if column_order == "left_to_right"
            else "Place column chunks by key rank, then read rows left-to-right."
        )
        normalized_for_trace = ciphertext

    return {
        "operation": operation,
        "text_mode": text_mode,
        "column_order": column_order,
        "key": clean_key,
        "key_columns": key_info["columns"],
        "read_order": order,
        "normalized_input": data,
        "working_text": normalized_for_trace,
        "grid": grid,
        "column_chunks": chunks,
        "result": result,
        "input_length": len(data),
        "working_length": len(normalized_for_trace),
        "output_length": len(result),
        "padding": pad_char,
        "padding_added": padding_added,
        "padding_removed": padding_removed,
        "trim_padding": bool(trim_padding),
        "stage_description": stage_description,
    }

