"""Runs only when JARPROOF_VINEFLOWER points at a vineflower.jar (CI downloads it)."""
import os
import unittest
from pathlib import Path

from jarproof.decompile import decompile, vineflower_path

JAR = Path(__file__).resolve().parents[1] / "jarproof" / "examples" / "legacy-bank.jar"


@unittest.skipUnless(vineflower_path(), "set JARPROOF_VINEFLOWER to run")
class VineflowerTests(unittest.TestCase):
    def test_decompiles_to_java_source(self):
        result = decompile(JAR, "com.legacybank.billing.FeeCalculator")
        self.assertEqual(result.engine, "vineflower")
        self.assertIn("monthlyFee(long", result.source)
        self.assertIn("100000L", result.source)
        self.assertIn("IllegalArgumentException", result.source)


if __name__ == "__main__":
    unittest.main()
