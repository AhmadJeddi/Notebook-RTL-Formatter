"""Notebook RTL Formatter

A small, reversible utility for improving Persian/Arabic Markdown rendering
inside VS Code Jupyter notebooks. Code cells and their outputs are untouched.

Apply mode converts Markdown cells to HTML blocks with per-block direction.
The exact original Markdown source is stored in cell metadata so it can be
restored later using this same tool.
"""

from __future__ import annotations

import argparse
import copy
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

APP_NAME = "Notebook RTL Formatter"
VERSION = "1.0.0"
CELL_META_KEY = "notebook_rtl_formatter"
NOTEBOOK_META_KEY = "notebook_rtl_formatter"

# Detect characters from Arabic-script and other common RTL writing systems.
RTL_CHAR_RE = re.compile(
    "[\\u0590-\\u05FF\\u0600-\\u06FF\\u0700-\\u074F"
    "\\u0750-\\u077F\\u0780-\\u07BF\\u07C0-\\u07FF"
    "\\u0800-\\u083F\\u0840-\\u085F\\u0860-\\u086F"
    "\\u0870-\\u089F\\u08A0-\\u08FF\\uFB1D-\\uFDFF"
    "\\uFE70-\\uFEFF\\U00010800-\\U00010FFF\\U0001E800-\\U0001E95F]"
)

BLOCK_TAGS = {
    "address", "article", "aside", "blockquote", "dd", "div", "dl", "dt",
    "fieldset", "figcaption", "figure", "footer", "h1", "h2", "h3", "h4",
    "h5", "h6", "header", "li", "main", "nav", "ol", "p", "section",
    "table", "tbody", "td", "tfoot", "th", "thead", "tr", "ul",
}
CODE_TAGS = {"code", "pre", "kbd", "samp"}
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}


class HtmlNode:
    def __init__(self, tag: str | None = None, attrs: list[tuple[str, str | None]] | None = None,
                 text: str | None = None) -> None:
        self.tag = tag
        self.attrs = attrs or []
        self.text = text
        self.children: list[HtmlNode] = []


class _HtmlTreeParser(HTMLParser):
    """Tiny HTML fragment parser used only to add safe direction attributes."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = HtmlNode(tag="__root__")
        self.stack = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = HtmlNode(tag=tag.lower(), attrs=list(attrs))
        self.stack[-1].children.append(node)
        if tag.lower() not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.stack[-1].children.append(HtmlNode(tag=tag.lower(), attrs=list(attrs)))

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data: str) -> None:
        self.stack[-1].children.append(HtmlNode(text=data))

    def handle_comment(self, data: str) -> None:
        # Comments are not needed for rendering this tool's generated output.
        self.stack[-1].children.append(HtmlNode(text=f"<!--{data}-->"))

    def handle_decl(self, decl: str) -> None:
        self.stack[-1].children.append(HtmlNode(text=f"<!{decl}>"))


def _flatten_text(node: HtmlNode) -> str:
    if node.text is not None:
        return node.text
    return "".join(_flatten_text(child) for child in node.children)


def _direction_for_text(text: str) -> str:
    """Choose text direction from strong Unicode RTL/LTR characters."""
    rtl_count = len(RTL_CHAR_RE.findall(text))
    latin_count = len(re.findall(r"[A-Za-z]", text))
    # Prefer RTL when an RTL script is meaningfully present, even in mixed
    # Persian/English technical paragraphs.
    if rtl_count and rtl_count >= max(2, int(latin_count * 0.30)):
        return "rtl"
    if rtl_count and latin_count == 0:
        return "rtl"
    return "ltr"


def _merge_style(existing: str | None, additions: str) -> str:
    existing = (existing or "").strip().rstrip(";")
    if existing:
        return existing + "; " + additions
    return additions


def _serialize_node(node: HtmlNode) -> str:
    if node.text is not None:
        # Comments/declarations are retained verbatim; ordinary data is escaped.
        if node.text.startswith("<!--") and node.text.endswith("-->"):
            return node.text
        if node.text.startswith("<!"):
            return node.text
        return html.escape(node.text, quote=False)

    tag = node.tag or "div"
    attrs = list(node.attrs)
    attr_map = {name.lower(): value for name, value in attrs}

    if tag in CODE_TAGS:
        attr_map["dir"] = "ltr"
        attr_map["align"] = "left"
        attr_map["style"] = _merge_style(
            attr_map.get("style"), "direction: ltr; text-align: left; unicode-bidi: isolate"
        )
    elif tag in BLOCK_TAGS:
        direction = _direction_for_text(_flatten_text(node))
        align = "right" if direction == "rtl" else "left"
        attr_map["dir"] = direction
        attr_map["align"] = align
        attr_map["style"] = _merge_style(
            attr_map.get("style"),
            f"direction: {direction}; text-align: {align}; unicode-bidi: plaintext",
        )

    # Preserve attribute insertion order where possible, replacing changed attrs.
    emitted: set[str] = set()
    serialized_attrs: list[str] = []
    for name, value in attrs:
        key = name.lower()
        if key in emitted:
            continue
        if key in attr_map:
            value = attr_map[key]
            serialized_attrs.append(f' {key}="{html.escape(value or "", quote=True)}"')
            emitted.add(key)
        else:
            if value is None:
                serialized_attrs.append(f" {key}")
            else:
                serialized_attrs.append(f' {key}="{html.escape(value, quote=True)}"')
            emitted.add(key)

    for key, value in attr_map.items():
        if key not in emitted:
            serialized_attrs.append(f' {key}="{html.escape(value or "", quote=True)}"')

    start = "<" + tag + "".join(serialized_attrs) + ">"
    if tag in VOID_TAGS:
        return start
    inner = "".join(_serialize_node(child) for child in node.children)
    return f"{start}{inner}</{tag}>"


def add_block_directions(fragment: str) -> str:
    parser = _HtmlTreeParser()
    parser.feed(fragment)
    parser.close()
    return "".join(_serialize_node(child) for child in parser.root.children)


def split_fenced_code_blocks(text: str) -> list[tuple[bool, str]]:
    """Split Markdown into prose chunks and untouched fenced-code chunks."""
    lines = text.splitlines(keepends=True)
    result: list[tuple[bool, str]] = []
    prose: list[str] = []
    index = 0

    def flush_prose() -> None:
        nonlocal prose
        if prose:
            result.append((False, "".join(prose)))
            prose = []

    while index < len(lines):
        line = lines[index]
        match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*?)(?:\r?\n)?$", line)
        if not match:
            prose.append(line)
            index += 1
            continue

        fence = match.group(1)
        fence_char = fence[0]
        min_length = len(fence)
        flush_prose()
        code_lines = [line]
        index += 1
        closing_re = re.compile(r"^ {0,3}" + re.escape(fence_char) + r"{" + str(min_length) + r",}[ \t]*(?:\r?\n)?$")
        while index < len(lines):
            code_lines.append(lines[index])
            if closing_re.match(lines[index]):
                index += 1
                break
            index += 1
        result.append((True, "".join(code_lines)))

    flush_prose()
    return result


INLINE_CODE_RE = re.compile(r"(?<!`) (`+)(?!`)(.+?)(?<!`)\1(?!`)", re.VERBOSE)
MATH_RE = re.compile(
    r"\$\$.*?\$\$|\\\[.*?\\\]|\\\(.*?\\\)|(?<!\\)\$(?!\$)(?:\\.|[^$\n])*?\$",
    re.DOTALL,
)


def protect_inline_code_and_math(text: str) -> tuple[str, dict[str, str]]:
    """Protect code spans and LaTeX while Markdown is converted to HTML."""
    replacements: dict[str, str] = {}
    counter = 0

    def new_token(value: str, kind: str) -> str:
        nonlocal counter
        token = f"RTLFORMAT{kind}TOKEN{counter:05d}X"
        counter += 1
        if kind == "CODE":
            rendered = (
                '<code dir="ltr" align="left" '
                'style="direction:ltr; text-align:left; unicode-bidi:isolate">'
                + html.escape(value, quote=False)
                + "</code>"
            )
        else:
            is_display = value.startswith("$$") or value.startswith(r"\[")
            display_css = "display:block; text-align:center;" if is_display else ""
            rendered = (
                '<span class="rtl-notebook-math" dir="ltr" align="left" '
                f'style="direction:ltr; unicode-bidi:isolate; {display_css}">'
                + html.escape(value, quote=False)
                + "</span>"
            )
        replacements[token] = rendered
        return token

    # Shield inline code first, so dollar signs or LaTeX in code stay literal.
    text = INLINE_CODE_RE.sub(lambda m: new_token(m.group(2), "CODE"), text)
    # Then shield common MathJax delimiters.
    text = MATH_RE.sub(lambda m: new_token(m.group(0), "MATH"), text)
    return text, replacements


def render_prose_chunk(markdown_text: str, renderer: Any) -> str:
    protected, replacements = protect_inline_code_and_math(markdown_text)
    rendered = renderer(protected)
    for token, html_fragment in replacements.items():
        rendered = rendered.replace(token, html_fragment)
    rendered = add_block_directions(rendered)
    if not rendered.strip():
        return ""
    return (
        '<div class="notebook-rtl-cell" dir="rtl" align="right" '
        'style="direction:rtl; text-align:right; unicode-bidi:plaintext">\n'
        + rendered
        + "\n</div>"
    )


def source_to_text(source: Any) -> str:
    if isinstance(source, list):
        return "".join(str(item) for item in source)
    if isinstance(source, str):
        return source
    return ""


def text_to_source(text: str, original_source: Any) -> Any:
    if isinstance(original_source, list):
        return text.splitlines(keepends=True)
    return text


def _get_markdown_renderer() -> Any:
    try:
        import mistune
    except ImportError as exc:
        raise RuntimeError(
            "The required package 'mistune' is not installed. Run:\n"
            "python -m pip install -r requirements.txt"
        ) from exc

    renderer = mistune.HTMLRenderer(escape=True)
    return mistune.create_markdown(
        renderer=renderer,
        plugins=["table", "strikethrough", "url", "task_lists", "footnotes", "def_list"],
    )


def convert_markdown_cell(source_text: str, renderer: Any) -> str:
    pieces: list[str] = []
    for is_fenced_code, chunk in split_fenced_code_blocks(source_text):
        if is_fenced_code:
            # Preserve fenced Markdown verbatim. This keeps VS Code's special
            # handling of Mermaid and other language-tagged fences intact.
            pieces.append(chunk.rstrip("\n"))
        else:
            rendered = render_prose_chunk(chunk, renderer)
            if rendered:
                pieces.append(rendered)
    return "\n\n".join(piece for piece in pieces if piece.strip())


def contains_rtl(text: str) -> bool:
    return bool(RTL_CHAR_RE.search(text))


def apply_to_notebook(input_path: Path, output_path: Path, force_all: bool = False) -> dict[str, int]:
    if input_path.resolve() == output_path.resolve():
        raise ValueError("For safety, the output file must be different from the input file.")
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    notebook = json.loads(input_path.read_text(encoding="utf-8"))
    if not isinstance(notebook, dict) or not isinstance(notebook.get("cells"), list):
        raise ValueError("The file does not have a valid Jupyter Notebook structure.")

    notebook_metadata = notebook.setdefault("metadata", {})
    if NOTEBOOK_META_KEY in notebook_metadata:
        raise ValueError(
            "This notebook has already been processed. To return to the original version, "
            'use the "Restore Original Markdown" option.'
        )

    renderer = _get_markdown_renderer()
    converted = 0
    skipped_english = 0
    untouched_code = 0

    for cell in notebook["cells"]:
        if cell.get("cell_type") != "markdown":
            if cell.get("cell_type") == "code":
                untouched_code += 1
            continue

        original_source = copy.deepcopy(cell.get("source", ""))
        source_text = source_to_text(original_source)
        if not force_all and not contains_rtl(source_text):
            skipped_english += 1
            continue

        cell_metadata = cell.setdefault("metadata", {})
        if CELL_META_KEY in cell_metadata:
            raise ValueError(
                "At least one cell has already been processed. Restore the original notebook first."
            )

        new_source = convert_markdown_cell(source_text, renderer)
        cell_metadata[CELL_META_KEY] = {
            "version": VERSION,
            "original_source": original_source,
        }
        cell["source"] = text_to_source(new_source, original_source)
        converted += 1

    if converted == 0:
        raise ValueError(
            "No Markdown cells were found to format. Make sure the file contains RTL-script text "
            'or select "All Markdown cells" mode.'
        )

    notebook_metadata[NOTEBOOK_META_KEY] = {
        "version": VERSION,
        "source_file": input_path.name,
        "mode": "all-markdown" if force_all else "auto-detect-rtl",
        "converted_markdown_cells": converted,
        "skipped_english_markdown_cells": skipped_english,
        "code_cells_untouched": untouched_code,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {
        "converted_markdown_cells": converted,
        "skipped_english_markdown_cells": skipped_english,
        "code_cells_untouched": untouched_code,
    }


def restore_notebook(input_path: Path, output_path: Path) -> dict[str, int]:
    if input_path.resolve() == output_path.resolve():
        raise ValueError("For safety, the output file must be different from the input file.")
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    notebook = json.loads(input_path.read_text(encoding="utf-8"))
    if not isinstance(notebook, dict) or not isinstance(notebook.get("cells"), list):
        raise ValueError("The file does not have a valid Jupyter Notebook structure.")

    restored = 0
    for cell in notebook["cells"]:
        metadata = cell.get("metadata", {})
        backup = metadata.get(CELL_META_KEY) if isinstance(metadata, dict) else None
        if not isinstance(backup, dict) or "original_source" not in backup:
            continue
        cell["source"] = copy.deepcopy(backup["original_source"])
        metadata.pop(CELL_META_KEY, None)
        # Keep the required Jupyter cell metadata object, even when empty.
        cell["metadata"] = metadata
        restored += 1

    notebook_metadata = notebook.get("metadata", {})
    if isinstance(notebook_metadata, dict):
        notebook_metadata.pop(NOTEBOOK_META_KEY, None)

    if restored == 0:
        raise ValueError("No restoration data was found in this notebook.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(notebook, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"restored_markdown_cells": restored}


def default_output_path(input_path: Path, suffix: str) -> Path:
    candidate = input_path.with_name(f"{input_path.stem}_{suffix}{input_path.suffix}")
    counter = 2
    while candidate.exists():
        candidate = input_path.with_name(f"{input_path.stem}_{suffix}_{counter}{input_path.suffix}")
        counter += 1
    return candidate


def launch_gui() -> None:
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
    except ImportError as exc:
        raise RuntimeError(
            "Tkinter is not available in this Python installation. "
            "You can still use the command-line interface."
        ) from exc

    root = tk.Tk()
    root.title(APP_NAME)
    root.geometry("820x700")
    root.minsize(720, 640)
    root.configure(bg="#f3f6fb")

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    bg, card_bg = "#f3f6fb", "#ffffff"
    text_color, muted = "#172033", "#65738b"
    accent, accent_dark = "#2563eb", "#1d4ed8"

    style.configure(".", font=("Segoe UI", 10))
    style.configure("TFrame", background=bg)
    style.configure("Card.TFrame", background=card_bg)
    style.configure("TLabel", background=bg, foreground=text_color)
    style.configure("Muted.TLabel", background=bg, foreground=muted)
    style.configure("Card.TLabel", background=card_bg, foreground=text_color)
    style.configure("Title.TLabel", background=bg, foreground=text_color,
                    font=("Segoe UI", 22, "bold"))
    style.configure("Subtitle.TLabel", background=bg, foreground=muted)
    style.configure("Section.TLabel", background=card_bg, foreground=text_color,
                    font=("Segoe UI", 11, "bold"))
    style.configure("TEntry", padding=9, fieldbackground="#ffffff")
    style.configure("TRadiobutton", background=card_bg, foreground=text_color,
                    font=("Segoe UI", 10), padding=(2, 7))
    style.configure("TButton", padding=(12, 8), font=("Segoe UI", 9, "bold"))
    style.configure("Accent.TButton", background=accent, foreground="#ffffff",
                    borderwidth=0, padding=(16, 10))
    style.map("Accent.TButton", background=[("active", accent_dark), ("pressed", accent_dark)])
    style.configure("Secondary.TButton", background="#eaf0f9",
                    foreground="#24334d", borderwidth=0)
    style.map("Secondary.TButton", background=[("active", "#dbe5f3")])

    input_var = tk.StringVar()
    output_var = tk.StringVar()
    mode_var = tk.StringVar(value="auto")
    status_var = tk.StringVar(value="Ready — choose a Jupyter Notebook to get started.")

    outer = ttk.Frame(root, padding=(28, 24))
    outer.pack(fill="both", expand=True)

    header = ttk.Frame(outer)
    header.pack(fill="x", pady=(0, 20))
    ttk.Label(header, text="Notebook RTL Formatter", style="Title.TLabel").pack(anchor="w")
    ttk.Label(
        header,
        text="Fix Markdown direction and alignment for Persian, Arabic, Hebrew, and other RTL scripts.",
        style="Subtitle.TLabel", wraplength=740,
    ).pack(anchor="w", pady=(6, 0))

    def make_card(parent, padding=18):
        frame = ttk.Frame(parent, style="Card.TFrame", padding=padding)
        frame.pack(fill="x", pady=(0, 14))
        return frame

    files_card = make_card(outer)
    ttk.Label(files_card, text="NOTEBOOK FILES", style="Section.TLabel").pack(anchor="w", pady=(0, 12))
    ttk.Label(files_card, text="Input notebook", style="Card.TLabel").pack(anchor="w")
    input_row = ttk.Frame(files_card, style="Card.TFrame")
    input_row.pack(fill="x", pady=(5, 12))
    ttk.Entry(input_row, textvariable=input_var).pack(side="left", fill="x", expand=True, ipady=2)

    def choose_input():
        path = filedialog.askopenfilename(
            title="Select a Jupyter Notebook",
            filetypes=[("Jupyter Notebook", "*.ipynb"), ("All files", "*.*")],
        )
        if path:
            input_var.set(path)
            selected = Path(path)
            output_var.set(str(default_output_path(selected, "RTL")))
            status_var.set(f"Selected: {selected.name}")

    ttk.Button(input_row, text="Browse…", style="Secondary.TButton",
               command=choose_input).pack(side="left", padx=(9, 0))

    ttk.Label(files_card, text="Output notebook", style="Card.TLabel").pack(anchor="w")
    output_row = ttk.Frame(files_card, style="Card.TFrame")
    output_row.pack(fill="x", pady=(5, 0))
    ttk.Entry(output_row, textvariable=output_var).pack(side="left", fill="x", expand=True, ipady=2)

    def choose_output():
        initial = output_var.get() or "notebook_RTL.ipynb"
        path = filedialog.asksaveasfilename(
            title="Save formatted notebook", defaultextension=".ipynb",
            initialfile=Path(initial).name,
            filetypes=[("Jupyter Notebook", "*.ipynb")],
        )
        if path:
            output_var.set(path)

    ttk.Button(output_row, text="Save as…", style="Secondary.TButton",
               command=choose_output).pack(side="left", padx=(9, 0))

    mode_card = make_card(outer)
    ttk.Label(mode_card, text="PROCESSING MODE", style="Section.TLabel").pack(anchor="w", pady=(0, 8))
    ttk.Radiobutton(
        mode_card,
        text="Auto-detect RTL — format Markdown cells containing RTL-script text; keep English-only cells left-to-right.",
        variable=mode_var, value="auto",
    ).pack(anchor="w")
    ttk.Radiobutton(
        mode_card,
        text="All Markdown cells — process every Markdown cell, including English-only content.",
        variable=mode_var, value="all",
    ).pack(anchor="w")

    info_card = make_card(outer)
    ttk.Label(info_card, text="SAFE AND REVERSIBLE", style="Section.TLabel").pack(anchor="w", pady=(0, 7))
    ttk.Label(
        info_card,
        text=("The original notebook is never overwritten. Original Markdown is saved in cell metadata "
              "so it can be restored later. Code cells, outputs, and execution data remain untouched."),
        style="Card.TLabel", wraplength=720, justify="left",
    ).pack(anchor="w")

    actions = ttk.Frame(outer)
    actions.pack(fill="x", pady=(2, 12))

    def validate_paths():
        if not input_var.get().strip():
            messagebox.showwarning(APP_NAME, "Please select an input notebook first.")
            return None
        inp = Path(input_var.get().strip()).expanduser()
        if not inp.exists():
            messagebox.showerror(APP_NAME, "The input file could not be found.")
            return None
        if inp.suffix.lower() != ".ipynb":
            messagebox.showwarning(APP_NAME, "Please choose a .ipynb Jupyter Notebook file.")
            return None
        out_text = output_var.get().strip()
        out = Path(out_text).expanduser() if out_text else default_output_path(inp, "RTL")
        if inp.resolve() == out.resolve():
            messagebox.showerror(APP_NAME, "The output file must be different from the original file.")
            return None
        return inp, out

    def apply_clicked():
        paths = validate_paths()
        if not paths:
            return
        inp, out = paths
        try:
            stats = apply_to_notebook(inp, out, force_all=(mode_var.get() == "all"))
        except Exception as exc:
            messagebox.showerror(APP_NAME, str(exc))
            status_var.set("Formatting failed. Check the error message.")
            return
        output_var.set(str(out))
        status_var.set(f"Completed successfully: {out.name}")
        messagebox.showinfo(
            APP_NAME,
            "Your formatted notebook is ready.\n\n"
            f"Markdown cells formatted: {stats['converted_markdown_cells']}\n"
            f"English-only cells skipped: {stats['skipped_english_markdown_cells']}\n"
            f"Code cells left untouched: {stats['code_cells_untouched']}\n\n"
            f"Output file:\n{out}",
        )

    def restore_clicked():
        paths = validate_paths()
        if not paths:
            return
        inp, out = paths
        if not messagebox.askyesno(
            APP_NAME,
            "This restores the original Markdown stored in notebook metadata. "
            "Any edits made to formatted HTML cells after conversion will be replaced. Continue?",
        ):
            return
        try:
            stats = restore_notebook(inp, out)
        except Exception as exc:
            messagebox.showerror(APP_NAME, str(exc))
            status_var.set("Restore failed. Check the error message.")
            return
        output_var.set(str(out))
        status_var.set(f"Restored successfully: {out.name}")
        messagebox.showinfo(
            APP_NAME,
            "The original Markdown has been restored.\n"
            f"Cells restored: {stats['restored_markdown_cells']}\n\n"
            f"Output file:\n{out}",
        )

    ttk.Button(actions, text="Format Notebook", style="Accent.TButton",
               command=apply_clicked).pack(side="left")
    ttk.Button(actions, text="Restore Original Markdown", style="Secondary.TButton",
               command=restore_clicked).pack(side="left", padx=(9, 0))

    footer = ttk.Frame(outer)
    footer.pack(fill="x", side="bottom", pady=(8, 0))
    ttk.Separator(footer).pack(fill="x", pady=(0, 12))
    ttk.Label(footer, textvariable=status_var, style="Muted.TLabel",
              wraplength=740).pack(anchor="w")
    ttk.Label(
        footer,
        text="Tip: Open the generated notebook in VS Code and run Markdown cells with Shift+Enter.",
        style="Muted.TLabel", wraplength=740,
    ).pack(anchor="w", pady=(7, 0))

    root.mainloop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument("input", nargs="?", help="Path to the input .ipynb file")
    parser.add_argument("-o", "--output", help="Path to the output .ipynb file")
    parser.add_argument("--all", action="store_true", help="Process all Markdown cells, including English-only cells")
    parser.add_argument("--restore", action="store_true", help="Restore original Markdown stored in metadata")
    args = parser.parse_args(argv)

    if not args.input:
        try:
            launch_gui()
            return 0
        except Exception as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    input_path = Path(args.input).expanduser()
    suffix = "RESTORED" if args.restore else "RTL"
    output_path = Path(args.output).expanduser() if args.output else default_output_path(input_path, suffix)

    try:
        if args.restore:
            if args.all:
                parser.error("Do not use --restore and --all together.")
            stats = restore_notebook(input_path, output_path)
        else:
            stats = apply_to_notebook(input_path, output_path, force_all=args.all)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Done. Output file: {output_path}")
    for key, value in stats.items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
