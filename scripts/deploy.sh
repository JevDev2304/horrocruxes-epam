#!/bin/bash
set -e

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILD_DIR=/tmp/horrocruxes-build
ZIP=/tmp/horrocruxes-deploy.zip
S3_BUCKET=harry-potter-books-epam
S3_KEY=sam-artifacts/horrocruxes-deploy.zip
FUNCTION_NAME=horrocruxes
RUNTIME=python:3.11

source "$ROOT/.env"

# Strip surrounding quotes from env vars if present
LANGFUSE_SECRET_KEY="${LANGFUSE_SECRET_KEY//\"/}"
LANGFUSE_PUBLIC_KEY="${LANGFUSE_PUBLIC_KEY//\"/}"
LANGFUSE_HOST="${LANGFUSE_HOST//\"/}"

echo "▶ Installing dependencies for linux/amd64 ($RUNTIME)..."
rm -rf "$BUILD_DIR"
docker run --rm \
  --platform linux/amd64 \
  --entrypoint /bin/bash \
  -v "$ROOT/requirements.txt":/requirements.txt \
  -v "$BUILD_DIR":/deps \
  "public.ecr.aws/lambda/$RUNTIME" \
  -c "pip install -r /requirements.txt -t /deps -q" \
  2>&1 | grep -v "^$\|notice"

echo "▶ Copying source code..."
cp -r "$ROOT/src" "$BUILD_DIR/src"

echo "▶ Creating zip..."
rm -f "$ZIP"
(cd "$BUILD_DIR" && zip -r "$ZIP" . -x "*.pyc" -x "*/__pycache__/*" > /dev/null)
echo "   Size: $(du -sh "$ZIP" | cut -f1)"

echo "▶ Uploading to S3..."
aws s3 cp "$ZIP" "s3://$S3_BUCKET/$S3_KEY"

echo "▶ Updating Lambda function code..."
aws lambda update-function-code \
  --function-name "$FUNCTION_NAME" \
  --s3-bucket "$S3_BUCKET" \
  --s3-key "$S3_KEY" \
  --query 'LastModified' --output text

echo "✓ Deploy complete"
