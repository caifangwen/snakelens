"""S3-compatible storage with explicit credentials only."""

from urllib.parse import urlsplit
from .store import NAME, safe


class Bucket:
    prefix = "SnakeLensSync/"

    def __init__(self, url, bucket, region, user, password):
        import boto3
        from botocore.config import Config

        parts = urlsplit(url)
        if (
            parts.scheme != "https"
            or not parts.hostname
            or parts.username is not None
            or parts.query
            or parts.fragment
        ):
            raise ValueError("请输入 HTTPS S3 服务地址")
        if not all((bucket, region, user, password)):
            raise ValueError("需要存储桶、区域及访问凭据")
        self.bucket = bucket
        self.client = boto3.session.Session().client(
            "s3",
            endpoint_url=url,
            region_name=region,
            aws_access_key_id=user,
            aws_secret_access_key=password,
            config=Config(
                signature_version="s3v4",
                connect_timeout=10,
                read_timeout=90,
                retries={"max_attempts": 3, "mode": "standard"},
                request_checksum_calculation="when_required",
            ),
        )

    def names(self):
        pages = self.client.get_paginator("list_objects_v2").paginate(
            Bucket=self.bucket, Prefix=self.prefix
        )
        return {
            name
            for page in pages
            for row in page.get("Contents", [])
            if NAME.fullmatch(name := row["Key"].removeprefix(self.prefix))
        }

    def get(self, name):
        body = self.client.get_object(Bucket=self.bucket, Key=self.prefix + safe(name))[
            "Body"
        ]
        try:
            return body.read()
        finally:
            body.close()

    def put(self, name, data):
        self.client.put_object(
            Bucket=self.bucket, Key=self.prefix + safe(name), Body=data
        )
