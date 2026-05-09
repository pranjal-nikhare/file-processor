from pathlib import Path
from config.storage import R2
from storage.client import get_s3_client


def upload_file(local_path: str, key: str, bucket: str = R2.BUCKET) -> str:
    with open(local_path, "rb") as f:
        get_s3_client().put_object(Bucket=bucket, Key=key, Body=f.read())
    return key


def upload_bytes(data: bytes, key: str, bucket: str = R2.BUCKET) -> str:
    get_s3_client().put_object(Bucket=bucket, Key=key, Body=data)
    return key


def download_bytes(key: str, bucket: str = R2.BUCKET) -> bytes:
    response = get_s3_client().get_object(Bucket=bucket, Key=key)
    return response["Body"].read()


def download_file(key: str, local_path: str, bucket: str = R2.BUCKET) -> str:
    Path(local_path).parent.mkdir(parents=True, exist_ok=True)
    Path(local_path).write_bytes(download_bytes(key, bucket))
    return local_path


def delete_object(key: str, bucket: str = R2.BUCKET) -> None:
    get_s3_client().delete_object(Bucket=bucket, Key=key)


def list_objects(prefix: str = "", bucket: str = R2.BUCKET) -> list[str]:
    from storage.utils import list_keys
    return list_keys(prefix, bucket)
