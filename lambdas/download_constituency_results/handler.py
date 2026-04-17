import logging
import os
from pathlib import Path
import sys

import requests
from botocore.exceptions import BotoCoreError, ClientError

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from lib.pipeline.constituency_results import resolve_event, run_constituency_results_pipeline

LOGGER = logging.getLogger()
LOGGER.setLevel(logging.INFO)


def handler(event, context):
    try:
        resolved_event = resolve_event(event)
        if not resolved_event["bucket"]:
            raise ValueError("Missing required bucket. Provide event.bucket or CONSTITUENCY_RESULTS_BUCKET.")
        result = run_constituency_results_pipeline(
            results_source_url=resolved_event["resultsSourceUrl"],
            candidates_source_url=resolved_event["candidatesSourceUrl"],
            timeout=resolved_event["timeout"],
            source_label=resolved_event["sourceLabel"],
            election_date=resolved_event["electionDate"],
            bucket=resolved_event["bucket"],
            key=resolved_event["key"],
        )

        return {
            "status": "ok",
            "recordCount": result["recordCount"],
            "bucket": resolved_event["bucket"],
            "key": resolved_event["key"],
            "electionDate": resolved_event["electionDate"],
            "sourceLabel": resolved_event["sourceLabel"],
            "resultsSourceUrl": resolved_event["resultsSourceUrl"],
            "candidatesSourceUrl": resolved_event["candidatesSourceUrl"],
            "artifactBytes": result["artifactBytes"],
        }

    except (requests.RequestException, ClientError, BotoCoreError, ValueError) as exc:
        LOGGER.exception("Failed to build constituency results artifact")
        return {"status": "error", "error": str(exc)}
    except Exception as exc:
        LOGGER.exception("Unexpected failure while building constituency results artifact")
        return {"status": "error", "error": str(exc)}
