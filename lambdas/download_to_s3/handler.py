from pathlib import Path
import sys

import requests
from botocore.exceptions import BotoCoreError, ClientError

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from lib.pipeline.constituencies import run_constituencies_download


def handler(event, context):
    try:
        event = event or {}

        file_url = event.get("fileUrl")
        bucket = event.get("bucket")
        key = event.get("key")
        timeout = event.get("timeout", 30)

        if not file_url or not bucket or not key:
            raise ValueError("Missing required parameters: fileUrl, bucket, key")

        try:
            timeout = int(timeout)
        except (TypeError, ValueError) as exc:
            raise ValueError("timeout must be an integer number of seconds") from exc

        if timeout <= 0:
            raise ValueError("timeout must be greater than 0")

        result = run_constituencies_download(
            file_url=file_url,
            timeout=timeout,
            bucket=bucket,
            key=key,
        )
        return {
            "status": "ok",
            "bucket": bucket,
            "key": key,
            "sourceUrl": file_url,
            "bytesDownloaded": result["bytesDownloaded"],
        }

    except (requests.RequestException, ClientError, BotoCoreError, ValueError) as exc:
        return {"status": "error", "error": str(exc)}
    except Exception as exc:
        return {"status": "error", "error": str(exc)}
