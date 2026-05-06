from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError


Coordinate = tuple[float, float]
Edge = tuple[Coordinate, Coordinate]


def get_s3_client(s3_client: Any = None) -> Any:
    if s3_client is not None:
        return s3_client

    import boto3

    return boto3.client("s3")


def require_event_field(payload: dict[str, object], field_name: str) -> str:
    value = payload.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing required event field: {field_name}")
    return value.strip()


def resolve_event(event: dict[str, object] | None) -> dict[str, str]:
    payload = dict(event or {})
    return {
        "bucket": require_event_field(payload, "bucket"),
        "constituenciesKey": require_event_field(payload, "constituenciesKey"),
        "resultsKey": require_event_field(payload, "resultsKey"),
        "outputKey": require_event_field(payload, "outputKey"),
    }


def read_input_csv(file_path: str | Path = "input.csv") -> list[dict[str, str]]:
    csv_path = Path(file_path)

    with csv_path.open("r", newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file)
        return list(reader)


def read_geojson_geometries(
    file_path: str | Path = "maps.geojson",
) -> dict[str, dict[str, Any]]:
    return {
        geographic_code: record["geometry"]
        for geographic_code, record in read_geojson_constituencies(file_path).items()
    }


def read_geojson_constituencies(
    file_path: str | Path = "maps.geojson",
) -> dict[str, dict[str, Any]]:
    geojson_path = Path(file_path)
    geojson_data = json.loads(geojson_path.read_text(encoding="utf-8"))

    constituencies: dict[str, dict[str, Any]] = {}
    for feature in geojson_data.get("features", []):
        properties = feature.get("properties", {})
        geographic_code = properties.get("PCON24CD")
        constituency_name = properties.get("PCON24NM")
        geometry = feature.get("geometry")
        if geographic_code and constituency_name and geometry:
            constituencies[geographic_code] = {
                "constituency": constituency_name,
                "geometry": geometry,
            }

    return constituencies


def slugify_constituency_name(value: str) -> str:
    return value.strip().lower().replace(" ", "-")


def build_candidate_name(given_name: str, family_name: str) -> str:
    return f"{given_name.strip()} {family_name.strip()}".strip()


def parse_int(value: str) -> int:
    return int(value.strip())


def parse_vote_share(value: str) -> float:
    return round(float(value.strip()) * 100, 1)


def normalize_coordinate(point: list[float]) -> Coordinate:
    return (round(point[0], 12), round(point[1], 12))


def iter_polygon_rings(geometry: dict[str, Any]) -> list[list[list[float]]]:
    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates", [])

    if geometry_type == "Polygon":
        return coordinates
    if geometry_type == "MultiPolygon":
        return [ring for polygon in coordinates for ring in polygon]
    return []


def extract_geometry_edges(geometry: dict[str, Any]) -> set[Edge]:
    edges: set[Edge] = set()

    for ring in iter_polygon_rings(geometry):
        if len(ring) < 2:
            continue

        for index in range(len(ring) - 1):
            start = normalize_coordinate(ring[index])
            end = normalize_coordinate(ring[index + 1])
            if start == end:
                continue
            edges.add(tuple(sorted((start, end))))

    return edges


def build_constituency_neighbors(
    geojson_file_path: str | Path = "maps.geojson",
) -> dict[str, list[dict[str, str]]]:
    geojson_constituencies = read_geojson_constituencies(geojson_file_path)
    edge_to_codes: dict[Edge, set[str]] = {}

    for geographic_code, record in geojson_constituencies.items():
        geometry = record["geometry"]
        assert isinstance(geometry, dict)
        for edge in extract_geometry_edges(geometry):
            edge_to_codes.setdefault(edge, set()).add(geographic_code)

    neighboring_codes: dict[str, set[str]] = {
        geographic_code: set() for geographic_code in geojson_constituencies
    }

    for codes in edge_to_codes.values():
        if len(codes) < 2:
            continue

        for geographic_code in codes:
            neighboring_codes[geographic_code].update(
                neighbor_code
                for neighbor_code in codes
                if neighbor_code != geographic_code
            )

    return {
        geographic_code: [
            {
                "constituency": str(geojson_constituencies[neighbor_code]["constituency"]),
                "geographicCode": neighbor_code,
                "key": slugify_constituency_name(
                    str(geojson_constituencies[neighbor_code]["constituency"])
                ),
            }
            for neighbor_code in sorted(
                neighboring_codes[geographic_code],
                key=lambda code: str(geojson_constituencies[code]["constituency"]),
            )
        ]
        for geographic_code in geojson_constituencies
    }


def build_national_election_records(
    csv_file_path: str | Path = "input.csv",
    geojson_file_path: str | Path = "maps.geojson",
) -> list[dict[str, object]]:
    rows = read_input_csv(csv_file_path)
    geometries = read_geojson_geometries(geojson_file_path)
    neighboring_constituencies = build_constituency_neighbors(geojson_file_path)
    constituencies: dict[tuple[str, str, str], dict[str, object]] = {}
    seen_candidates: dict[tuple[str, str, str], set[tuple[str, str, str]]] = {}

    for row in rows:
        constituency = row["Constituency name"].strip()
        country = row["Country name"].strip()
        region = row["English region name"].strip()
        geographic_code = row["Constituency geographic code"].strip()
        key = slugify_constituency_name(constituency)
        dedupe_key = (country, constituency, key)

        if dedupe_key not in constituencies:
            constituency_record: dict[str, object] = {
                "country": country,
                "constituency": constituency,
                "electorate": parse_int(row["Electorate"]),
                "geographicCode": geographic_code,
                "geometry": geometries.get(geographic_code),
                "invalidVoteCount": parse_int(row["Election invalid vote count"]),
                "key": key,
                "neighboringConstituencies": neighboring_constituencies.get(
                    geographic_code, []
                ),
                "pollingDate": row["Election polling date"].strip(),
                "type": slugify_constituency_name(
                    row["Constituency designation"].strip()
                ),
                "validVoteCount": parse_int(row["Election valid vote count"]),
                "candidates": [],
            }
            if region:
                constituency_record["region"] = region
                constituency_record["regionSlug"] = slugify_constituency_name(region)

            constituencies[dedupe_key] = constituency_record
            seen_candidates[dedupe_key] = set()

        party = row["Main party name"].strip()
        candidate_name = build_candidate_name(
            row["Candidate given name"],
            row["Candidate family name"],
        )
        candidate_slug = slugify_constituency_name(candidate_name)
        candidate_key = (party, candidate_name, candidate_slug)

        if party and candidate_name and candidate_key not in seen_candidates[dedupe_key]:
            candidates = constituencies[dedupe_key]["candidates"]
            assert isinstance(candidates, list)
            candidates.append(
                {
                    "candidateName": candidate_name,
                    "candidateSlug": candidate_slug,
                    "partyName": party,
                    "partySlug": slugify_constituency_name(party),
                    "position": parse_int(row["Candidate result position"]),
                    "voteCount": parse_int(row["Candidate vote count"]),
                    "voteShare": parse_vote_share(row["Candidate vote share"]),
                }
            )
            seen_candidates[dedupe_key].add(candidate_key)

    return list(constituencies.values())


def write_output_json(
    csv_file_path: str | Path = "input.csv",
    json_file_path: str | Path = "output.json",
    geojson_file_path: str | Path = "maps.geojson",
) -> Path:
    document = {
        "nationalElectionRecords": build_national_election_records(
            csv_file_path=csv_file_path,
            geojson_file_path=geojson_file_path,
        )
    }
    output_path = Path(json_file_path)
    with output_path.open("w", encoding="utf-8") as json_file:
        json.dump(document, json_file, indent=2)

    return output_path


def download_s3_object(bucket: str, key: str, destination: Path, s3_client: Any = None) -> Path:
    client = get_s3_client(s3_client)
    destination.parent.mkdir(parents=True, exist_ok=True)
    client.download_file(bucket, key, str(destination))
    return destination


def upload_json_to_s3(bucket: str, key: str, file_path: Path, s3_client: Any = None) -> None:
    client = get_s3_client(s3_client)
    client.upload_file(str(file_path), bucket, key)


def run_merge_pipeline(
    *,
    bucket: str,
    constituencies_key: str,
    results_key: str,
    output_key: str,
    s3_client: Any = None,
) -> dict[str, object]:
    workdir = Path("/tmp/merge_constituency_downloads")
    geojson_path = workdir / "maps.geojson"
    csv_path = workdir / "input.csv"
    output_path = workdir / "output.json"

    download_s3_object(bucket, constituencies_key, geojson_path, s3_client=s3_client)
    download_s3_object(bucket, results_key, csv_path, s3_client=s3_client)
    write_output_json(
        csv_file_path=csv_path,
        json_file_path=output_path,
        geojson_file_path=geojson_path,
    )
    upload_json_to_s3(bucket, output_key, output_path, s3_client=s3_client)

    document = json.loads(output_path.read_text(encoding="utf-8"))
    records = document.get("nationalElectionRecords", [])
    if not isinstance(records, list):
        raise ValueError("Merged output must contain a nationalElectionRecords list")

    return {
        "bucket": bucket,
        "constituenciesKey": constituencies_key,
        "resultsKey": results_key,
        "outputKey": output_key,
        "recordsWritten": len(records),
    }


def handler(event, context):
    try:
        payload = resolve_event(event)
        result = run_merge_pipeline(
            bucket=payload["bucket"],
            constituencies_key=payload["constituenciesKey"],
            results_key=payload["resultsKey"],
            output_key=payload["outputKey"],
        )
        return {
            "status": "ok",
            "bucket": result["bucket"],
            "constituenciesKey": result["constituenciesKey"],
            "resultsKey": result["resultsKey"],
            "outputKey": result["outputKey"],
            "recordsWritten": result["recordsWritten"],
        }
    except (ClientError, BotoCoreError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        return {"status": "error", "error": str(exc)}
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


if __name__ == "__main__":
    write_output_json()
