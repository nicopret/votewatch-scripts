import unittest

from lib.normalize.party import normalize_party


class NormalizePartyTests(unittest.TestCase):
    def assert_party(self, raw_party, expected_party, expected_label, raw_abbreviation=None):
        normalized = normalize_party(raw_party, raw_abbreviation)
        self.assertEqual(expected_party, normalized["party"])
        self.assertEqual(expected_label, normalized["partyLabel"])

    def test_lab_variants(self):
        self.assert_party("Lab", "labour", "Labour")
        self.assert_party("LAB", "labour", "Labour")
        self.assert_party("Labour Party", "labour", "Labour")

    def test_conservative_variants(self):
        self.assert_party("Con", "conservative", "Conservative")
        self.assert_party("Conservative Party", "conservative", "Conservative")

    def test_libdem_variants(self):
        self.assert_party("LD", "libdem", "Liberal Democrat")
        self.assert_party("Liberal Democrats", "libdem", "Liberal Democrat")

    def test_other_major_parties(self):
        self.assert_party("SNP", "snp", "SNP")
        self.assert_party("Grn", "green", "Green")
        self.assert_party("REF", "reform", "Reform UK")
        self.assert_party("Reform UK", "reform", "Reform UK")
        self.assert_party("PC", "plaid", "Plaid Cymru")
        self.assert_party("Plaid Cymru", "plaid", "Plaid Cymru")
        self.assert_party("DUP", "dup", "DUP")
        self.assert_party("SF", "sinn_fein", "Sinn F\u00e9in")
        self.assert_party("Sinn F\u00e9in", "sinn_fein", "Sinn F\u00e9in")
        self.assert_party("Ind", "independent", "Independent")
        self.assert_party("Speaker", "speaker", "Speaker")

    def test_blank_falls_back_to_other(self):
        normalized = normalize_party(None)
        self.assertEqual("other", normalized["party"])
        self.assertEqual("Other", normalized["partyLabel"])
        self.assertIsNone(normalized["rawParty"])

    def test_unknown_preserves_raw_label(self):
        normalized = normalize_party("unknown test string")
        self.assertEqual("other", normalized["party"])
        self.assertEqual("unknown test string", normalized["partyLabel"])
        self.assertEqual("unknown test string", normalized["rawParty"])


if __name__ == "__main__":
    unittest.main()
