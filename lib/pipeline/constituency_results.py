import csv
import io
import json
import logging
import os
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LOGGER = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 30
DEFAULT_RESULTS_SOURCE_URL = (
    "https://researchbriefings.files.parliament.uk/documents/CBP-10009/"
    "HoC-GE2024-results-by-constituency.csv"
)
DEFAULT_CANDIDATES_SOURCE_URL = (
    "https://researchbriefings.files.parliament.uk/documents/CBP-10009/"
    "HoC-GE2024-results-by-candidate.csv"
)
DEFAULT_SOURCE_LABEL = "house-of-commons-library-general-election-2024"
DEFAULT_ELECTION_DATE = "2024-07-04"
DEFAULT_ELECTION_TYPE = "uk-parliamentary-general-election"
DEFAULT_SCHEMA_VERSION = "2026-04-16"
DEFAULT_OUTPUT_KEY = "processed/constituencies/latest-results.json"

PARTY_NORMALIZATION = {
    "lab": ("labour", "Labour"),
    "labour": ("labour", "Labour"),
    "con": ("conservative", "Conservative"),
    "conservative": ("conservative", "Conservative"),
    "ld": ("libdem", "Liberal Democrat"),
    "lib dem": ("libdem", "Liberal Democrat"),
    "liberal democrat": ("libdem", "Liberal Democrat"),
    "liberal democrats": ("libdem", "Liberal Democrat"),
    "snp": ("snp", "Scottish National Party"),
    "green": ("green", "Green"),
    "ruk": ("reform", "Reform UK"),
    "reform": ("reform", "Reform UK"),
    "reform uk": ("reform", "Reform UK"),
    "ind": ("independent", "Independent"),
    "independent": ("independent", "Independent"),
    "sf": ("sinn-fein", "Sinn Fein"),
    "sinn fein": ("sinn-fein", "Sinn Fein"),
    "dup": ("dup", "Democratic Unionist Party"),
    "uup": ("uup", "Ulster Unionist Party"),
    "alliance": ("alliance", "Alliance"),
    "apni": ("alliance", "Alliance"),
    "pc": ("plaid-cymru", "Plaid Cymru"),
    "plaid cymru": ("plaid-cymru", "Plaid Cymru"),
    "sdlp": ("sdlp", "Social Democratic and Labour Party"),
}

REQUIRED_RESULTS_COLUMNS = {
    "ONS ID",
    "Constituency name",
    "Region name",
    "Country name",
    "Constituency type",
    "First party",
    "Electorate",
    "Valid votes",
    "Invalid votes",
    "Majority",
}

REQUIRED_CANDIDATE_COLUMNS = {
    "ONS ID",
    "Constituency name",
    "Party name",
    "Party abbreviation",
    "Candidate first name",
    "Candidate surname",
    "Member MNIS ID",
    "Votes",
}


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")
    return slug or "unknown"


def parse_int(value: Any) -> int | None:
    if value in (None, "", "NA"):
        return None
    try:
        return int(float(str(value).replace(",", "")))
    except (TypeError, ValueError):
        return None


def normalize_party(party_name: str | None, party_abbreviation: str | None = None) -> tuple[str, str]:
    for candidate in (party_abbreviation, party_name):
        if not candidate:
            continue
        key = str(candidate).strip().lower()
        if key in PARTY_NORMALIZATION:
            return PARTY_NORMALIZATION[key]
    display = (party_name or party_abbreviation or "Other").strip() or "Other"
    return "other", display


def download_csv_rows(url: str, timeout: int) -> list[dict[str, str]]:
    import requests

    LOGGER.info("Downloading CSV source: %s", url)
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    text = response.content.decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows:
        raise ValueError(f"No rows returned from source: {url}")
    return rows


def ensure_required_columns(
    rows: list[dict[str, str]],
    required_columns: set[str],
    source_name: str,
) -> None:
    actual_columns = set(rows[0].keys())
    missing = sorted(required_columns - actual_columns)
    if missing:
        raise ValueError(f"Missing expected columns in {source_name}: {', '.join(missing)}")


def build_winner_map(candidate_rows: list[dict[str, str]]) -> dict[str, dict[str, object]]:
    winner_by_constituency: dict[str, dict[str, object]] = {}

    for row in candidate_rows:
        constituency_code = (row.get("ONS ID") or "").strip()
        if not constituency_code:
            continue

        votes = parse_int(row.get("Votes"))
        if votes is None:
            continue

        existing = winner_by_constituency.get(constituency_code)
        if existing and votes <= existing["votes"]:
            continue

        full_name = " ".join(
            part.strip()
            for part in [row.get("Candidate first name", ""), row.get("Candidate surname", "")]
            if part and part.strip()
        ).strip()

        winning_party, winning_party_label = normalize_party(
            row.get("Party name"),
            row.get("Party abbreviation"),
        )

        winner_by_constituency[constituency_code] = {
            "candidate_name": full_name or None,
            "votes": votes,
            "party": winning_party,
            "party_label": winning_party_label,
            "member_mnis_id": parse_int(row.get("Member MNIS ID")),
        }

    return winner_by_constituency


def build_constituency_records(
    results_rows: list[dict[str, str]],
    winner_by_constituency: dict[str, dict[str, object]],
    event: dict[str, object],
) -> list[dict[str, object]]:
    constituencies: list[dict[str, object]] = []
    skipped_rows = 0

    for row in results_rows:
        constituency_code = (row.get("ONS ID") or "").strip()
        constituency_name = (row.get("Constituency name") or "").strip()
        if not constituency_code or not constituency_name:
            skipped_rows += 1
            continue

        winner = winner_by_constituency.get(constituency_code)
        if not winner:
            raise ValueError(f"No winning candidate found for constituency {constituency_code} ({constituency_name})")

        winning_party, winning_party_label = normalize_party(row.get("First party"), None)
        electorate = parse_int(row.get("Electorate"))
        valid_votes = parse_int(row.get("Valid votes"))

        turnout = None
        if electorate and valid_votes is not None:
            turnout = round((valid_votes / electorate) * 100, 2)

        constituencies.append(
            {
                "name": constituency_name,
                "slug": slugify(constituency_name),
                "code": constituency_code,
                "region": (row.get("Region name") or "").strip() or None,
                "country": (row.get("Country name") or "").strip() or None,
                "constituencyType": (row.get("Constituency type") or "").strip() or None,
                "winningParty": winning_party,
                "winningPartyLabel": winning_party_label,
                "winningCandidate": winner.get("candidate_name"),
                "memberMnisId": winner.get("member_mnis_id"),
                "winnerVotes": winner.get("votes"),
                "majority": parse_int(row.get("Majority")),
                "electorate": electorate,
                "validVotes": valid_votes,
                "invalidVotes": parse_int(row.get("Invalid votes")),
                "turnout": turnout,
                "electionDate": event["electionDate"],
                "electionYear": int(str(event["electionDate"])[:4]),
                "source": {
                    "label": event["sourceLabel"],
                    "resultsSourceUrl": event["resultsSourceUrl"],
                    "candidateSourceUrl": event["candidatesSourceUrl"],
                },
            }
        )

    if skipped_rows:
        LOGGER.warning("Skipped %s malformed constituency rows", skipped_rows)

    constituencies.sort(key=lambda item: item["name"])
    return constituencies


def build_artifact(event: dict[str, object], constituencies: list[dict[str, object]]) -> dict[str, object]:
    return {
        "schemaVersion": DEFAULT_SCHEMA_VERSION,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "electionDate": event["electionDate"],
        "electionYear": int(str(event["electionDate"])[:4]),
        "electionType": DEFAULT_ELECTION_TYPE,
        "source": {
            "label": event["sourceLabel"],
            "resultsSourceUrl": event["resultsSourceUrl"],
            "candidatesSourceUrl": event["candidatesSourceUrl"],
            "scope": "latest-constituency-results-only",
        },
        "recordCount": len(constituencies),
        "constituencies": constituencies,
    }


def build_constituency_results_artifact(
    results_source_url: str = DEFAULT_RESULTS_SOURCE_URL,
    candidates_source_url: str = DEFAULT_CANDIDATES_SOURCE_URL,
    timeout: int = DEFAULT_TIMEOUT,
    source_label: str = DEFAULT_SOURCE_LABEL,
    election_date: str = DEFAULT_ELECTION_DATE,
) -> dict[str, object]:
    event = {
        "resultsSourceUrl": results_source_url,
        "candidatesSourceUrl": candidates_source_url,
        "timeout": timeout,
        "sourceLabel": source_label,
        "electionDate": election_date,
    }

    results_rows = download_csv_rows(results_source_url, timeout)
    candidate_rows = download_csv_rows(candidates_source_url, timeout)

    ensure_required_columns(results_rows, REQUIRED_RESULTS_COLUMNS, "results source")
    ensure_required_columns(candidate_rows, REQUIRED_CANDIDATE_COLUMNS, "candidate source")

    winner_by_constituency = build_winner_map(candidate_rows)
    constituencies = build_constituency_records(results_rows, winner_by_constituency, event)
    if len(constituencies) < 600:
        raise ValueError(
            "Constituency artifact is unexpectedly incomplete: "
            f"only {len(constituencies)} records were produced."
        )

    return build_artifact(event, constituencies)


def serialize_artifact(artifact: dict[str, object]) -> bytes:
    return json.dumps(artifact, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def write_artifact_file(artifact: dict[str, object], output_path: str | os.PathLike[str]) -> int:
    body = serialize_artifact(artifact)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    return len(body)


def upload_artifact_to_s3(
    artifact: dict[str, object],
    bucket: str,
    key: str,
    s3_client: Any = None,
) -> int:
    client = s3_client
    if client is None:
        import boto3

        client = boto3.client("s3")
    body = serialize_artifact(artifact)
    client.put_object(
        Bucket=bucket,
        Key=key,
        Body=body,
        ContentType="application/json",
    )
    return len(body)


def resolve_event(event: dict[str, object] | None) -> dict[str, object]:
    payload = dict(event or {})
    timeout = payload.get("timeout", DEFAULT_TIMEOUT)
    try:
        timeout = int(timeout)
    except (TypeError, ValueError) as exc:
        raise ValueError("timeout must be an integer number of seconds") from exc
    if timeout <= 0:
        raise ValueError("timeout must be greater than 0")

    bucket = payload.get("bucket") or os.environ.get("CONSTITUENCY_RESULTS_BUCKET")
    key = payload.get("key") or os.environ.get("CONSTITUENCY_RESULTS_KEY") or DEFAULT_OUTPUT_KEY

    return {
        "resultsSourceUrl": payload.get("resultsSourceUrl") or os.environ.get("RESULTS_SOURCE_URL") or DEFAULT_RESULTS_SOURCE_URL,
        "candidatesSourceUrl": payload.get("candidatesSourceUrl")
        or os.environ.get("CANDIDATES_SOURCE_URL")
        or DEFAULT_CANDIDATES_SOURCE_URL,
        "bucket": bucket,
        "key": key,
        "timeout": timeout,
        "sourceLabel": payload.get("sourceLabel") or os.environ.get("SOURCE_LABEL") or DEFAULT_SOURCE_LABEL,
        "electionDate": payload.get("electionDate") or os.environ.get("ELECTION_DATE") or DEFAULT_ELECTION_DATE,
    }


def run_constituency_results_pipeline(
    results_source_url: str = DEFAULT_RESULTS_SOURCE_URL,
    candidates_source_url: str = DEFAULT_CANDIDATES_SOURCE_URL,
    timeout: int = DEFAULT_TIMEOUT,
    source_label: str = DEFAULT_SOURCE_LABEL,
    election_date: str = DEFAULT_ELECTION_DATE,
    bucket: str | None = None,
    key: str | None = None,
    output_path: str | os.PathLike[str] | None = None,
    s3_client: Any = None,
) -> dict[str, object]:
    artifact = build_constituency_results_artifact(
        results_source_url=results_source_url,
        candidates_source_url=candidates_source_url,
        timeout=timeout,
        source_label=source_label,
        election_date=election_date,
    )

    written_bytes = None
    resolved_output_path = None
    if output_path:
        resolved_output_path = str(Path(output_path).resolve())
        written_bytes = write_artifact_file(artifact, resolved_output_path)

    artifact_bytes = None
    if bucket and key:
        artifact_bytes = upload_artifact_to_s3(
            artifact=artifact,
            bucket=bucket,
            key=key,
            s3_client=s3_client,
        )

    return {
        "recordCount": artifact["recordCount"],
        "bucket": bucket,
        "key": key,
        "electionDate": election_date,
        "sourceLabel": source_label,
        "resultsSourceUrl": results_source_url,
        "candidatesSourceUrl": candidates_source_url,
        "artifactBytes": artifact_bytes if artifact_bytes is not None else len(serialize_artifact(artifact)),
        "outputPath": resolved_output_path,
        "writtenBytes": written_bytes,
        "artifact": artifact,
    }
