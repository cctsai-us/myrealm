"""Copy every media file from the dev bucket to the QA bucket with the same keys (owner 12-02: QA = copy of dev).
Each side keeps its own keys: `out [prefix]` on ai-02 (env_run .env.dev) writes a tar stream of the dev bucket to stdout;
`in` on ai-01 (env_run .env.qa) reads it from stdin and uploads to the QA bucket. Run by script/copy_dev_to_qa.sh."""
import io                                                            # bytes as a file
import os                                                            # env
import sys                                                           # mode, stdin/stdout
import tarfile                                                       # streaming tar

import boto3                                                         # S3 client

CT = {"png": "image/png", "webp": "image/webp", "jpg": "image/jpeg", "jpeg": "image/jpeg",
      "glb": "model/gltf-binary", "mp3": "audio/mpeg", "wav": "audio/wav"}   # content type by extension
e = os.environ                                                       # keys from env_run, never argv
s3 = boto3.client("s3", region_name=e["MEDIA_S3_REGION"], aws_access_key_id=e["MEDIA_S3_ACCESS_KEY_ID"],
                  aws_secret_access_key=e["MEDIA_S3_SECRET_ACCESS_KEY"])   # this side's bucket
B = e["MEDIA_S3_BUCKET"]                                             # dev bucket (out) or QA bucket (in)


def keys(prefix: str = "") -> list[str]:
    """Every key in this side's bucket (only under prefix when given, owner 12-02: uploads/ first)."""
    return [o["Key"] for p in s3.get_paginator("list_objects_v2").paginate(Bucket=B, Prefix=prefix) for o in p.get("Contents", [])]


if sys.argv[1] == "out":                                             # ai-02: every dev object -> tar stream
    with tarfile.open(fileobj=sys.stdout.buffer, mode="w|", format=tarfile.PAX_FORMAT) as t:   # no disk; long keys ok
        for k in keys(sys.argv[2] if len(sys.argv) > 2 else ""):   # optional folder, e.g. uploads/
            body = s3.get_object(Bucket=B, Key=k)["Body"].read()     # read one file
            i = tarfile.TarInfo(k)                                   # tar entry named by its S3 key
            i.size = len(body)
            t.addfile(i, io.BytesIO(body))                           # into the stream
else:                                                                # ai-01: tar stream -> QA bucket, same keys
    have = set(keys())                                               # skip what QA already has
    n = 0                                                            # files uploaded
    with tarfile.open(fileobj=sys.stdin.buffer, mode="r|") as t:
        for i in t:
            if i.name in have:                                       # re-run safe
                continue
            s3.put_object(Bucket=B, Key=i.name, Body=t.extractfile(i).read(),
                          ContentType=CT.get(i.name.rsplit(".", 1)[-1].lower(), "application/octet-stream"))   # same key
            n += 1
            if n % 200 == 0:                                         # progress
                print("copied", n, file=sys.stderr, flush=True)
    print("done", n, file=sys.stderr, flush=True)                    # total
