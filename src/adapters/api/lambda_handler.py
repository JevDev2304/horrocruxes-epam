"""
Primary / driving adapter: AWS Lambda via Mangum.
Drop-in replacement for main.py when deploying to Lambda + API Gateway.

Usage in template.yaml / serverless.yml:
    Handler: adapters.api.lambda_handler.handler
"""
from mangum import Mangum

from src.main import app  # reuses the same wired FastAPI app

handler = Mangum(app, lifespan="off")
