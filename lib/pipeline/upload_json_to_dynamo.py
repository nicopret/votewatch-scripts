import json
import logging
import gzip
import base64
import re
from decimal import Decimal
from typing import Any


LOGGER = logging.getLogger(__name__)
LOGGER.setLevel(logging.INFO)


def get_s3_client(s3_client: Any = None) -> Any:
    if s3_client is not None:
        return s3_client

    import boto3

    return boto3.client("s3")


def get_dynamodb_resource(dynamodb_resource: Any = None) -> Any:
    if dynamodb_resource is not None:
        return dynamodb_resource

    import boto3

    return boto3.resource("dynamodb")


def require_event_field(payload: dict[str, object], field_name: str) -> str:
    value = payload.get(field_name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing required event field: {field_name}")
    return value.strip()


def require_optional_event_field(payload: dict[str, object], field_name: str) -> str | None:
    value = payload.get(field_name)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Invalid event field: {field_name}")
    return value.strip()


def require_mapping(payload: dict[str, object], field_name: str) -> dict[str, str]:
    value = payload.get(field_name)
    if not isinstance(value, dict):
        raise ValueError(f"Missing required event field: {field_name}")

    source_field = value.get("sourceField")
    source_value = value.get("sourceValue")
    target_field = value.get("targetField")
    transform = value.get("transform")
    if not isinstance(target_field, str) or not target_field.strip():
        raise ValueError(f"Missing required mapping field: {field_name}.targetField")
    if transform is not None and transform not in {"slugify"}:
        raise ValueError(f"Unsupported mapping transform for {field_name}: {transform}")

    has_source_field = isinstance(source_field, str) and bool(source_field.strip())
    has_source_value = isinstance(source_value, str) and bool(source_value.strip())
    if has_source_field == has_source_value:
        raise ValueError(
            f"{field_name} must define exactly one of sourceField or sourceValue"
        )

    mapping = {"targetField": target_field.strip()}
    if has_source_field:
        mapping["sourceField"] = source_field.strip()
    if has_source_value:
        mapping["sourceValue"] = source_value.strip()
    if transform is not None:
        mapping["transform"] = transform
    return mapping


def resolve_event(event: dict[str, object] | None) -> dict[str, object]:
    payload = dict(event or {})
    return {
        "bucket": require_event_field(payload, "bucket"),
        "key": require_event_field(payload, "key"),
        "tableName": require_event_field(payload, "tableName"),
        "recordsPath": require_optional_event_field(payload, "recordsPath"),
        "primaryKeyMapping": require_mapping(payload, "primaryKeyMapping"),
        "sortKeyMapping": require_mapping(payload, "sortKeyMapping"),
    }


def read_json_from_s3(bucket: str, key: str, s3_client: Any = None) -> object:
    LOGGER.info("Reading JSON artifact from s3://%s/%s", bucket, key)
    client = get_s3_client(s3_client)
    response = client.get_object(Bucket=bucket, Key=key)
    body = response["Body"].read()
    return json.loads(body.decode("utf-8"))


def extract_records(document: object, records_path: str | None) -> list[object]:
    if records_path is None:
        if not isinstance(document, list):
            raise ValueError("JSON document must be a list when recordsPath is not provided")
        return document

    current = document
    for path_part in records_path.split("."):
        path_part = path_part.strip()
        if not path_part:
            raise ValueError(f"Invalid recordsPath segment in '{records_path}'")
        if not isinstance(current, dict):
            raise ValueError(f"recordsPath '{records_path}' does not resolve to a value in the JSON document")
        if path_part not in current:
            raise ValueError(f"recordsPath '{records_path}' was not found in the JSON document")
        current = current[path_part]

    if not isinstance(current, list):
        raise ValueError(f"recordsPath '{records_path}' must resolve to a list of records")

    return current


def extract_value_from_path(record: dict[str, object], field_path: str) -> object:
    current: object = record
    for path_part in field_path.split("."):
        path_part = path_part.strip()
        if not path_part:
            raise ValueError(f"Invalid mapping path '{field_path}'")
        if not isinstance(current, dict):
            raise ValueError(f"Mapping path '{field_path}' does not resolve to a value")
        if path_part not in current:
            raise ValueError(f"Mapping path '{field_path}' was not found in the record")
        current = current[path_part]
    return current


def try_extract_value_from_path(record: dict[str, object], field_path: str) -> object | None:
    try:
        return extract_value_from_path(record, field_path)
    except ValueError:
        return None


def slugify_value(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("slugify transform requires a non-empty string value")

    collapsed = re.sub(r"\s+", "-", value.strip().lower())
    slug = re.sub(r"-{2,}", "-", collapsed)
    return slug


def apply_mapping_transform(value: object, mapping: dict[str, str]) -> object:
    transform = mapping.get("transform")
    if transform is None:
        return value
    if transform == "slugify":
        return slugify_value(value)
    raise ValueError(f"Unsupported mapping transform: {transform}")


def quantize_geometry(value: Any, scale: int = 100000) -> Any:
    if isinstance(value, list):
        return [quantize_geometry(item, scale) for item in value]
    if isinstance(value, float):
        return int(round(value * scale))
    if isinstance(value, dict):
        return {key: quantize_geometry(item, scale) for key, item in value.items()}
    return value


def compress_geometry(geometry: dict[str, Any], scale: int = 100000) -> dict[str, Any]:
    quantized_geometry = quantize_geometry(geometry, scale)
    payload = json.dumps(
        {"scale": scale, "geometry": quantized_geometry},
        separators=(",", ":"),
    ).encode("utf-8")
    return {
        "geometryCompressed": base64.b64encode(gzip.compress(payload)).decode("ascii"),
        "geometryEncoding": "gzip+base64+quantized",
    }


def convert_for_dynamodb(value: object) -> object:
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, list):
        return [convert_for_dynamodb(item) for item in value]
    if isinstance(value, dict):
        return {str(key): convert_for_dynamodb(item) for key, item in value.items()}
    if isinstance(value, Decimal):
        return value
    raise ValueError(f"Unsupported JSON value type for DynamoDB conversion: {type(value).__name__}")


def normalize_records(
    records: list[object],
    *,
    primary_key_mapping: dict[str, str],
    sort_key_mapping: dict[str, str],
) -> list[dict[str, object]]:
    normalized: list[dict[str, object]] = []
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise ValueError(f"Record at index {index} is not an object")

        source_primary_key = primary_key_mapping["sourceField"]
        target_sort_key = sort_key_mapping["targetField"]
        target_primary_key = primary_key_mapping["targetField"]

        primary_key_value = (
            extract_value_from_path(record, source_primary_key)
            if "sourceField" in primary_key_mapping
            else primary_key_mapping["sourceValue"]
        )
        sort_key_value = (
            extract_value_from_path(record, sort_key_mapping["sourceField"])
            if "sourceField" in sort_key_mapping
            else sort_key_mapping["sourceValue"]
        )
        primary_key_value = apply_mapping_transform(primary_key_value, primary_key_mapping)
        sort_key_value = apply_mapping_transform(sort_key_value, sort_key_mapping)

        item_to_save = dict(record)
        geometry = item_to_save.pop("geometry", None)
        if geometry is not None:
            if not isinstance(geometry, dict):
                raise ValueError(f"Record at index {index} has a non-object geometry field")
            item_to_save.update(compress_geometry(geometry))

        item_to_save[target_primary_key] = primary_key_value
        item_to_save[target_sort_key] = sort_key_value
        normalized.append(convert_for_dynamodb(item_to_save))
    return normalized


def write_records_to_dynamo(table_name: str, records: list[dict[str, object]], dynamodb_resource: Any = None) -> int:
    LOGGER.info("Writing %s records to DynamoDB table %s", len(records), table_name)
    table = get_dynamodb_resource(dynamodb_resource).Table(table_name)
    with table.batch_writer() as batch:
        for record in records:
            batch.put_item(Item=record)
    LOGGER.info("Completed DynamoDB batch write to table %s", table_name)
    return len(records)


def run_upload_json_to_dynamo(
    *,
    bucket: str,
    key: str,
    table_name: str,
    records_path: str | None,
    primary_key_mapping: dict[str, str],
    sort_key_mapping: dict[str, str],
    s3_client: Any = None,
    dynamodb_resource: Any = None,
) -> dict[str, object]:
    document = read_json_from_s3(bucket=bucket, key=key, s3_client=s3_client)
    records = extract_records(document=document, records_path=records_path)
    normalized_records = normalize_records(
        records,
        primary_key_mapping=primary_key_mapping,
        sort_key_mapping=sort_key_mapping,
    )

    LOGGER.info(
        "Preparing upload from s3://%s/%s to table %s using recordsPath '%s'",
        bucket,
        key,
        table_name,
        records_path or "<root>",
    )
    records_written = write_records_to_dynamo(
        table_name=table_name,
        records=normalized_records,
        dynamodb_resource=dynamodb_resource,
    )
    LOGGER.info(
        "Upload complete for s3://%s/%s to table %s: %s records written",
        bucket,
        key,
        table_name,
        records_written,
    )

    return {
        "bucket": bucket,
        "key": key,
        "tableName": table_name,
        "recordsPath": records_path,
        "primaryKeyMapping": primary_key_mapping,
        "sortKeyMapping": sort_key_mapping,
        "recordsWritten": records_written,
    }
