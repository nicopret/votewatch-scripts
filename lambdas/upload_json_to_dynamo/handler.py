import json
from pathlib import Path
import sys

from botocore.exceptions import BotoCoreError, ClientError

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from lib.pipeline.upload_json_to_dynamo import resolve_event, run_upload_json_to_dynamo


def handler(event, context):
    try:
        payload = resolve_event(event)
        result = run_upload_json_to_dynamo(
            bucket=payload["bucket"],
            key=payload["key"],
            table_name=payload["tableName"],
            records_path=payload["recordsPath"],
            primary_key_mapping=payload["primaryKeyMapping"],
            sort_key_mapping=payload["sortKeyMapping"],
        )
        return {
            "status": "ok",
            "bucket": result["bucket"],
            "key": result["key"],
            "tableName": result["tableName"],
            "recordsPath": result["recordsPath"],
            "primaryKeyMapping": result["primaryKeyMapping"],
            "sortKeyMapping": result["sortKeyMapping"],
            "recordsWritten": result["recordsWritten"],
        }
    except (ClientError, BotoCoreError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        return {"status": "error", "error": str(exc)}
    except Exception as exc:
        return {"status": "error", "error": str(exc)}
