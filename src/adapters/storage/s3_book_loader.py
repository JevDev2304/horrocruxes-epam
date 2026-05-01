import logging
import boto3

from src.domain.ports import BookLoaderPort
from src.domain.registry import BOOKS
from src.config import S3_BUCKET, S3_PREFIX

_logger = logging.getLogger(__name__)


class S3BookLoaderAdapter(BookLoaderPort):
    """Secondary adapter: downloads a book .txt from S3 and returns its text."""

    def __init__(self) -> None:
        self._s3 = boto3.client("s3")

    def load(self, book_id: int) -> bytes:
        key = f"{S3_PREFIX}{BOOKS[book_id]['s3_file']}"
        _logger.debug("Loading s3://%s/%s", S3_BUCKET, key)
        response = self._s3.get_object(Bucket=S3_BUCKET, Key=key)
        return response["Body"].read()
