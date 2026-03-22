"""
Columnar Format Visualizer — renders row vs columnar layouts, Parquet file anatomy,
encoding schemes, and compression comparisons using graphviz.
"""

from __future__ import annotations
import subprocess
import shutil
import os
from typing import Optional


def _render_dot(dot_src: str, filename: str, output_dir: str, fmt: str = "png") -> str:
    dot_path = os.path.join(output_dir, f"{filename}.dot")
    img_path = os.path.join(output_dir, f"{filename}.{fmt}")
    with open(dot_path, "w") as f:
        f.write(dot_src)
    if shutil.which("dot"):
        subprocess.run(["dot", f"-T{fmt}", dot_path, "-o", img_path],
                       check=True, capture_output=True)
        return img_path
    return dot_path


def render_row_vs_columnar(
    columns: list[str],
    rows: list[list[str]],
    title: str = "Row-Oriented vs Column-Oriented Storage",
    filename: str = "row_vs_col",
    output_dir: str = ".",
    highlight_col: Optional[int] = None,
) -> str:
    """Render side-by-side comparison of row vs columnar layout on disk."""
    n_rows = len(rows)
    n_cols = len(columns)

    dot = ['digraph RowVsCol {']
    dot.append('    rankdir=TB;')
    dot.append('    node [fontname="Courier", fontsize=10];')
    dot.append(f'    labelloc="t"; label="{title}"; fontsize=14; fontname="Helvetica Bold";')
    dot.append('')

    # ── Row-oriented (left) ──
    dot.append('    subgraph cluster_row {')
    dot.append('        label="Row-Oriented (e.g., SQLite, PostgreSQL)";')
    dot.append('        style=rounded; color=blue;')
    dot.append('        labeljust="c"; fontsize=12;')

    for r in range(n_rows):
        cells = []
        for c in range(n_cols):
            color = "salmon" if c == highlight_col else "lightyellow"
            cells.append(f'<c{c}> {rows[r][c]}')
        label = "|".join(cells)
        dot.append(f'        row_{r} [shape=record, style=filled, fillcolor=lightyellow, '
                   f'label="Row {r}: |{label}"];')
        if r > 0:
            dot.append(f'        row_{r-1} -> row_{r} [style=invis];')

    # Disk layout label
    row_disk = "  ".join([f"[{'|'.join(rows[r])}]" for r in range(min(n_rows, 4))])
    if n_rows > 4:
        row_disk += " ..."
    dot.append(f'        row_disk [shape=note, style=filled, fillcolor=lightyellow, '
               f'label="On disk (sequential):\\n{row_disk}"];')
    dot.append(f'        row_{n_rows-1} -> row_disk [style=dashed, label="  stored as"];')
    dot.append('    }')

    # ── Column-oriented (right) ──
    dot.append('    subgraph cluster_col {')
    dot.append('        label="Column-Oriented (e.g., Parquet, ORC)";')
    dot.append('        style=rounded; color=red;')
    dot.append('        labeljust="c"; fontsize=12;')

    for c in range(n_cols):
        color = "salmon" if c == highlight_col else "lightblue"
        vals = "|".join([f"<r{r}> {rows[r][c]}" for r in range(n_rows)])
        dot.append(f'        col_{c} [shape=record, style=filled, fillcolor="{color}", '
                   f'label="{columns[c]}: |{vals}"];')
        if c > 0:
            dot.append(f'        col_{c-1} -> col_{c} [style=invis];')

    # Disk layout label
    col_disk_parts = []
    for c in range(min(n_cols, 3)):
        vals = ",".join([rows[r][c] for r in range(min(n_rows, 4))])
        col_disk_parts.append(f"[{columns[c]}: {vals}]")
    col_disk = "  ".join(col_disk_parts)
    if n_cols > 3:
        col_disk += " ..."
    dot.append(f'        col_disk [shape=note, style=filled, fillcolor=lightblue, '
               f'label="On disk (sequential):\\n{col_disk}"];')
    dot.append(f'        col_{n_cols-1} -> col_disk [style=dashed, label="  stored as"];')
    dot.append('    }')

    dot.append('}')
    return _render_dot("\n".join(dot), filename, output_dir)


def render_parquet_anatomy(
    row_groups: list[dict],
    filename: str = "parquet_anatomy",
    output_dir: str = ".",
    title: str = "Parquet File Anatomy",
) -> str:
    """
    Render the internal structure of a Parquet file.
    row_groups: [{name, columns: [{name, pages, encoding, compressed_size, uncompressed_size}]}]
    """
    dot = ['digraph ParquetAnatomy {']
    dot.append('    rankdir=TB;')
    dot.append('    node [fontname="Courier", fontsize=10];')
    dot.append(f'    labelloc="t"; label="{title}"; fontsize=14; fontname="Helvetica Bold";')
    dot.append('    compound=true;')
    dot.append('')

    # Magic bytes header
    dot.append('    magic_header [shape=box, style=filled, fillcolor=gray90, '
               'label="PAR1 (4 bytes magic)"];')

    prev_node = "magic_header"

    for rg_idx, rg in enumerate(row_groups):
        rg_id = f"rg_{rg_idx}"
        dot.append(f'    subgraph cluster_{rg_id} {{')
        dot.append(f'        label="Row Group {rg_idx}  ({rg["name"]})";')
        dot.append(f'        style=rounded; color=blue; fontsize=11;')

        col_nodes = []
        for col_idx, col in enumerate(rg.get("columns", [])):
            col_id = f"{rg_id}_col_{col_idx}"

            # Column chunk with pages
            n_pages = col.get("pages", 1)
            enc = col.get("encoding", "PLAIN")
            comp = col.get("compressed_size", 0)
            uncomp = col.get("uncompressed_size", 0)
            ratio = uncomp / comp if comp > 0 else 1

            page_info = f"{n_pages} page(s)"
            size_info = f"{comp:,}B / {uncomp:,}B ({ratio:.1f}x)" if comp > 0 else ""

            dot.append(f'        {col_id} [shape=box, style=filled, fillcolor=lightblue, '
                       f'label="{col["name"]}\\n'
                       f'enc: {enc}\\n'
                       f'{page_info}\\n'
                       f'{size_info}"];')
            col_nodes.append(col_id)

            if col_idx > 0:
                dot.append(f'        {col_nodes[col_idx-1]} -> {col_id} [style=invis];')

        dot.append('    }')

        if col_nodes:
            dot.append(f'    {prev_node} -> {col_nodes[0]} [lhead=cluster_{rg_id}];')
            prev_node = col_nodes[-1]

    # Footer
    dot.append(f'    footer [shape=box, style=filled, fillcolor=lightyellow, '
               f'label="Footer (Thrift metadata)\\n'
               f'─────────────────\\n'
               f'• Schema\\n'
               f'• Row group metadata\\n'
               f'• Column chunk offsets\\n'
               f'• Min/max stats per column\\n'
               f'• Encoding info"];')
    dot.append(f'    {prev_node} -> footer;')

    dot.append(f'    footer_len [shape=box, style=filled, fillcolor=gray90, '
               f'label="Footer Length (4 bytes)"];')
    dot.append(f'    magic_footer [shape=box, style=filled, fillcolor=gray90, '
               f'label="PAR1 (4 bytes magic)"];')
    dot.append(f'    footer -> footer_len -> magic_footer;')

    dot.append('}')
    return _render_dot("\n".join(dot), filename, output_dir)


def render_page_layout(
    page_type: str,
    num_values: int,
    encoding: str,
    compressed_size: int,
    uncompressed_size: int,
    min_val: str = "",
    max_val: str = "",
    filename: str = "page_layout",
    output_dir: str = ".",
) -> str:
    """Render the internal layout of a single Parquet data page."""
    ratio = uncompressed_size / compressed_size if compressed_size > 0 else 1

    dot = ['digraph PageLayout {']
    dot.append('    rankdir=TB;')
    dot.append('    node [fontname="Courier", fontsize=10];')
    dot.append(f'    labelloc="t"; label="Parquet Data Page"; fontsize=13; fontname="Helvetica Bold";')
    dot.append('')

    dot.append(f'    header [shape=box, style=filled, fillcolor=lightyellow, '
               f'label="Page Header\\n'
               f'──────────\\n'
               f'type: {page_type}\\n'
               f'num_values: {num_values:,}\\n'
               f'encoding: {encoding}\\n'
               f'compressed: {compressed_size:,} B\\n'
               f'uncompressed: {uncompressed_size:,} B\\n'
               f'ratio: {ratio:.1f}x"];')

    if min_val and max_val:
        dot.append(f'    stats [shape=box, style=filled, fillcolor=lightgreen, '
                   f'label="Column Statistics\\n'
                   f'──────────\\n'
                   f'min: {min_val}\\n'
                   f'max: {max_val}"];')
        dot.append('    header -> stats;')
        prev = "stats"
    else:
        prev = "header"

    dot.append(f'    rep_levels [shape=box, style=filled, fillcolor=lightskyblue, '
               f'label="Repetition Levels\\n(for nested data)"];')
    dot.append(f'    def_levels [shape=box, style=filled, fillcolor=lightskyblue, '
               f'label="Definition Levels\\n(for NULLs)"];')
    dot.append(f'    values [shape=box, style=filled, fillcolor=lightblue, '
               f'label="Encoded Values\\n({encoding})\\n{compressed_size:,} bytes"];')

    dot.append(f'    {prev} -> rep_levels -> def_levels -> values;')

    dot.append('}')
    return _render_dot("\n".join(dot), filename, output_dir)


def render_encoding_comparison(
    column_name: str,
    values: list[str],
    encodings: dict[str, dict],  # {name: {encoded, size, description}}
    filename: str = "encoding_cmp",
    output_dir: str = ".",
) -> str:
    """Render visual comparison of different encoding schemes."""
    dot = ['digraph EncodingCmp {']
    dot.append('    rankdir=LR;')
    dot.append('    node [fontname="Courier", fontsize=10];')
    dot.append(f'    labelloc="t"; label="Encoding: {column_name}"; '
               f'fontsize=13; fontname="Helvetica Bold";')
    dot.append('')

    # Raw values
    val_preview = ", ".join(values[:8])
    if len(values) > 8:
        val_preview += ", ..."
    dot.append(f'    raw [shape=box, style=filled, fillcolor=lightyellow, '
               f'label="Raw Values ({len(values)})\\n──────────\\n{val_preview}"];')

    for i, (enc_name, enc_data) in enumerate(encodings.items()):
        node_id = f"enc_{i}"
        encoded_preview = str(enc_data.get("encoded", ""))[:60]
        size = enc_data.get("size", 0)
        desc = enc_data.get("description", "")
        color = "lightblue" if i % 2 == 0 else "lightgreen"

        dot.append(f'    {node_id} [shape=box, style=filled, fillcolor="{color}", '
                   f'label="{enc_name}\\n──────────\\n{desc}\\n\\n'
                   f'Size: {size:,} bytes\\n{encoded_preview}"];')
        dot.append(f'    raw -> {node_id};')

    dot.append('}')
    return _render_dot("\n".join(dot), filename, output_dir)


def render_query_scan(
    columns: list[str],
    query_columns: list[str],
    n_rows: int,
    storage: str,  # "row" or "columnar"
    filename: str = "query_scan",
    output_dir: str = ".",
) -> str:
    """Render which data gets read for a query on row vs columnar storage."""
    dot = ['digraph QueryScan {']
    dot.append('    rankdir=TB;')
    dot.append('    node [fontname="Courier", fontsize=10];')
    query_cols_str = ", ".join(query_columns)
    dot.append(f'    labelloc="t"; label="SELECT {query_cols_str} — {storage.upper()} storage"; '
               f'fontsize=13; fontname="Helvetica Bold";')
    dot.append('')

    if storage == "row":
        for r in range(min(n_rows, 6)):
            cells = []
            for c, col in enumerate(columns):
                color = "salmon" if col in query_columns else "gray85"
                cells.append(f'<c{c}> {col}')
            label = "|".join(cells)
            dot.append(f'    row_{r} [shape=record, style=filled, fillcolor=lightyellow, '
                       f'label="Row {r}: |{label}"];')
            if r > 0:
                dot.append(f'    row_{r-1} -> row_{r} [style=invis];')

        dot.append(f'    note [shape=plaintext, label="Must read ALL columns\\n'
                   f'for every row ({len(columns)} cols × {n_rows:,} rows)\\n'
                   f'Even though we only need {len(query_columns)} column(s)"];')
    else:
        for c, col in enumerate(columns):
            color = "salmon" if col in query_columns else "gray85"
            dot.append(f'    col_{c} [shape=box, style=filled, fillcolor="{color}", '
                       f'label="{col}\\n({n_rows:,} values)"];')
            if c > 0:
                dot.append(f'    col_{c-1} -> col_{c} [style=invis];')

        skipped = len(columns) - len(query_columns)
        dot.append(f'    note [shape=plaintext, label="Read ONLY {len(query_columns)} column(s)\\n'
                   f'Skip {skipped} column(s) entirely\\n'
                   f'({len(query_columns)}/{len(columns)} = '
                   f'{len(query_columns)/len(columns)*100:.0f}% of data read)"];')

    dot.append('}')
    return _render_dot("\n".join(dot), filename, output_dir)
