"""End-to-end tests against the bundled legacy-bank.jar. Need a JDK 17+ on PATH."""
import io
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from jarproof.claims import load, parse
from jarproof.cli import main
from jarproof.inspect_jar import list_classes, method_exists
from jarproof.verify import INVALID, REFUTED, VERIFIED, verify

EXAMPLES = Path(__file__).resolve().parents[1] / "jarproof" / "examples"
JAR = EXAMPLES / "legacy-bank.jar"
CLAIMS = EXAMPLES / "legacy-bank.claims.json"

EXPECTED = {
    "fee-low-balance": VERIFIED,
    "fee-threshold-inclusive": REFUTED,
    "fee-rejects-negative": VERIFIED,
    "fee-annual": INVALID,
    "interest-two-decimals": VERIFIED,
    "interest-rounds-half-up": REFUTED,
    "account-number-mod97": VERIFIED,
    "account-number-rejects-spaces": REFUTED,
    "dormant-after-a-year": REFUTED,
    "only-active-can-withdraw": VERIFIED,
    "retry-backoff-60s-cap": REFUTED,
    "business-days-exclusive": VERIFIED,
    "transaction-id-stable": REFUTED,
}


@unittest.skipUnless(shutil.which("java"), "needs a JDK")
class EndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.report = verify(JAR, load(CLAIMS), cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_demo_verdict(self):
        got = {r.id: r.verdict for r in self.report.results}
        self.assertEqual(got, EXPECTED)
        self.assertFalse(self.report.passed)

    def test_refutation_evidence(self):
        r = {x.id: x for x in self.report.results}
        boundary = r["fee-threshold-inclusive"]
        failing = [e for e in boundary.examples if not e.passed]
        self.assertEqual((failing[0].args, failing[0].expected, failing[0].actual), ([100000], "2500", "1000"))
        self.assertIn("0.12", r["interest-rounds-half-up"].reason)
        self.assertIn("not pure", r["transaction-id-stable"].reason)
        self.assertIn("annualFee", r["fee-annual"].reason)

    def test_generated_tests_are_kept_and_rerunnable(self):
        files = sorted(p.name for p in (Path(self.tmp.name) / "tests").glob("*.java"))
        self.assertEqual(len(files), len(EXPECTED))

    def test_scale_sensitive_and_numeric_comparison(self):
        claims = parse([
            {"id": "scale", "method": "com.legacybank.billing.InterestCalculator#monthlyInterest(java.math.BigDecimal,java.math.BigDecimal)",
             "statement": "string pins the scale", "examples": [{"args": ["1200", "6"], "returns": "6"}]},
            {"id": "numeric", "method": "com.legacybank.billing.InterestCalculator#monthlyInterest(java.math.BigDecimal,java.math.BigDecimal)",
             "statement": "number ignores the scale", "examples": [{"args": ["1200", "6"], "returns": 6}]},
        ])
        with tempfile.TemporaryDirectory() as tmp:
            verdicts = {r.id: r.verdict for r in verify(JAR, claims, tmp).results}
        self.assertEqual(verdicts, {"scale": REFUTED, "numeric": VERIFIED})

    def test_inspect(self):
        self.assertIn("com.legacybank.billing.FeeCalculator", list_classes(JAR))
        self.assertTrue(method_exists(JAR, "com.legacybank.billing.FeeCalculator", "monthlyFee", ["long"]))
        self.assertFalse(method_exists(JAR, "com.legacybank.billing.FeeCalculator", "annualFee", ["long"]))


@unittest.skipUnless(shutil.which("java"), "needs a JDK")
class CliTests(unittest.TestCase):
    def run_cli(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(list(argv))
        return code, buf.getvalue()

    def test_verify_strict_exit_code_and_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out = self.run_cli("verify", str(JAR), str(CLAIMS), "--out", tmp, "--strict")
            self.assertEqual(code, 1)
            self.assertIn("6 verified · 6 refuted · 1 invalid · 0 errors", out)
            data = json.loads((Path(tmp) / "report.json").read_text())
            self.assertEqual(data["counts"], {"VERIFIED": 6, "REFUTED": 6, "INVALID": 1, "ERROR": 0})
            html = (Path(tmp) / "report.html").read_text()
            self.assertIn("JarProof report", html)
            self.assertIn("JarProofClaim", html)  # generated tests are embedded as evidence
            self.assertTrue((Path(tmp) / "report.md").read_text().startswith("# JarProof report"))

    def test_verify_passes_when_all_claims_hold(self):
        claims = {"claims": [{"id": "ok", "method": "com.legacybank.ops.RetryPolicy#delayMillis(int)",
                              "statement": "starts at 200 ms", "examples": [{"args": [1], "returns": 200}]}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "c.json"
            path.write_text(json.dumps(claims))
            code, _ = self.run_cli("verify", str(JAR), str(path), "--out", tmp, "--strict")
        self.assertEqual(code, 0)

    def test_bad_claims_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text("{not json")
            code, _ = self.run_cli("verify", str(JAR), str(path), "--out", tmp)
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
