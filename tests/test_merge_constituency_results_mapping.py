import unittest

from lib.pipeline.merge_constituencies import build_results_records


class MergeConstituencyResultsMappingTests(unittest.TestCase):
    def test_results_by_constituency_row_maps_expected_fields(self):
        rows = [
            {
                "ONS ID": "E14001064",
                "Constituency name": "Aldridge-Brownhills",
                "Region name": "West Midlands",
                "Country name": "England",
                "Constituency type": "Borough",
                "Member first name": "Wendy",
                "Member surname": "Morton",
                "First party": "Con",
                "Electorate": "70268",
                "Valid votes": "40912",
                "Invalid votes": "156",
                "Majority": "4294",
                "Con": "15901",
                "Lab": "11607",
                "LD": "1755",
            }
        ]

        records = build_results_records(rows, default_election_date="2024-07-04")
        self.assertEqual(1, len(records))

        record = records[0]
        self.assertEqual("E14001064", record["constituencyCode"])
        self.assertEqual("Aldridge-Brownhills", record["constituencyName"])
        self.assertEqual("Borough", record["constituencyType"])
        self.assertEqual("West Midlands", record["region"])
        self.assertEqual("England", record["country"])
        self.assertEqual("Wendy Morton", record["candidateName"])
        self.assertEqual("Con", record["rawWinningParty"])
        self.assertEqual("conservative", record["winningParty"])
        self.assertEqual("Conservative", record["winningPartyLabel"])
        self.assertEqual(15901, record["winnerVotes"])
        self.assertEqual(70268, record["electorate"])
        self.assertEqual(40912, record["validVotes"])
        self.assertEqual(156, record["invalidVotes"])
        self.assertEqual(4294, record["majority"])
        self.assertAlmostEqual(58.22, record["turnout"])

    def test_parliament_candidacies_row_maps_expected_fields(self):
        rows = [
            {
                "General election polling date": "2024-07-04",
                "General election is notional": "false",
                "Country name": "England",
                "English region name": "Yorkshire and The Humber",
                "Constituency name": "Gainsborough",
                "Constituency geographic code": "E14000711",
                "Constituency designation": "County",
                "Electorate": "75422",
                "Election polling date": "2024-07-04",
                "Election is by-election": "false",
                "Election valid vote count": "47001",
                "Election invalid vote count": "211",
                "Candidate family name": "Leigh",
                "Candidate given name": "Edward",
                "Main party name": "Conservative",
                "Main party abbreviation": "Con",
                "Candidate vote count": "22225",
                "Candidate vote share": "0.472862",
                "Majority": "5231",
                "Candidate result position": "1",
            },
            {
                "General election polling date": "2024-07-04",
                "General election is notional": "false",
                "Country name": "England",
                "English region name": "Yorkshire and The Humber",
                "Constituency name": "Gainsborough",
                "Constituency geographic code": "E14000711",
                "Constituency designation": "County",
                "Electorate": "75422",
                "Election polling date": "2024-07-04",
                "Election is by-election": "false",
                "Election valid vote count": "47001",
                "Election invalid vote count": "211",
                "Candidate family name": "Example",
                "Candidate given name": "Labour",
                "Main party name": "Labour",
                "Main party abbreviation": "Lab",
                "Candidate vote count": "16994",
                "Candidate vote share": "0.361566",
                "Majority": "5231",
                "Candidate result position": "2",
            },
        ]

        records = build_results_records(rows, default_election_date="2024-07-04")
        self.assertEqual(1, len(records))

        record = records[0]
        self.assertEqual("E14000711", record["constituencyCode"])
        self.assertEqual("Gainsborough", record["constituencyName"])
        self.assertEqual("County", record["constituencyType"])
        self.assertEqual("Yorkshire and The Humber", record["region"])
        self.assertEqual("England", record["country"])
        self.assertEqual("Edward Leigh", record["candidateName"])
        self.assertEqual("Con", record["rawWinningParty"])
        self.assertEqual("conservative", record["winningParty"])
        self.assertEqual("Conservative", record["winningPartyLabel"])
        self.assertEqual(22225, record["winnerVotes"])
        self.assertEqual(75422, record["electorate"])
        self.assertEqual(47001, record["validVotes"])
        self.assertEqual(211, record["invalidVotes"])
        self.assertEqual(5231, record["majority"])
        self.assertAlmostEqual(62.32, record["turnout"])


if __name__ == "__main__":
    unittest.main()
