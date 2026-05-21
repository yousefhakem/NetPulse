import json
import boto3
from config import SQS_QUEUE_URL, AWS_REGION

# Create the client once at module level — don't recreate it every scrape cycle
sqs = boto3.client("sqs", region_name=AWS_REGION)

def publish(payload: dict) -> bool:
    """
    Send one metric payload to SQS.
    Returns True on success, False on failure.
    """
    try:
        sqs.send_message(
            QueueUrl=SQS_QUEUE_URL,
            MessageBody=json.dumps(payload),
            MessageAttributes={
                "service": {
                    "StringValue": payload["service"],
                    "DataType": "String",
                },
                "status": {
                    "StringValue": payload["status"],
                    "DataType": "String",
                }
            }
        )
        return True

    except Exception as e:
        # Log but don't crash — a publish failure shouldn't kill the scrape loop
        print(f"[publisher] Failed to publish for {payload['service']}: {e}")
        return False