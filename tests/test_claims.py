import unittest

from jarproof.claims import ClaimError, parse


def doc(**claim):
    base = {"id": "c1", "method": "a.B#m(long)", "statement": "does a thing", "examples": [{"args": [1], "returns": 2}]}
    base.update(claim)
    return {"schema": "jarproof/claims@1", "claims": [base]}


class ClaimFormatTests(unittest.TestCase):
    def test_valid_claim(self):
        c = parse(doc())[0]
        self.assertEqual((c.class_name, c.method_name, c.params), ("a.B", "m", ["long"]))
        self.assertEqual(c.method, "a.B#m(long)")

    def test_no_arg_method_and_spaces_in_signature(self):
        c = parse(doc(method="a.B#m( java.math.BigDecimal , int )", examples=[{"args": ["1", 2], "returns": 3}]))[0]
        self.assertEqual(c.params, ["java.math.BigDecimal", "int"])
        c = parse(doc(method="a.B#next()", examples=[{"args": [], "returns": "x"}]))[0]
        self.assertEqual(c.params, [])

    def test_rejections(self):
        bad = [
            doc(method="a.B.m(long)"),
            doc(statement=""),
            doc(examples=[]),
            doc(examples=[{"args": [1]}]),
            doc(examples=[{"args": [1], "returns": 1, "throws": "X"}]),
            doc(examples=[{"args": [1, 2], "returns": 1}]),
            doc(id="has space"),
            {"schema": "other@1", "claims": []},
        ]
        for d in bad:
            with self.subTest(d=d), self.assertRaises(ClaimError):
                parse(d)

    def test_duplicate_ids(self):
        d = doc()
        d["claims"].append(dict(d["claims"][0]))
        with self.assertRaises(ClaimError):
            parse(d)

    def test_bare_list_is_accepted(self):
        self.assertEqual(len(parse(doc()["claims"])), 1)


if __name__ == "__main__":
    unittest.main()
