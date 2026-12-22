# 📝 Notebook RTL Formatter

<p align="center">
  <strong>A lightweight and reversible tool for fixing RTL text direction and alignment in Jupyter Notebook Markdown cells.</strong>
  <br />
  <em>Designed for a better Persian, Arabic, Hebrew, and multilingual writing experience in VS Code.</em>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white" alt="Windows" />
  <img src="https://img.shields.io/badge/License-MIT-green.svg" alt="MIT License" />
  <img src="https://img.shields.io/badge/Status-Open%20Source-brightgreen" alt="Open Source" />
</p>

---

## 📌 Overview

Writing in Persian, Arabic, Hebrew, and other right-to-left (RTL) languages inside Jupyter Notebook Markdown cells can be frustrating, especially when working with **VS Code**.

Mixed RTL and left-to-right (LTR) content often causes inconsistent text alignment and direction, making notebooks difficult to read.

**Notebook RTL Formatter** solves this problem by detecting RTL-script content and applying the appropriate text direction and alignment at the individual Markdown block level.

It preserves English text, inline code, fenced code blocks, and mathematical expressions while keeping the original Markdown source recoverable.

## ✨ Features

| Feature | Description |
|---|---|
| 🌐 RTL Script Detection | Supports Persian, Arabic, Hebrew, and other common RTL writing systems. |
| 🔀 Mixed-Language Support | Applies direction and alignment independently to Markdown blocks. |
| ↔️ Automatic Alignment | RTL paragraphs are right-aligned, while English-only blocks remain left-aligned. |
| 🔒 Safe Processing | Creates a new notebook without overwriting the original. |
| ↩️ Reversible Conversion | Stores original Markdown sources in notebook cell metadata for restoration. |
| 💻 Code Preservation | Leaves code cells, outputs, inline code, and fenced code blocks untouched. |
| ∑ Math Protection | Preserves common MathJax and LaTeX delimiters during conversion. |
| ⚙️ Two Processing Modes | Automatically detects RTL-containing cells or processes every Markdown cell. |
| 🔐 Local Processing | Notebook content is processed locally and is not uploaded to external services. |

## 🖼️ Preview

Notebook RTL Formatter features a simple desktop GUI for formatting Jupyter Notebooks with proper RTL text direction and alignment.

<p align="center">  <img src="assets/notebook-rtl-formatter-gui.png" alt="Notebook RTL Formatter - Windows desktop application" width="750"> </p>

**How to use it:**

1. Select an input `.ipynb` notebook.
2. Choose between automatic RTL detection and processing all Markdown cells.
3. Select an output location.
4. Click **Format Notebook** to generate the formatted notebook.
5. Open the generated `_RTL.ipynb` file in VS Code.

> 💡 You can also restore the original Markdown content whenever needed.

## 🛠️ Requirements

Before running the application, make sure you have:

- **Operating System:** Windows (for the included `.bat` launcher).
- **Python:** Version 3.10 or newer.
- **VS Code:** With the Jupyter extension installed.
- **Python Dependency:** `mistune` 3.x.
- **Tkinter:** Usually included with the standard Windows Python installer.

## 🚀 Getting Started

### 🪟 Windows (Recommended)

The easiest way to launch the application is through the included batch file.

1. Download or clone this repository.
2. Extract the ZIP archive if you downloaded one.
3. Double-click `run_windows.bat`.
4. The launcher will install the required Python dependency if necessary.
5. Select your notebook and click **Format Notebook**.
6. Open the generated `_RTL.ipynb` file in VS Code.

### 📦 Manual Installation

If you prefer running the application manually:

```bash
py -3 -m pip install -r requirements.txt
py -3 notebook_rtl_formatter.py
```

### ⌨️ Command-Line Usage

The formatter also supports command-line execution.

**1. Automatically detect RTL content**

```bash
py -3 notebook_rtl_formatter.py "my_notebook.ipynb"
```

**2. Process all Markdown cells**

```bash
py -3 notebook_rtl_formatter.py "my_notebook.ipynb" --all
```

**3. Specify an output file**

```bash
py -3 notebook_rtl_formatter.py "my_notebook.ipynb" -o "my_notebook_RTL.ipynb"
```

**4. Restore the original Markdown**

```bash
py -3 notebook_rtl_formatter.py "my_notebook_RTL.ipynb" --restore -o "my_notebook_restored.ipynb"
```

## ⚙️ How It Works

Notebook RTL Formatter processes notebooks through the following steps:

1. **Notebook Parsing:** Reads the notebook's JSON structure.
2. **RTL Detection:** Inspects Markdown cells and identifies content containing RTL-script characters.
3. **Markdown Processing:** Renders Markdown prose to HTML and assigns direction and alignment to individual block elements.
4. **Content Protection:** Protects inline code, LaTeX expressions, and fenced code blocks from prose conversion.
5. **Metadata Storage:** Saves the original Markdown source in each processed cell's metadata.
6. **Output Generation:** Writes the formatted notebook to a separate output file.

The `--restore` option retrieves the original Markdown source from cell metadata and restores the original content.

## ⚠️ Important Notes

- Always keep your original notebook or a backup before using the formatter.
- Formatted Markdown cells contain HTML in their source. Use **Restore Original Markdown** before making substantial edits to those cells in Markdown form.
- If you edit a formatted HTML cell after conversion, restoring it will replace those edits with the original Markdown saved in metadata.
- The formatter changes Markdown cell rendering only. It does not modify text printed by Python code or HTML generated by notebook outputs.
- Rendering may vary slightly depending on your VS Code version and the installed Jupyter extension.

## 📁 Project Structure

```text
Notebook-RTL-Formatter/
│
├── assets/
│   └── notebook-rtl-formatter-gui.png
│
├── notebook_rtl_formatter.py
├── run_windows.bat
├── requirements.txt
├── test_rtl_formatter.py
├── LICENSE.txt
├── README.md
└── .gitignore
```

## 🧪 Tests

Automated tests are included to verify the formatter's behavior.

Run the test suite using:

```bash
python -m unittest -v
```

## 📄 License

This project is distributed under the **[MIT License](LICENSE.txt)**.

## 🤖 Credits & Development

This project was created with assistance from **OpenAI GPT**.

The implementation and documentation were generated with AI assistance. The project owner provided oversight, reviewed the generated work, and directed the requested changes.

## 🤝 Contributing

Suggestions, bug reports, and improvements are welcome!

If you encounter an issue or have an idea for a new feature, feel free to:

- Open an [Issue](../../issues).
- Submit a [Pull Request](../../pulls).

---

<p align="center">
  <strong>Made for a better RTL writing experience in Jupyter Notebooks. ❤️</strong>
  <br />
  <sub>Persian, Arabic, Hebrew, and beyond.</sub>
</p>