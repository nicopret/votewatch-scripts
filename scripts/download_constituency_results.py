import argparse
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from lib.pipeline.constituency_results import (
    DEFAULT_CANDIDATES_SOURCE_URL,
    DEFAULT_ELECTION_DATE,
    DEFAULT_OUTPUT_KEY,
    DEFAULT_RESULTS_SOURCE_URL,
    DEFAULT_SOURCE_LABEL,
    run_constituency_results_pipeline,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download constituency details and latest election results locally."
    )
    parser.add_argument("--results-source-url", default=DEFAULT_RESULTS_SOURCE_URL, help="Results CSV URL.")
    parser.add_argument(
        "--candidates-source-url",
        default=DEFAULT_CANDIDATES_SOURCE_URL,
        help="Candidate CSV URL.",
    )
    parser.add_argument("--source-label", default=DEFAULT_SOURCE_LABEL, help="Source label for the artifact.")
    parser.add_argument("--election-date", default=DEFAULT_ELECTION_DATE, help="Election date in YYYY-MM-DD.")
    parser.add_argument("--timeout", type=int, default=30, help="HTTP timeout in seconds.")
    parser.add_argument("--bucket", help="Optional S3 bucket to upload the JSON artifact to.")
    parser.add_argument(
        "--key",
        default=DEFAULT_OUTPUT_KEY,
        help="Optional S3 key for the uploaded artifact.",
    )
    parser.add_argument(
        "--output",
        help="Optional local output path. Defaults to ./tmp/latest-results.json.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.bucket is None:
        key = None
    else:
        key = args.key

    output_path = args.output or (REPO_ROOT / "tmp" / "latest-results.json")

    result = run_constituency_results_pipeline(
        results_source_url=args.results_source_url,
        candidates_source_url=args.candidates_source_url,
        timeout=args.timeout,
        source_label=args.source_label,
        election_date=args.election_date,
        bucket=args.bucket,
        key=key,
        output_path=output_path,
    )

    printable = dict(result)
    printable.pop("artifact", None)
    print(json.dumps({"status": "ok", **printable}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
