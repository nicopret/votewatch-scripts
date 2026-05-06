import os
from pathlib import Path
import tempfile
from typing import Any
import json
from urllib.parse import unquote, urlparse

DEFAULT_TIMEOUT = 30
DEFAULT_REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/135.0.0.0 Safari/537.36"
    ),
    "Accept": "text/csv,application/json,application/geo+json,application/octet-stream,*/*",
}


def build_local_filename(file_url: str, key: str | None = None) -> str:
    if key:
        filename = os.path.basename(str(key).rstrip("/"))
        if filename:
            return filename

    parsed_url = urlparse(file_url)
    filename = os.path.basename(unquote(parsed_url.path))
    return filename or "downloaded_file"


def validate_downloaded_content(data: bytes, file_url: str, key: str | None = None) -> None:
    download_target = str(key or file_url).lower()
    if ".geojson" not in download_target:
        return

    try:
        document = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Downloaded GeoJSON is not valid JSON for source: {file_url}") from exc

    if not isinstance(document, dict) or document.get("type") != "FeatureCollection":
        raise ValueError(
            f"Downloaded GeoJSON is not a FeatureCollection for source: {file_url}"
        )


def download_constituencies(file_url: str, timeout: int = DEFAULT_TIMEOUT) -> bytes:
    import requests

    response = requests.get(file_url, timeout=timeout, headers=DEFAULT_REQUEST_HEADERS)
    response.raise_for_status()
    return response.content


def build_tmp_output_path(file_url: str, key: str | None = None, tmp_dir: str = "/tmp") -> str:
    return str(Path(tmp_dir) / build_local_filename(file_url, key))


def write_constituencies_file(data: bytes, output_path: str | os.PathLike[str]) -> int:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return len(data)


def upload_constituencies_to_s3(
    data: bytes,
    bucket: str,
    key: str,
    s3_client: Any = None,
    content_type: str | None = None,
) -> int:
    client = s3_client
    if client is None:
        import boto3

        client = boto3.client("s3")
    put_kwargs: dict[str, Any] = {"Bucket": bucket, "Key": key, "Body": data}
    if content_type:
        put_kwargs["ContentType"] = content_type
    client.put_object(**put_kwargs)
    return len(data)


def upload_constituencies_file_to_s3(
    file_path: str | os.PathLike[str],
    bucket: str,
    key: str,
    s3_client: Any = None,
    content_type: str | None = None,
) -> int:
    client = s3_client
    if client is None:
        import boto3

        client = boto3.client("s3")

    extra_args = {"ContentType": content_type} if content_type else None
    if extra_args:
        client.upload_file(str(file_path), bucket, key, ExtraArgs=extra_args)
    else:
        client.upload_file(str(file_path), bucket, key)
    return Path(file_path).stat().st_size


def run_constituencies_download(
    file_url: str,
    timeout: int = DEFAULT_TIMEOUT,
    bucket: str | None = None,
    key: str | None = None,
    output_path: str | os.PathLike[str] | None = None,
    s3_client: Any = None,
    content_type: str | None = None,
) -> dict[str, Any]:
    data = download_constituencies(file_url=file_url, timeout=timeout)
    validate_downloaded_content(data, file_url=file_url, key=key)

    written_bytes = None
    resolved_output_path = None
    if output_path:
        resolved_output_path = str(Path(output_path).resolve())
        written_bytes = write_constituencies_file(data, resolved_output_path)

    uploaded_bytes = None
    temp_upload_path = None
    if bucket and key:
        if resolved_output_path:
            upload_path = resolved_output_path
        else:
            temp_upload_path = build_tmp_output_path(file_url, key, tempfile.gettempdir())
            write_constituencies_file(data, temp_upload_path)
            upload_path = temp_upload_path

        try:
            uploaded_bytes = upload_constituencies_file_to_s3(
                file_path=upload_path,
                bucket=bucket,
                key=key,
                s3_client=s3_client,
                content_type=content_type,
            )
        finally:
            if temp_upload_path:
                try:
                    Path(temp_upload_path).unlink(missing_ok=True)
                except OSError:
                    pass

    return {
        "sourceUrl": file_url,
        "bytesDownloaded": len(data),
        "bucket": bucket,
        "key": key,
        "uploadedBytes": uploaded_bytes,
        "outputPath": resolved_output_path,
        "writtenBytes": written_bytes,
        "filename": build_local_filename(file_url, key),
    }
