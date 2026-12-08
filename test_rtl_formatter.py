"""Small automated checks for Notebook RTL Formatter."""

import json
import tempfile
import unittest
from pathlib import Path

from notebook_rtl_formatter import apply_to_notebook, restore_notebook, _direction_for_text, contains_rtl


class NotebookRTLFormatterTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.base = Path(self.temp_dir.name)
        self.input_path = self.base / "sample.ipynb"
        self.rtl_path = self.base / "sample_RTL.ipynb"
        self.restored_path = self.base / "sample_restored.ipynb"

        self.original = {
            "cells": [
                {
                    "cell_type": "markdown",
                    "metadata": {"tags": ["intro"]},
                    "source": [
                        "# آموزش NetworkX در پایتون\n",
                        "\n",
                        "متن فارسی با `nx.Graph()`\n",
                        "\n",
                        "```mermaid\n",
                        "graph TD\n",
                        " A-->B\n",
                        "```\n",
                    ],
                },
                {
                    "cell_type": "markdown",
                    "metadata": {},
                    "source": "An English-only paragraph.",
                },
                {
                    "cell_type": "code",
                    "metadata": {},
                    "execution_count": 1,
                    "outputs": [{"output_type": "stream", "name": "stdout", "text": ["ok\n"]}],
                    "source": ["print('ok')\n"],
                },
            ],
            "metadata": {"kernelspec": {"name": "python3"}},
            "nbformat": 4,
            "nbformat_minor": 5,
        }
        self.input_path.write_text(json.dumps(self.original, ensure_ascii=False), encoding="utf-8")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_auto_detect_and_preserve_code_cells_and_fences(self):
        stats = apply_to_notebook(self.input_path, self.rtl_path)
        result = json.loads(self.rtl_path.read_text(encoding="utf-8"))

        self.assertEqual(stats["converted_markdown_cells"], 1)
        self.assertEqual(stats["skipped_english_markdown_cells"], 1)
        self.assertEqual(result["cells"][0]["cell_type"], "markdown")
        formatted_source = "".join(result["cells"][0]["source"])
        self.assertIn('dir="rtl"', formatted_source)
        self.assertIn('<code dir="ltr"', formatted_source)
        self.assertIn("```mermaid", formatted_source)
        self.assertEqual(result["cells"][1]["source"], "An English-only paragraph.")
        self.assertEqual(result["cells"][2], self.original["cells"][2])

    def test_restore_recovers_exact_original_markdown_sources(self):
        apply_to_notebook(self.input_path, self.rtl_path)
        restore_notebook(self.rtl_path, self.restored_path)
        restored = json.loads(self.restored_path.read_text(encoding="utf-8"))

        self.assertEqual(restored["cells"][0]["source"], self.original["cells"][0]["source"])
        self.assertEqual(restored["cells"][1]["source"], self.original["cells"][1]["source"])
        self.assertEqual(restored["cells"][2], self.original["cells"][2])
        self.assertNotIn("notebook_rtl_formatter", restored.get("metadata", {}))

    def test_detects_multiple_rtl_writing_systems(self):
        self.assertTrue(contains_rtl("متن فارسی"))
        self.assertTrue(contains_rtl("مرحبا بالعالم"))
        self.assertTrue(contains_rtl("שלום עולם"))
        self.assertTrue(contains_rtl("اردو زبان"))

    def test_direction_is_selected_for_mixed_and_english_text(self):
        self.assertEqual(_direction_for_text("این یک متن فارسی است."), "rtl")
        self.assertEqual(_direction_for_text("مرحبا بالعالم"), "rtl")
        self.assertEqual(_direction_for_text("שלום עולם"), "rtl")
        self.assertEqual(_direction_for_text("This is an English paragraph."), "ltr")
        self.assertEqual(_direction_for_text("Python code and توضیح فارسی"), "rtl")


if __name__ == "__main__":
    unittest.main(verbosity=2)
