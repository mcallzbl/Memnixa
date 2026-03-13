from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

from voidbot.tools import build_default_tool_registry


class ToolRegistryTests(unittest.TestCase):
    def test_validation_rejects_unexpected_fields(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            workspace = Path(temp_dir)
            (workspace / "hello.txt").write_text("hello", encoding="utf-8")
            registry = build_default_tool_registry(workspace)

            result = registry.execute(
                "read_file",
                {"path": "hello.txt", "unexpected": True},
            )

        self.assertFalse(result.ok)
        self.assertEqual(result.error, {"code": "validation_error", "message": "unexpected fields: 'unexpected'"})

    def test_read_file_returns_paginated_structured_result(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            workspace = Path(temp_dir)
            content = "a" * 2500
            (workspace / "big.txt").write_text(content, encoding="utf-8")
            registry = build_default_tool_registry(workspace)

            result = registry.execute(
                "read_file",
                {"path": "big.txt", "page": 2, "page_size": 1000},
            )

        self.assertTrue(result.ok)
        self.assertEqual(result.data["path"], "big.txt")
        self.assertEqual(result.data["content"], content[1000:2000])
        self.assertEqual(result.meta["pagination"]["page"], 2)
        self.assertEqual(result.meta["pagination"]["total_pages"], 3)
        self.assertTrue(result.meta["pagination"]["has_next_page"])

    def test_run_command_supports_follow_up_pagination_without_rerun(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            workspace = Path(temp_dir)
            registry = build_default_tool_registry(workspace)
            command = (
                f'{sys.executable} -c '
                "\"print(''.join(str(i % 10) for i in range(5000)))\""
            )

            first = registry.execute(
                "run_command",
                {"command": command, "stream": "stdout", "page_size": 1999},
            )

            self.assertTrue(first.ok)
            execution_id = first.data["execution_id"]

            second = registry.execute(
                "run_command",
                {
                    "execution_id": execution_id,
                    "stream": "stdout",
                    "page": 2,
                    "page_size": 1999,
                },
            )

        self.assertTrue(second.ok)
        self.assertEqual(second.data["execution_id"], execution_id)
        self.assertEqual(second.meta["pagination"]["page"], 2)
        self.assertEqual(second.meta["pagination"]["total_pages"], 3)
        self.assertEqual(len(first.data["content"]), 1999)
        self.assertEqual(len(second.data["content"]), 1999)
        self.assertNotEqual(first.data["content"], second.data["content"])


if __name__ == "__main__":
    unittest.main()
