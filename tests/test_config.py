from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from voidbot.config import load_config


class ConfigLoadingTests(unittest.TestCase):
    def test_loads_current_directory_config_when_flag_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            config_path = temp_path / "config.json"
            config_path.write_text(
                json.dumps(
                    {
                        "provider": "zhipu_coding_plan",
                        "api_key": "test-key",
                        "model": "glm-4.7",
                    }
                ),
                encoding="utf-8",
            )
            with patch.dict(os.environ, {}, clear=False):
                current = os.getcwd()
                try:
                    os.chdir(temp_path)
                    config = load_config(None)
                finally:
                    os.chdir(current)

        self.assertEqual(config.provider, "zhipu_coding_plan")
        self.assertEqual(config.api_key, "test-key")
        self.assertEqual(config.model, "glm-4.7")

    def test_loads_nested_channel_settings(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "config.json"
            config_path.write_text(
                json.dumps(
                    {
                        "api_key": "test-key",
                        "channels": {
                            "feishu": {
                                "enabled": True,
                                "app_id": "cli_a",
                                "app_secret": "cli_s",
                                "group_policy": "open",
                            },
                            "qq": {
                                "enabled": True,
                                "app_id": "qq_a",
                                "secret": "qq_s",
                            },
                        },
                    }
                ),
                encoding="utf-8",
            )
            config = load_config(config_path)

        self.assertTrue(config.channels.feishu.enabled)
        self.assertEqual(config.channels.feishu.app_id, "cli_a")
        self.assertEqual(config.channels.feishu.group_policy, "open")
        self.assertTrue(config.channels.qq.enabled)
        self.assertEqual(config.channels.qq.secret, "qq_s")


if __name__ == "__main__":
    unittest.main()
