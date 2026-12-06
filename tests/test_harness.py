import unittest

from jarproof.claims import parse
from jarproof.harness import UnsupportedValue, generate, literal


class LiteralTests(unittest.TestCase):
    def test_primitives_and_boxes(self):
        self.assertEqual(literal(5, "long"), "5L")
        self.assertEqual(literal(5, "int"), "(int) 5")
        self.assertEqual(literal(1.5, "double"), "1.5d")
        self.assertEqual(literal(True, "boolean"), "true")
        self.assertEqual(literal("x", "char"), "(char) 120")
        self.assertEqual(literal(7, "java.lang.Integer"), "(java.lang.Integer) (int) 7")

    def test_reference_types(self):
        self.assertEqual(literal('say "hi"\n', "java.lang.String"), '"say \\"hi\\"\\n"')
        self.assertEqual(literal("12.50", "java.math.BigDecimal"), 'new java.math.BigDecimal("12.50")')
        self.assertEqual(literal("2026-12-07", "java.time.LocalDate"), 'java.time.LocalDate.parse("2026-12-07")')
        self.assertEqual(literal([1, 2], "int[]"), "new int[]{(int) 1, (int) 2}")
        self.assertEqual(literal("ACTIVE", "com.x.Status"), 'enumOf("com.x.Status", "ACTIVE")')
        self.assertEqual(literal(None, "java.lang.String"), "null")

    def test_bad_values(self):
        for value, type_name in ((None, "int"), (1.5, "long"), ("x", "int"), (1, "boolean"), ("ab", "char"), ({}, "com.x.Y")):
            with self.subTest(value=value, type_name=type_name), self.assertRaises(UnsupportedValue):
                literal(value, type_name)

    def test_generated_program_mentions_claim_and_reruns(self):
        claim = parse([{"id": "c", "method": "a.B#m(long)", "statement": "doubles */ evil", "examples": [{"args": [2], "returns": 4}], "pure": True}])[0]
        src = generate(claim)
        self.assertIn("// Claim: doubles * / evil", src)
        self.assertIn('getDeclaredMethod("m", cls("long"))', src)
        self.assertEqual(src.count("emit("), 2 + 1)  # two calls for a pure claim, plus the helper definition


if __name__ == "__main__":
    unittest.main()
