import unittest

from lib.pipeline.upload_json_to_dynamo import normalize_records, resolve_event


class UploadJsonToDynamoTests(unittest.TestCase):
    def test_normalize_records_slugifies_primary_key(self):
        records = [
            {
                "properties": {
                    "PCON24NM": "Aberdeen North",
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[1.23456, 2.34567], [3.45678, 4.56789]]],
                },
            }
        ]

        normalized = normalize_records(
            records,
            primary_key_mapping={
                "sourceField": "properties.PCON24NM",
                "transform": "slugify",
                "targetField": "constituencySlug",
            },
            sort_key_mapping={
                "sourceValue": "2026-05-04",
                "targetField": "date",
            },
        )

        self.assertEqual(1, len(normalized))
        self.assertEqual("aberdeen-north", normalized[0]["constituencySlug"])
        self.assertEqual("2026-05-04", normalized[0]["date"])
        self.assertIn("geometryCompressed", normalized[0])
        self.assertEqual("gzip+base64+quantized", normalized[0]["geometryEncoding"])

    def test_resolve_event_accepts_slugify_transform(self):
        payload = resolve_event(
            {
                "bucket": "bucket-name",
                "key": "raw/constituencies/sample.geojson",
                "tableName": "votewatch-national-map",
                "recordsPath": "features",
                "primaryKeyMapping": {
                    "sourceField": "properties.PCON24NM",
                    "transform": "slugify",
                    "targetField": "constituencySlug",
                },
                "sortKeyMapping": {
                    "sourceValue": "2026-05-04",
                    "targetField": "date",
                },
            }
        )

        self.assertEqual("slugify", payload["primaryKeyMapping"]["transform"])

    def test_resolve_event_rejects_unknown_transform(self):
        with self.assertRaisesRegex(ValueError, "Unsupported mapping transform"):
            resolve_event(
                {
                    "bucket": "bucket-name",
                    "key": "raw/constituencies/sample.geojson",
                    "tableName": "votewatch-national-map",
                    "primaryKeyMapping": {
                        "sourceField": "properties.PCON24NM",
                        "transform": "uppercase",
                        "targetField": "constituencySlug",
                    },
                    "sortKeyMapping": {
                        "sourceValue": "2026-05-04",
                        "targetField": "date",
                    },
                }
            )


if __name__ == "__main__":
    unittest.main()
