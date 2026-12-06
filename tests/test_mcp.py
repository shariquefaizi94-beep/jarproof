import json
import shutil
import tempfile
import unittest
from pathlib import Path

JAR = Path(__file__).resolve().parents[1] / "jarproof" / "examples" / "legacy-bank.jar"

try:
    from jarproof import mcp_server
except SystemExit:  # the optional 'mcp' extra is not installed
    mcp_server = None


@unittest.skipUnless(mcp_server and shutil.which("java"), "needs the mcp extra and a JDK")
class McpToolTests(unittest.TestCase):
    def test_inspect_and_verify_tools(self):
        classes = json.loads(mcp_server.jarproof_inspect(str(JAR)))
        self.assertIn("com.legacybank.ops.RetryPolicy", [c["name"] for c in classes])
        claims = {"claims": [{"id": "cap", "method": "com.legacybank.ops.RetryPolicy#delayMillis(int)",
                              "statement": "capped at 60 s", "examples": [{"args": [20], "returns": 60000}]}]}
        with tempfile.TemporaryDirectory() as tmp:
            out = json.loads(mcp_server.jarproof_verify(str(JAR), json.dumps(claims), tmp))
            self.assertEqual(out["results"][0]["verdict"], "REFUTED")
            self.assertTrue(Path(out["report_html"]).is_file())

    def test_rejects_bad_input(self):
        self.assertIn("error", json.loads(mcp_server.jarproof_verify(str(JAR), "{nope")))
        with self.assertRaises(ValueError):
            mcp_server.jarproof_inspect("/etc/passwd")


if __name__ == "__main__":
    unittest.main()
