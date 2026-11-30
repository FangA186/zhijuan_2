"""Engine switch contract: explicit selection, no silent cross-engine fallback."""
from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from services.agent_runtime import get_agent_runner
from services.agent_runtime.dsh.adapter import DshAgentAdapter


class EngineFactoryTests(unittest.TestCase):
    def test_explicit_engine_selection(self):
        self.assertIsInstance(get_agent_runner("deepseek_harness", default_model="m"), DshAgentAdapter)
        hermes = get_agent_runner("hermes", default_model="m", timeout=120)
        self.assertTrue(hasattr(hermes, "get_terminal"))
        self.assertTrue(hasattr(hermes, "run_stage"))
        with self.assertRaises(ValueError):
            get_agent_runner("other")

    def test_default_engine_is_deepseek_harness(self):
        from services.api.settings import Settings
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ZHIJUAN_AGENT_ENGINE", None)
            self.assertEqual(Settings().agent_engine, "deepseek_harness")

    def test_hermes_is_the_explicit_rollback_switch(self):
        from services.api.settings import Settings
        with patch.dict(os.environ, {"ZHIJUAN_AGENT_ENGINE": "hermes"}):
            self.assertEqual(Settings().agent_engine, "hermes")


if __name__ == "__main__":
    unittest.main()