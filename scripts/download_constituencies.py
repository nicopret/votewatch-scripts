import argparse
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from lib.pipeline.constituencies import build_local_filename, run_constituencies_download


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Download constituency boundary/map files locally.")
    parser.add_argument("--file-url", required=True, help="Source URL for the boundary/map file.")
    parser.add_argument("--timeout", type=int, default=30, help="HTTP timeout in seconds.")
    parser.add_argument("--bucket", help="Optional S3 bucket to upload the downloaded file to.")
    parser.add_argument("--key", help="Optional S3 key to upload the downloaded file to.")
    parser.add_argument("--output", help="Optional local output path. Defaults to ./tmp/<filename>.")
    parser.add_argument("--content-type", help="Optional content type for S3 upload.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if bool(args.bucket) != bool(args.key):
        raise ValueError("Provide both --bucket and --key together for S3 upload.")

    output_path = args.output
    if not output_path:
        output_path = REPO_ROOT / "tmp" / build_local_filename(args.file_url, args.key)

    result = run_constituencies_download(
        file_url=args.file_url,
        timeout=args.timeout,
        bucket=args.bucket,
        key=args.key,
        output_path=output_path,
        content_type=args.content_type,
    )

    print(
        json.dumps(
            {
                "status": "ok",
                **result,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

