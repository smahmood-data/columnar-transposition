"""Columnar transposition cipher with an inspectable transformation trace.

The web UI calls the small HTTP server in ``server.py`` (or the Vercel
serverless routes under ``api/``). Keeping the cipher logic here makes the
algorithm independently testable and keeps the browser focused on rendering
each stage of the transformation.
"""

from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional


# Only match standard A-Z English letters when we are in classic "letters only" mode.
ASCII_LETTER = re.compile(r"[A-Z]")


def _clean_text(text: str, text_mode: str) -> str:
    """Clean up the input message depending on the selected text mode."""
    if text_mode == "letters":
        # Classic cipher rules: drop spaces/digits/punctuation and uppercase everything.
        return "".join(char.upper() for char in text if ASCII_LETTER.fullmatch(char.upper()))
    if text_mode == "all":
        # Keep-all mode: every character (spaces, punctuation, mixed case) goes into the grid.
        return text
    raise ValueError("Text mode must be 'letters' or 'all'.")


def _clean_key(key: str, text_mode: str) -> str:
    """Clean up the keyword so we get valid column labels."""
    if text_mode == "letters":
        # In letters-only mode, the key follows the same A-Z uppercase rule as the message.
        cleaned = "".join(char.upper() for char in key if ASCII_LETTER.fullmatch(char.upper()))
    elif text_mode == "all":
        # A key is a set of column labels, so whitespace-only labels are not
        # useful. Non-whitespace symbols are still valid in this exploratory
        # mode and are ranked using their case-insensitive representation.
        cleaned = "".join(char for char in key if not char.isspace())
    else:
        raise ValueError("Text mode must be 'letters' or 'all'.")
    if not cleaned:
        raise ValueError("Enter a key with at least one usable character.")
    return cleaned


def _key_columns(key: str, column_order: str) -> Dict[str, Any]:
    """Figure out the 1-based column ranks and the 0-based column read order."""
    if column_order == "left_to_right":
        # Sequential mode: just read columns 0, 1, 2, ... straight across left to right.
        order = list(range(len(key)))
    elif column_order == "alphabetical":
        # Keyword mode: sort by uppercase character A-Z, and use original index to break ties left-to-right.
        order = sorted(range(len(key)), key=lambda index: (key[index].upper(), index))
    else:
        raise ValueError("Column order must be 'left_to_right' or 'alphabetical'.")

    # Map each original column index to its 1-based rank (1 = read first, 2 = read second, etc.).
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
    """Slice the normalized message into rows of width `column_count`."""
    return [list(data[start : start + column_count]) for start in range(0, len(data), column_count)]


def _column_lengths(data_length: int, column_count: int) -> List[int]:
    """Calculate how many characters belong in each column during decryption.

    If the last row was short (no padding), the first `remainder` columns
    have `row_count` characters and the remaining columns are 1 character shorter.
    """
    row_count = math.ceil(data_length / column_count)
    remainder = data_length % column_count
    if remainder == 0:
        # Grid is a full rectangle, so every column has the exact same height.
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
    padding_count: Optional[int] = None,
) -> Dict[str, Any]:
    """Transform text and return both the result and every displayable step.

    ``letters`` matches the lecture's traditional classroom format: all
    non-letters are removed and letters are uppercased. ``all`` is an
    explicit exploratory mode in which spaces and punctuation travel through
    the grid like any other character.
    """

    if operation not in {"encrypt", "decrypt"}:
        raise ValueError("Operation must be 'encrypt' or 'decrypt'.")

    # Step 1: Normalize the key and message according to the text mode.
    clean_key = _clean_key(key, text_mode)
    data = _clean_text(text, text_mode)
    if not data:
        raise ValueError("Enter a message with at least one usable character.")

    # Step 2: Validate the optional padding character (usually 'X' or 'Z').
    if padding in {None, "", "none"}:
        pad_char: Optional[str] = None
    else:
        pad_str = str(padding)
        if len(pad_str) != 1:
            raise ValueError("Padding must be a single character (X or Z).")
        pad_char = pad_str
        if text_mode == "letters":
            pad_char = pad_char.upper()
            if not ASCII_LETTER.fullmatch(pad_char):
                raise ValueError("Letter mode uses an alphabetic padding character.")

    # Step 3: Compute column rankings and read order.
    key_info = _key_columns(clean_key, column_order)
    order = key_info["order"]
    column_count = len(clean_key)
    padding_added = 0
    padding_removed = 0
    padding_trim_mode = "none"

    if operation == "encrypt":
        # Encryption: write row-by-row, optionally pad the last row, then read columns in rank order.
        working = data
        if pad_char:
            # Only add enough pad characters to finish the incomplete final row (0 if already full).
            padding_added = (column_count - (len(working) % column_count)) % column_count
            working += pad_char * padding_added

        grid = _build_grid(working, column_count)
        chunks = []
        output_parts = []
        for index in order:
            # Read top-to-bottom down column `index`, skipping missing cells in a ragged last row.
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
        # Decryption: figure out column heights, slice ciphertext into columns in read order,
        # place them back into the grid, and read across row-by-row.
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

        # Rebuild plaintext by reading the grid left-to-right, top-to-bottom.
        result = "".join(char for row in grid for char in row if char)

        # Step 4 (Decrypt): handle trailing padding removal if padding is set and checkbox is checked.
        if pad_char and trim_padding:
            if padding_count is not None:
                # Exact mode (used when clicking "Use output" in the UI so real trailing pad letters stay safe).
                if isinstance(padding_count, bool) or not isinstance(padding_count, int):
                    raise ValueError("Padding count must be an integer.")
                if padding_count < 0 or padding_count >= column_count:
                    raise ValueError("Padding count must be between 0 and the key length minus one.")
                if padding_count and not result.endswith(pad_char * padding_count):
                    raise ValueError("The ciphertext does not end with the expected padding.")
                result = result[:-padding_count] if padding_count else result
                padding_removed = padding_count
                padding_trim_mode = "exact"
            else:
                # Standard flowchart mode: strip any trailing pad characters from the decrypted text.
                stripped = result.rstrip(pad_char)
                padding_removed = len(result) - len(stripped)
                result = stripped
                padding_trim_mode = "trailing"
        elif pad_char:
            padding_trim_mode = "kept"

        stage_description = (
            "Place column chunks left-to-right, then read rows."
            if column_order == "left_to_right"
            else "Place column chunks by key rank, then read rows left-to-right."
        )
        normalized_for_trace = ciphertext

    # Return the full step-by-step trace so the frontend can draw the key, grid, and chunks.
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
        "padding_trim_mode": padding_trim_mode,
        "trim_padding": bool(trim_padding),
        "stage_description": stage_description,
    }
