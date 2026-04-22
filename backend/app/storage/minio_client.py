"""MinIO storage client for HR document management."""

from minio import Minio
from minio.error import S3Error
from io import BytesIO

from app.config import settings


def ensure_minio_is_configured() -> None:
    """Fail fast with a clear error when MinIO credentials are missing."""
    missing = [
        key
        for key, value in (
            ("MINIO_ENDPOINT", settings.MINIO_ENDPOINT),
            ("MINIO_ACCESS_KEY", settings.MINIO_ACCESS_KEY),
            ("MINIO_SECRET_KEY", settings.MINIO_SECRET_KEY),
        )
        if not value
    ]
    if missing:
        raise RuntimeError(
            "MinIO is not configured. Missing settings: " + ", ".join(missing)
        )


def get_minio_client() -> Minio:
    """Create a MinIO client instance."""
    ensure_minio_is_configured()
    return Minio(
        settings.MINIO_ENDPOINT,
        access_key=settings.MINIO_ACCESS_KEY,
        secret_key=settings.MINIO_SECRET_KEY,
        secure=settings.MINIO_SECURE,
    )


def ensure_bucket_exists(client: Minio):
    """Create the HR documents bucket if it doesn't exist."""
    if not client.bucket_exists(settings.MINIO_BUCKET):
        client.make_bucket(settings.MINIO_BUCKET)


def upload_file(file_name: str, file_data: bytes, content_type: str = "application/octet-stream") -> str:
    """Upload a file to MinIO. Returns the object name."""
    client = get_minio_client()
    ensure_bucket_exists(client)

    client.put_object(
        settings.MINIO_BUCKET,
        file_name,
        BytesIO(file_data),
        length=len(file_data),
        content_type=content_type,
    )
    return file_name


def download_file(file_name: str) -> bytes:
    """Download a file from MinIO."""
    client = get_minio_client()
    response = client.get_object(settings.MINIO_BUCKET, file_name)
    data = response.read()
    response.close()
    response.release_conn()
    return data


def list_files() -> list:
    """List all files in the HR documents bucket."""
    client = get_minio_client()
    ensure_bucket_exists(client)
    objects = client.list_objects(settings.MINIO_BUCKET)
    return [obj.object_name for obj in objects]


def delete_file(file_name: str) -> None:
    """Delete a file from MinIO."""
    client = get_minio_client()
    ensure_bucket_exists(client)
    client.remove_object(settings.MINIO_BUCKET, file_name)
