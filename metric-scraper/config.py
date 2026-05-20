import os

SERVICES = [
    {"name": "user",         "url": os.getenv("USER_URL",         "http://user-service:8000")},
    {"name": "order",        "url": os.getenv("ORDER_URL",        "http://order-service:8000")},
    {"name": "notification", "url": os.getenv("NOTIFICATION_URL", "http://notification-service:8000")},
]


SCRAPE_INTERVAL_SECONDS = int(os.getenv("SCRAPE_INTERVAL", 5))
METRICS_PATH = os.getenv("METRICS_PATH", "/metrics")
REQUEST_TIMEOUT_SECONDS = float(os.getenv("REQUEST_TIMEOUT", "3.0"))

SQS_QUEUE_URL = os.getenv("SQS_QUEUE_URL")  # required — will crash if missing
AWS_REGION = os.getenv("AWS_REGION", "eu-central-1")
