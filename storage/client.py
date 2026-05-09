import boto3
import urllib3
from config.storage import R2

_client = None


def get_s3_client():
    global _client
    if _client is None:
        R2.validate()
        if not R2.VERIFY_SSL:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        _client = boto3.client(
            "s3",
            endpoint_url=f"https://{R2.ACCOUNT_ID}.r2.cloudflarestorage.com",
            aws_access_key_id=R2.ACCESS_KEY_ID,
            aws_secret_access_key=R2.SECRET_ACCESS_KEY,
            region_name="auto",
            verify=R2.VERIFY_SSL,
        )
    return _client
