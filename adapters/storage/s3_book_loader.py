import os
import boto3

from domain.ports import BookLoaderPort
from config import BOOKS, S3_BUCKET, S3_PREFIX


class S3BookLoaderAdapter(BookLoaderPort):
    """Secondary adapter: downloads a book .txt from S3 and returns its text."""

    def __init__(self) -> None:
        self._s3 = boto3.client("s3")

    def load(self, book_id: int) -> bytes:
        key = f"{S3_PREFIX}{BOOKS[book_id]['s3_file']}"
        print(f"    s3://{S3_BUCKET}/{key}")
        response = self._s3.get_object(Bucket=S3_BUCKET, Key=key)
        return response["Body"].read()
