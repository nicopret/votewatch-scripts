import csv
import io
import json
import math
import logging
from collections import Counter
from datetime import date, datetime, timezone
from typing import Any

try:
    from botocore.exceptions import ClientError
except ImportError:  # pragma: no cover - local unit tests may run without AWS deps installed
    class ClientError(Exception):
        pass

from lib.normalize.party import normalize_party, normalize_party_key
from lib.pipeline.constituency_results import parse_int, slugify


LOGGER = logging.getLogger(__name__)

DEFAULT_ELECTION_DATE = "2024-07-04"
DEFAULT_SCHEMA_VERSION = 1
DEFAULT_UNMATCHED_RATIO = 0.05
DEFAULT_UNMATCHED_COUNT = 10

CONSTITUENCY_NAME_FIELDS = (
    "PCON24NM",
    "PCON25NM",
    "PCONNM",
    "Constituency name",
    "Constituency Name",
    "name",
    "Name",
)

CONSTITUENCY_CODE_FIELDS = (
    "PCON24CD",
    "PCON25CD",
    "PCONCD",
    "ONS ID",
    "Constituency geographic code",
    "ONS code",
    "Constituency code",
    "Constituency Code",
    "code",
    "Code",
)

ELECTION_DATE_FIELDS = (
    "Election date",
    "Election Date",
    "Declaration date",
    "Declaration Date",
    "electionDate",
    "Election polling date",
    "General election polling date",
)

PARTY_NAME_FIELDS = (
    "First party",
    "Winning party",
    "Winning Party",
    "Party name",
    "Party Name",
    "Main party name",
)

PARTY_ABBREVIATION_FIELDS = (
    "First party abbreviation",
    "Winner party abbreviation",
    "Winning party abbreviation",
    "Party abbreviation",
    "Party Abbreviation",
    "Party short name",
    "Main party abbreviation",
)

CANDIDATE_FULL_NAME_FIELDS = (
    "Candidate name",
    "Candidate Name",
    "Winning candidate",
    "Winning Candidate",
    "Member name",
    "Member Name",
)

CANDIDATE_FIRST_NAME_FIELDS = (
    "Candidate first name",
    "Candidate First Name",
    "Candidate given name",
    "Member first name",
    "Member First Name",
    "First name",
    "Forename",
)

CANDIDATE_LAST_NAME_FIELDS = (
    "Candidate surname",
    "Candidate Surname",
    "Candidate family name",
    "Member surname",
    "Member Surname",
    "Surname",
    "Last name",
)

VOTES_FIELDS = (
    "Votes",
    "Vote count",
    "Vote Count",
    "Candidate vote count",
)

MAJORITY_FIELDS = (
    "Majority",
    "Majority count",
)

TURNOUT_FIELDS = (
    "Turnout",
    "Turnout %",
    "Turnout Percentage",
)

ELECTORATE_FIELDS = (
    "Electorate",
    "Registered electors",
)

VALID_VOTES_FIELDS = (
    "Valid votes",
    "Valid Votes",
    "Election valid vote count",
)

INVALID_VOTES_FIELDS = (
    "Invalid votes",
    "Invalid Votes",
    "Election invalid vote count",
)

REGION_FIELDS = (
    "Region name",
    "Region Name",
    "Region",
    "English region name",
)

COUNTRY_FIELDS = (
    "Country name",
    "Country Name",
    "Country",
)

CONSTITUENCY_TYPE_FIELDS = (
    "Constituency type",
    "Constituency Type",
    "Type",
    "Constituency designation",
)

PARLIAMENT_CANDIDACY_POSITION_FIELDS = (
    "Candidate result position",
    "Result position",
)

PARLIAMENT_NOTIONAL_FIELDS = (
    "General election is notional",
    "Candidate is notional political party aggregate",
)

PARLIAMENT_BY_ELECTION_FIELDS = (
    "Election is by-election",
)

BOUNDARY_REGION_FIELDS = (
    "Region",
    "Region name",
    "Region Name",
    "LAD24NM",
)

BOUNDARY_COUNTRY_FIELDS = (
    "Country",
    "Country name",
    "Country Name",
)

RESULTS_VOTE_COLUMN_ALIASES = {
    "con": ("Con",),
    "conservative": ("Con",),
    "lab": ("Lab",),
    "labour": ("Lab",),
    "ld": ("LD",),
    "lib dem": ("LD",),
    "libdem": ("LD",),
    "liberal democrat": ("LD",),
    "liberal democrats": ("LD",),
    "ruk": ("RUK", "Ref", "Reform"),
    "ref": ("RUK", "Ref", "Reform"),
    "reform": ("RUK", "Ref", "Reform"),
    "reform uk": ("RUK", "Ref", "Reform"),
    "green": ("Green", "Grn"),
    "grn": ("Green", "Grn"),
    "snp": ("SNP",),
    "pc": ("PC",),
    "plaid": ("PC",),
    "plaid cymru": ("PC",),
    "dup": ("DUP",),
    "sf": ("SF",),
    "sinn fein": ("SF",),
    "sdlp": ("SDLP",),
    "uup": ("UUP",),
    "alliance": ("APNI", "Alliance"),
    "apni": ("APNI", "Alliance"),
    "ind": ("All other candidates",),
    "independent": ("All other candidates",),
    "speaker": ("All other candidates",),
    "spk": ("All other candidates",),
    "other": ("All other candidates",),
}


def get_s3_client(s3_client: Any = None) -> Any:
    if s3_client is not None:
        return s3_client

    import boto3

    return boto3.client("s3")


def read_s3_bytes(bucket: str, key: str, s3_client: Any = None) -> bytes:
    client = get_s3_client(s3_client)
    try:
        response = client.get_object(Bucket=bucket, Key=key)
    except ClientError as exc:
        error_code = exc.response.get("Error", {}).get("Code")
        if error_code == "NoSuchKey":
            raise ValueError(f"Required S3 object is missing: s3://{bucket}/{key}") from exc
        raise
    return response["Body"].read()


def write_json_to_s3(artifact: dict[str, object], bucket: str, key: str, s3_client: Any = None) -> int:
    body = json.dumps(artifact, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    client = get_s3_client(s3_client)
    client.put_object(
        Bucket=bucket,
        Key=key,
        Body=body,
        ContentType="application/json",
    )
    return len(body)


def require_event_field(payload: dict[str, object], field_name: str) -> str:
    value = payload.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing required event field: {field_name}")
    return value.strip()


def resolve_event(event: dict[str, object] | None) -> dict[str, object]:
    payload = dict(event or {})
    return {
        "bucket": require_event_field(payload, "bucket"),
        "constituenciesKey": require_event_field(payload, "constituenciesKey"),
        "resultsKey": require_event_field(payload, "resultsKey"),
        "outputKey": require_event_field(payload, "outputKey"),
        "electionDate": normalize_date_string(payload.get("electionDate")) or DEFAULT_ELECTION_DATE,
    }


def clean_value(value: Any) -> Any:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return value


def first_present_value(row: dict[str, Any], field_names: tuple[str, ...]) -> Any:
    for field_name in field_names:
        if field_name not in row:
            continue
        value = clean_value(row[field_name])
        if value not in (None, ""):
            return value
    return None


def normalize_date_string(value: Any) -> str | None:
    if value in (None, ""):
        return None

    if isinstance(value, datetime):
        return value.date().isoformat()

    if isinstance(value, date):
        return value.isoformat()

    text = str(value).strip()
    if not text:
        return None

    candidate = text.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(candidate).date().isoformat()
    except ValueError:
        pass

    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue

    return text


def parse_float(value: Any) -> float | None:
    if value in (None, "", "NA"):
        return None
    try:
        return round(float(str(value).replace(",", "").replace("%", "")), 2)
    except (TypeError, ValueError):
        return None


def normalize_join_name(value: Any) -> str | None:
    if value in (None, ""):
        return None
    return slugify(str(value))


def parse_geojson_constituencies(data: bytes) -> list[dict[str, object]]:
    document = json.loads(data.decode("utf-8"))
    if document.get("type") != "FeatureCollection":
        raise ValueError("Constituencies file must be a GeoJSON FeatureCollection.")

    features = document.get("features")
    if not isinstance(features, list) or not features:
        raise ValueError("Constituencies GeoJSON contains no features.")

    parsed: list[dict[str, object]] = []
    for feature in features:
        if not isinstance(feature, dict):
            continue

        properties = feature.get("properties") or {}
        geometry = feature.get("geometry")
        constituency_name = first_present_value(properties, CONSTITUENCY_NAME_FIELDS)
        constituency_code = first_present_value(properties, CONSTITUENCY_CODE_FIELDS)
        constituency_slug = normalize_join_name(constituency_name)

        if not constituency_name or not constituency_slug:
            raise ValueError("A constituency feature is missing a usable constituency name.")

        parsed.append(
            {
                "constituencySlug": constituency_slug,
                "constituencyName": str(constituency_name),
                "constituencyCode": str(constituency_code) if constituency_code else None,
                "joinName": constituency_slug,
                "geometry": geometry,
                "geometryType": geometry.get("type") if isinstance(geometry, dict) else None,
                "region": first_present_value(properties, BOUNDARY_REGION_FIELDS),
                "country": first_present_value(properties, BOUNDARY_COUNTRY_FIELDS),
                "properties": properties,
            }
        )

    return parsed


def parse_csv_rows(data: bytes) -> list[dict[str, Any]]:
    text = data.decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows:
        raise ValueError("Results file contains no CSV rows.")
    return [{str(key).strip(): clean_value(value) for key, value in row.items() if key is not None} for row in rows]


def parse_xlsx_rows(data: bytes) -> list[dict[str, Any]]:
    from openpyxl import load_workbook

    workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    sheet = workbook.active
    rows = list(sheet.iter_rows(values_only=True))
    if not rows:
        raise ValueError("Results workbook contains no rows.")

    headers = [str(value).strip() if value is not None else "" for value in rows[0]]
    if not any(headers):
        raise ValueError("Results workbook header row is empty.")

    parsed_rows: list[dict[str, Any]] = []
    for raw_row in rows[1:]:
        row = {
            headers[index]: clean_value(raw_row[index]) if index < len(raw_row) else None
            for index in range(len(headers))
            if headers[index]
        }
        if any(value not in (None, "") for value in row.values()):
            parsed_rows.append(row)

    if not parsed_rows:
        raise ValueError("Results workbook contains no data rows.")

    return parsed_rows


def parse_results_rows(data: bytes, key: str) -> list[dict[str, Any]]:
    lowered_key = key.lower()
    if lowered_key.endswith(".xlsx") or lowered_key.endswith(".xlsm"):
        return parse_xlsx_rows(data)
    if lowered_key.endswith(".csv"):
        return parse_csv_rows(data)
    raise ValueError(f"Unsupported results file format for key: {key}")


def build_candidate_name(row: dict[str, Any]) -> str | None:
    full_name = first_present_value(row, CANDIDATE_FULL_NAME_FIELDS)
    if full_name:
        return str(full_name)

    first_name = first_present_value(row, CANDIDATE_FIRST_NAME_FIELDS)
    last_name = first_present_value(row, CANDIDATE_LAST_NAME_FIELDS)
    combined = " ".join(part for part in [str(first_name).strip() if first_name else "", str(last_name).strip() if last_name else ""] if part)
    return combined or None


def find_winner_votes(row: dict[str, Any], raw_winning_party: Any) -> int | None:
    normalized_key = normalize_party_key(raw_winning_party)
    if not normalized_key:
        return None

    candidate_columns = list(RESULTS_VOTE_COLUMN_ALIASES.get(normalized_key, ()))
    candidate_columns.append(str(raw_winning_party).strip())

    for column_name in candidate_columns:
        if column_name in row:
            parsed_votes = parse_int(row.get(column_name))
            if parsed_votes is not None:
                return parsed_votes

    return None


def parse_turnout(row: dict[str, Any], electorate: int | None, valid_votes: int | None) -> float | None:
    turnout = parse_float(first_present_value(row, TURNOUT_FIELDS))
    if turnout is not None:
        return turnout
    if electorate and valid_votes is not None:
        return round((valid_votes / electorate) * 100, 2)
    return None


def parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value in (None, ""):
        return False
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def is_parliament_candidacies_schema(rows: list[dict[str, Any]]) -> bool:
    if not rows:
        return False
    header_names = set(rows[0].keys())
    return {
        "General election polling date",
        "Constituency geographic code",
        "Main party name",
        "Candidate result position",
    }.issubset(header_names)


def build_results_records_from_constituency_summary(
    rows: list[dict[str, Any]],
    default_election_date: str,
) -> list[dict[str, object]]:
    grouped: dict[str, dict[str, object]] = {}

    for row in rows:
        constituency_name = first_present_value(row, CONSTITUENCY_NAME_FIELDS)
        constituency_code = first_present_value(row, CONSTITUENCY_CODE_FIELDS)
        join_name = normalize_join_name(constituency_name)

        if not constituency_code and not join_name:
            continue

        join_key = str(constituency_code).strip() if constituency_code else join_name
        if join_key is None:
            continue

        result = grouped.setdefault(
            join_key,
            {
                "constituencyCode": str(constituency_code).strip() if constituency_code else None,
                "constituencyName": str(constituency_name).strip() if constituency_name else None,
                "joinName": join_name,
                "electionDate": normalize_date_string(first_present_value(row, ELECTION_DATE_FIELDS)) or default_election_date,
                "winningParty": None,
                "winningPartyLabel": None,
                "rawWinningParty": None,
                "candidateName": None,
                "majority": None,
                "turnout": None,
                "electorate": None,
                "validVotes": None,
                "invalidVotes": None,
                "region": None,
                "country": None,
                "constituencyType": None,
                "winnerVotes": None,
            },
        )

        result["constituencyCode"] = result["constituencyCode"] or (
            str(constituency_code).strip() if constituency_code else None
        )
        result["constituencyName"] = result["constituencyName"] or (str(constituency_name).strip() if constituency_name else None)
        result["joinName"] = result["joinName"] or join_name
        result["electionDate"] = result["electionDate"] or (
            normalize_date_string(first_present_value(row, ELECTION_DATE_FIELDS)) or default_election_date
        )
        result["majority"] = result["majority"] if result["majority"] is not None else parse_int(first_present_value(row, MAJORITY_FIELDS))
        result["electorate"] = result["electorate"] if result["electorate"] is not None else parse_int(
            first_present_value(row, ELECTORATE_FIELDS)
        )
        result["validVotes"] = result["validVotes"] if result["validVotes"] is not None else parse_int(
            first_present_value(row, VALID_VOTES_FIELDS)
        )
        result["invalidVotes"] = result["invalidVotes"] if result["invalidVotes"] is not None else parse_int(
            first_present_value(row, INVALID_VOTES_FIELDS)
        )
        result["region"] = result["region"] or first_present_value(row, REGION_FIELDS)
        result["country"] = result["country"] or first_present_value(row, COUNTRY_FIELDS)
        result["constituencyType"] = result["constituencyType"] or first_present_value(row, CONSTITUENCY_TYPE_FIELDS)

        candidate_votes = parse_int(first_present_value(row, VOTES_FIELDS))
        candidate_name = build_candidate_name(row)
        party_name = first_present_value(row, PARTY_NAME_FIELDS)
        party_abbreviation = first_present_value(row, PARTY_ABBREVIATION_FIELDS)
        raw_winning_party = party_name or party_abbreviation
        winner_votes = find_winner_votes(row, raw_winning_party)
        normalized_party = normalize_party(
            str(party_name) if party_name else None,
            str(party_abbreviation) if party_abbreviation else None,
        )

        existing_winner_votes = result["winnerVotes"]
        candidate_votes = winner_votes if winner_votes is not None else candidate_votes
        if candidate_votes is not None and (existing_winner_votes is None or candidate_votes > existing_winner_votes):
            result["winnerVotes"] = candidate_votes
            result["candidateName"] = candidate_name
            result["winningParty"] = normalized_party["party"]
            result["winningPartyLabel"] = normalized_party["partyLabel"]
            result["rawWinningParty"] = normalized_party["rawParty"]
        elif result["winningParty"] is None and (party_name or party_abbreviation):
            result["winningParty"] = normalized_party["party"]
            result["winningPartyLabel"] = normalized_party["partyLabel"]
            result["rawWinningParty"] = normalized_party["rawParty"]
            result["candidateName"] = result["candidateName"] or candidate_name
            result["winnerVotes"] = result["winnerVotes"] or winner_votes

        if result["turnout"] is None:
            result["turnout"] = parse_turnout(
                row,
                result["electorate"],
                result["validVotes"],
            )

    if not grouped:
        raise ValueError("Results file did not produce any constituency-level records.")

    records = sorted(
        grouped.values(),
        key=lambda item: (
            str(item.get("constituencyName") or ""),
            str(item.get("constituencyCode") or ""),
        ),
    )

    for record in records:
        if not record["constituencyName"]:
            raise ValueError("A results record is missing a constituency name after normalization.")
        if not record["winningParty"]:
            record["winningParty"] = "other"
            record["winningPartyLabel"] = "Other"
            record["rawWinningParty"] = record.get("rawWinningParty")

    return records


def build_results_records_from_parliament_candidacies(
    rows: list[dict[str, Any]],
    default_election_date: str,
) -> tuple[list[dict[str, object]], dict[str, int]]:
    filtered_rows: list[dict[str, Any]] = []
    for row in rows:
        election_date = normalize_date_string(first_present_value(row, ELECTION_DATE_FIELDS))
        if election_date != default_election_date:
            continue
        if parse_bool(first_present_value(row, PARLIAMENT_BY_ELECTION_FIELDS)):
            continue
        if any(parse_bool(first_present_value(row, (field_name,))) for field_name in PARLIAMENT_NOTIONAL_FIELDS):
            continue
        filtered_rows.append(row)

    grouped: dict[str, dict[str, object]] = {}
    for row in filtered_rows:
        constituency_name = first_present_value(row, CONSTITUENCY_NAME_FIELDS)
        constituency_code = first_present_value(row, CONSTITUENCY_CODE_FIELDS)
        join_name = normalize_join_name(constituency_name)

        if not constituency_code and not join_name:
            continue

        join_key = str(constituency_code).strip() if constituency_code else join_name
        if join_key is None:
            continue

        candidate_name = build_candidate_name(row)
        party_name = first_present_value(row, PARTY_NAME_FIELDS)
        party_abbreviation = first_present_value(row, PARTY_ABBREVIATION_FIELDS)
        normalized_party = normalize_party(
            str(party_abbreviation) if party_abbreviation else None,
            str(party_name) if party_name else None,
        )
        candidate_votes = parse_int(first_present_value(row, VOTES_FIELDS))
        position = parse_int(first_present_value(row, PARLIAMENT_CANDIDACY_POSITION_FIELDS))

        result = grouped.setdefault(
            join_key,
            {
                "constituencyCode": str(constituency_code).strip() if constituency_code else None,
                "constituencyName": str(constituency_name).strip() if constituency_name else None,
                "joinName": join_name,
                "electionDate": normalize_date_string(first_present_value(row, ELECTION_DATE_FIELDS)) or default_election_date,
                "winningParty": None,
                "winningPartyLabel": None,
                "rawWinningParty": None,
                "candidateName": None,
                "majority": None,
                "turnout": None,
                "electorate": None,
                "validVotes": None,
                "invalidVotes": None,
                "region": None,
                "country": None,
                "constituencyType": None,
                "winnerVotes": None,
                "_winningPosition": None,
            },
        )

        result["constituencyCode"] = result["constituencyCode"] or (
            str(constituency_code).strip() if constituency_code else None
        )
        result["constituencyName"] = result["constituencyName"] or (str(constituency_name).strip() if constituency_name else None)
        result["joinName"] = result["joinName"] or join_name
        result["region"] = result["region"] or first_present_value(row, REGION_FIELDS)
        result["country"] = result["country"] or first_present_value(row, COUNTRY_FIELDS)
        result["constituencyType"] = result["constituencyType"] or first_present_value(row, CONSTITUENCY_TYPE_FIELDS)
        result["electorate"] = result["electorate"] if result["electorate"] is not None else parse_int(
            first_present_value(row, ELECTORATE_FIELDS)
        )
        result["validVotes"] = result["validVotes"] if result["validVotes"] is not None else parse_int(
            first_present_value(row, VALID_VOTES_FIELDS)
        )
        result["invalidVotes"] = result["invalidVotes"] if result["invalidVotes"] is not None else parse_int(
            first_present_value(row, INVALID_VOTES_FIELDS)
        )
        result["majority"] = result["majority"] if result["majority"] is not None else parse_int(
            first_present_value(row, MAJORITY_FIELDS)
        )
        if result["turnout"] is None:
            result["turnout"] = parse_turnout(row, result["electorate"], result["validVotes"])

        existing_position = result["_winningPosition"]
        should_replace = False
        if position is not None and existing_position is None:
            should_replace = True
        elif position is not None and existing_position is not None and position < existing_position:
            should_replace = True
        elif position is not None and position == 1 and existing_position != 1:
            should_replace = True
        elif existing_position is None and candidate_votes is not None and result["winnerVotes"] is None:
            should_replace = True
        elif existing_position is None and candidate_votes is not None and result["winnerVotes"] is not None and candidate_votes > result["winnerVotes"]:
            should_replace = True

        if should_replace:
            result["_winningPosition"] = position
            result["winnerVotes"] = candidate_votes
            result["candidateName"] = candidate_name
            result["winningParty"] = normalized_party["party"]
            result["winningPartyLabel"] = normalized_party["partyLabel"]
            result["rawWinningParty"] = normalized_party["rawParty"]

    if not grouped:
        raise ValueError("Results file did not produce any 2024 constituency-level records.")

    records = sorted(
        grouped.values(),
        key=lambda item: (
            str(item.get("constituencyName") or ""),
            str(item.get("constituencyCode") or ""),
        ),
    )
    for record in records:
        record.pop("_winningPosition", None)
        if not record["constituencyName"]:
            raise ValueError("A Parliament candidacy record is missing a constituency name after normalization.")
        if not record["winningParty"]:
            record["winningParty"] = "other"
            record["winningPartyLabel"] = "Other"

    return records, {
        "resultsRead": len(rows),
        "resultsFiltered": len(filtered_rows),
    }


def prepare_results_records(rows: list[dict[str, Any]], default_election_date: str) -> dict[str, object]:
    if is_parliament_candidacies_schema(rows):
        records, source_counts = build_results_records_from_parliament_candidacies(rows, default_election_date)
        return {
            "records": records,
            "sourceCounts": source_counts,
            "sourceSchema": "parliament_candidacies",
        }

    records = build_results_records_from_constituency_summary(rows, default_election_date)
    return {
        "records": records,
        "sourceCounts": {
            "resultsRead": len(rows),
            "resultsFiltered": len(rows),
        },
        "sourceSchema": "constituency_summary",
    }


def build_results_records(rows: list[dict[str, Any]], default_election_date: str) -> list[dict[str, object]]:
    prepared = prepare_results_records(rows, default_election_date)
    return prepared["records"]


def build_lookup(records: list[dict[str, object]], code_field: str) -> tuple[dict[str, dict[str, object]], dict[str, dict[str, object]]]:
    by_code: dict[str, dict[str, object]] = {}
    by_name: dict[str, dict[str, object]] = {}
    for record in records:
        code = record.get(code_field)
        name = record.get("joinName")
        if isinstance(code, str) and code.strip():
            by_code[code.strip()] = record
        if isinstance(name, str) and name.strip():
            by_name[name.strip()] = record
    return by_code, by_name


def build_constituency_record(
    constituency: dict[str, object],
    generated_at: str,
    bucket: str,
    constituencies_key: str,
    results_key: str,
    merged_result: dict[str, object] | None,
    match_strategy: str | None,
) -> dict[str, object]:
    return {
        "constituencySlug": constituency["constituencySlug"],
        "constituencyName": constituency["constituencyName"],
        "constituencyCode": constituency["constituencyCode"],
        "geometryType": constituency["geometryType"],
        "geometry": constituency["geometry"],
        "region": constituency.get("region"),
        "country": constituency.get("country"),
        "properties": constituency["properties"],
        "latestElectionDate": merged_result["electionDate"] if merged_result else None,
        "hasLatestElectionResult": merged_result is not None,
        "source": {
            "bucket": bucket,
            "constituenciesKey": constituencies_key,
            "resultsKey": results_key,
        },
        "metadata": {
            "generatedAt": generated_at,
            "status": "prepared",
            "matchStrategy": match_strategy,
        },
    }


def build_national_election_record(
    constituency: dict[str, object],
    result: dict[str, object],
    generated_at: str,
    bucket: str,
    constituencies_key: str,
    results_key: str,
    match_strategy: str,
) -> dict[str, object]:
    constituency_slug = str(constituency["constituencySlug"])
    election_date = str(result["electionDate"])
    return {
        "constituencySlug": constituency_slug,
        "electionDate": election_date,
        "GSI1PK": election_date,
        "GSI1SK": constituency_slug,
        "constituencyName": constituency["constituencyName"],
        "constituencyCode": constituency["constituencyCode"] or result.get("constituencyCode"),
        "constituencyType": result.get("constituencyType"),
        "country": result.get("country") or constituency.get("country"),
        "region": result.get("region") or constituency.get("region"),
        "winningParty": result.get("winningParty"),
        "winningPartyLabel": result.get("winningPartyLabel"),
        "rawWinningParty": result.get("rawWinningParty"),
        "candidateName": result.get("candidateName"),
        "majority": result.get("majority"),
        "turnout": result.get("turnout"),
        "electorate": result.get("electorate"),
        "validVotes": result.get("validVotes"),
        "invalidVotes": result.get("invalidVotes"),
        "winnerVotes": result.get("winnerVotes"),
        "source": {
            "bucket": bucket,
            "resultsKey": results_key,
            "constituenciesKey": constituencies_key,
        },
        "metadata": {
            "generatedAt": generated_at,
            "status": "prepared",
            "matchStrategy": match_strategy,
        },
    }


def validate_match_counts(counts: dict[str, int]) -> list[str]:
    warnings: list[str] = []
    merged = counts["merged"]
    results = counts["results"]
    unmatched_constituencies = counts["unmatchedConstituencies"]
    unmatched_results = counts["unmatchedResults"]

    if merged == 0:
        raise ValueError("No merged constituency/result records were produced.")

    tolerance_constituencies = max(DEFAULT_UNMATCHED_COUNT, math.ceil(counts["constituencies"] * DEFAULT_UNMATCHED_RATIO))
    tolerance_results = max(DEFAULT_UNMATCHED_COUNT, math.ceil(results * DEFAULT_UNMATCHED_RATIO))

    if unmatched_constituencies > tolerance_constituencies:
        raise ValueError(
            "Too many unmatched constituency geometry records: "
            f"{unmatched_constituencies} unmatched out of {counts['constituencies']}."
        )

    if unmatched_results > tolerance_results:
        raise ValueError(
            "Too many unmatched constituency results rows: "
            f"{unmatched_results} unmatched out of {results}."
        )

    if unmatched_constituencies:
        warnings.append(f"{unmatched_constituencies} constituency geometries did not match a result row.")
    if unmatched_results:
        warnings.append(f"{unmatched_results} result rows did not match a constituency geometry.")

    return warnings


def build_party_summary(results: list[dict[str, object]]) -> dict[str, object]:
    raw_party_counts: Counter[str] = Counter()
    normalized_party_counts: Counter[str] = Counter()
    unknown_raw_parties: set[str] = set()

    for result in results:
        normalized_party = str(result.get("winningParty") or "other")
        normalized_party_counts[normalized_party] += 1

        raw_party = result.get("rawWinningParty")
        if isinstance(raw_party, str) and raw_party.strip():
            raw_party_counts[raw_party.strip()] += 1
            if normalized_party == "other":
                unknown_raw_parties.add(raw_party.strip())
        elif normalized_party == "other":
            unknown_raw_parties.add("<blank>")

    other_party_count = normalized_party_counts.get("other", 0)
    summary = {
        "partyCounts": dict(sorted(normalized_party_counts.items())),
        "rawPartyCounts": dict(sorted(raw_party_counts.items())),
        "otherPartyCount": other_party_count,
        "unknownRawParties": sorted(unknown_raw_parties),
    }

    LOGGER.info("Raw winning party counts: %s", summary["rawPartyCounts"])
    LOGGER.info("Normalized winning party counts: %s", summary["partyCounts"])
    LOGGER.info("Winning party fallback count: %s", other_party_count)
    if summary["unknownRawParties"]:
        LOGGER.warning("Unknown raw winning party values: %s", summary["unknownRawParties"])

    return summary


def build_null_field_counts(records: list[dict[str, object]]) -> dict[str, int]:
    tracked_fields = (
        "candidateName",
        "constituencyType",
        "rawWinningParty",
        "region",
        "country",
        "turnout",
        "validVotes",
        "invalidVotes",
        "winnerVotes",
        "winningParty",
        "electorate",
    )
    return {
        field_name: sum(1 for record in records if record.get(field_name) in (None, ""))
        for field_name in tracked_fields
    }


def validate_record_quality(
    records: list[dict[str, object]],
    party_summary: dict[str, object],
    counts: dict[str, int],
) -> list[str]:
    warnings: list[str] = []
    if not records:
        raise ValueError("No national election records were generated from the merge.")

    null_field_counts = build_null_field_counts(records)
    merged_count = counts["merged"]

    if party_summary["otherPartyCount"] == merged_count:
        raise ValueError("All winning parties normalized to 'other'; the results source or winner-party mapping is incorrect.")

    if null_field_counts["candidateName"] > merged_count * 0.50:
        warnings.append("candidateName is null for more than half of merged records.")
    if null_field_counts["validVotes"] > merged_count * 0.50:
        warnings.append("validVotes is null for more than half of merged records.")
    if null_field_counts["electorate"] > merged_count * 0.50:
        warnings.append("electorate is null for more than half of merged records.")
    if merged_count < 600:
        raise ValueError(f"Merged constituency count is unexpectedly low: {merged_count}.")

    LOGGER.info("Null field counts: %s", null_field_counts)
    return warnings


def build_merge_artifact(
    *,
    bucket: str,
    constituencies_key: str,
    results_key: str,
    constituencies: list[dict[str, object]],
    results: list[dict[str, object]],
    results_read: int,
    results_filtered: int,
    results_schema: str,
) -> dict[str, object]:
    generated_at = datetime.now(timezone.utc).isoformat()

    results_by_code, results_by_name = build_lookup(results, "constituencyCode")

    matched_result_ids: set[int] = set()
    national_election_records: list[dict[str, object]] = []
    constituency_records: list[dict[str, object]] = []
    unmatched_constituencies: list[dict[str, object]] = []

    for constituency in constituencies:
        match_strategy = None
        matched_result = None

        constituency_code = constituency.get("constituencyCode")
        join_name = constituency.get("joinName")

        if isinstance(constituency_code, str) and constituency_code in results_by_code:
            matched_result = results_by_code[constituency_code]
            match_strategy = "constituencyCode"
        elif isinstance(join_name, str) and join_name in results_by_name:
            matched_result = results_by_name[join_name]
            match_strategy = "constituencyName"

        constituency_records.append(
            build_constituency_record(
                constituency=constituency,
                generated_at=generated_at,
                bucket=bucket,
                constituencies_key=constituencies_key,
                results_key=results_key,
                merged_result=matched_result,
                match_strategy=match_strategy,
            )
        )

        if matched_result is None:
            unmatched_constituencies.append(
                {
                    "constituencySlug": constituency["constituencySlug"],
                    "constituencyName": constituency["constituencyName"],
                    "constituencyCode": constituency["constituencyCode"],
                    "reason": "No matching results row found.",
                }
            )
            continue

        matched_result_ids.add(id(matched_result))
        national_election_records.append(
            build_national_election_record(
                constituency=constituency,
                result=matched_result,
                generated_at=generated_at,
                bucket=bucket,
                constituencies_key=constituencies_key,
                results_key=results_key,
                match_strategy=match_strategy or "unknown",
            )
        )

    unmatched_results: list[dict[str, object]] = []
    for result in results:
        if id(result) in matched_result_ids:
            continue
        unmatched_results.append(
            {
                "constituencyName": result.get("constituencyName"),
                "constituencyCode": result.get("constituencyCode"),
                "electionDate": result.get("electionDate"),
                "reason": "No matching constituency geometry found.",
            }
        )

    counts = {
        "constituencies": len(constituencies),
        "resultsRead": results_read,
        "resultsFiltered": results_filtered,
        "results": len(results),
        "merged": len(national_election_records),
        "unmatchedConstituencies": len(unmatched_constituencies),
        "unmatchedResults": len(unmatched_results),
    }
    warnings = validate_match_counts(counts)
    party_summary = build_party_summary(results)
    null_field_counts = build_null_field_counts(national_election_records)
    warnings.extend(validate_record_quality(national_election_records, party_summary, counts))
    if counts["merged"] and party_summary["otherPartyCount"] / counts["merged"] > 0.10:
        warnings.append(
            "More than 10% of merged records normalized to 'other'; review unknownRawParties in the party summary."
        )

    return {
        "schemaVersion": DEFAULT_SCHEMA_VERSION,
        "generatedAt": generated_at,
        "source": {
            "bucket": bucket,
            "constituenciesKey": constituencies_key,
            "resultsKey": results_key,
            "resultsSchema": results_schema,
        },
        "counts": counts,
        "nationalElectionRecords": national_election_records,
        "constituencyRecords": constituency_records,
        "partySummary": party_summary,
        "nullFieldCounts": null_field_counts,
        "unmatched": {
            "constituencies": unmatched_constituencies,
            "results": unmatched_results,
        },
        "warnings": warnings,
    }


def run_merge_pipeline(
    *,
    bucket: str,
    constituencies_key: str,
    results_key: str,
    output_key: str,
    election_date: str = DEFAULT_ELECTION_DATE,
    s3_client: Any = None,
) -> dict[str, object]:
    constituencies_bytes = read_s3_bytes(bucket=bucket, key=constituencies_key, s3_client=s3_client)
    results_bytes = read_s3_bytes(bucket=bucket, key=results_key, s3_client=s3_client)

    constituencies = parse_geojson_constituencies(constituencies_bytes)
    results_rows = parse_results_rows(results_bytes, results_key)
    prepared_results = prepare_results_records(results_rows, default_election_date=election_date)
    results = prepared_results["records"]

    artifact = build_merge_artifact(
        bucket=bucket,
        constituencies_key=constituencies_key,
        results_key=results_key,
        constituencies=constituencies,
        results=results,
        results_read=prepared_results["sourceCounts"]["resultsRead"],
        results_filtered=prepared_results["sourceCounts"]["resultsFiltered"],
        results_schema=prepared_results["sourceSchema"],
    )
    artifact_bytes = write_json_to_s3(artifact=artifact, bucket=bucket, key=output_key, s3_client=s3_client)

    return {
        "bucket": bucket,
        "outputKey": output_key,
        "artifactBytes": artifact_bytes,
        "counts": artifact["counts"],
        "partySummary": artifact["partySummary"],
        "nullFieldCounts": artifact["nullFieldCounts"],
        "warnings": artifact["warnings"],
        "artifact": artifact,
    }
