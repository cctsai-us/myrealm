"""Where asset files are kept, after yoii backend/provider/file_store (LocalStore / S3Store, put/get/delete).
Every file is first written on ai-02 under ASSET_ROOT (the 19 TB disk); with MEDIA_STORAGE=s3 it is then copied to
the bucket under the same key (its path relative to ASSET_ROOT). Players read S3 files only through CloudFront signed
URLs (doc/aws_dev_media_setup.md): the bucket is private and the distribution needs a signature.
Settings (envs/.env.dev, loaded by script/env_run.py, never printed):
  MEDIA_STORAGE=local|s3, MEDIA_S3_BUCKET, MEDIA_S3_REGION, MEDIA_S3_ACCESS_KEY_ID, MEDIA_S3_SECRET_ACCESS_KEY,
  MEDIA_PUBLIC_URL (CloudFront host), MEDIA_CF_KEY_PAIR_ID, MEDIA_CF_PRIVATE_KEY (base64 of the PEM), MEDIA_URL_TTL_S."""
import base64                                                        # the private key is stored as base64
import datetime as dt                                                # signature expiry
import os                                                            # settings from env
import time                                                          # the current URL window
from functools import lru_cache                                      # one client / signer per process

CACHE = "public, max-age=31536000, immutable"                        # a key never gets other content (key = sha or uuid)


def env(name: str) -> str:
    return (os.getenv(name) or "").split(" #")[0].strip()           # value without a trailing comment


def storage() -> str:
    """Where new files go: "s3" when MEDIA_STORAGE=s3, else "local" (ai-02 only)."""
    return "s3" if env("MEDIA_STORAGE") == "s3" else "local"


class S3Store:
    name = "s3"                                                      # stored in game.asset.storage

    def __init__(self):
        import boto3                                                 # only needed when S3 is used
        self.bucket = env("MEDIA_S3_BUCKET")                         # myrealm-s3-dev
        key, secret = env("MEDIA_S3_ACCESS_KEY_ID"), env("MEDIA_S3_SECRET_ACCESS_KEY")   # uploader user
        creds = {"aws_access_key_id": key, "aws_secret_access_key": secret} if key and secret else {}   # or a role
        self.client = boto3.client("s3", region_name=env("MEDIA_S3_REGION"), **creds)   # ap-east-2

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type, CacheControl=CACHE)

    def get(self, key: str) -> bytes:
        return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()   # the bytes

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)       # only for files not approved / tests


@lru_cache(maxsize=1)
def s3() -> S3Store:
    return S3Store()                                                 # one client per process


@lru_cache(maxsize=1)
def _signer():
    from botocore.signers import CloudFrontSigner                    # canned-policy signed URLs
    from cryptography.hazmat.primitives import hashes, serialization  # RSA key
    from cryptography.hazmat.primitives.asymmetric import padding     # PKCS#1 v1.5
    priv = serialization.load_pem_private_key(base64.b64decode(env("MEDIA_CF_PRIVATE_KEY")), password=None)   # PEM
    return CloudFrontSigner(env("MEDIA_CF_KEY_PAIR_ID"), lambda m: priv.sign(m, padding.PKCS1v15(), hashes.SHA1()))   # as CloudFront wants


def window_s() -> int:
    """How long one signed URL stays the same (MEDIA_URL_TTL_S, default 600)."""
    return int(env("MEDIA_URL_TTL_S") or 600)


def signed_url(key: str) -> str:
    """A CloudFront URL that is identical for the whole time window, so browsers and CloudFront cache it.
    It expires at the end of the NEXT window: always 1 to 2 windows left when handed out (owner 12-01)."""
    w = window_s()                                                   # e.g. 600 s
    end = (int(time.time()) // w + 2) * w                            # end of the next window (same for every call in this one)
    until = dt.datetime.fromtimestamp(end, dt.timezone.utc)          # as CloudFront wants it
    return _signer().generate_presigned_url(f"{env('MEDIA_PUBLIC_URL').rstrip('/')}/{key}", date_less_than=until)


def cache_s() -> int:
    """Seconds until this window ends (the redirect may be cached that long)."""
    w = window_s()
    return w - int(time.time()) % w                                  # the URL changes then
