from config.storage import R2
from storage.client import get_s3_client


def object_exists(key: str, bucket: str = R2.BUCKET) -> bool:
    try:
        get_s3_client().head_object(Bucket=bucket, Key=key)
        return True
    except Exception:
        return False


def list_keys(prefix: str = "", bucket: str = R2.BUCKET) -> list[str]:
    kwargs = {"Bucket": bucket}
    if prefix:
        kwargs["Prefix"] = prefix
    response = get_s3_client().list_objects_v2(**kwargs)
    return [obj["Key"] for obj in response.get("Contents", [])]
