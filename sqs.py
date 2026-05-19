
import boto3
import json
session = boto3.Session(profile_name="netpulse-dev")
sqs = session.client("sqs", region_name="eu-central-1")
QUEUE_URL = "https://sqs.eu-central-1.amazonaws.com/851725525399/netpulse-metrics"

# Send a test message
sqs.send_message(
    QueueUrl=QUEUE_URL,
    MessageBody=json.dumps({
        "service": "test",
        "status": "ok",
        "scraped_at": "2026-05-13T10:00:00Z",
        "metrics": {"latency": {"p99_ms": 42}}
    })
)
print("Sent.")

# Receive it back
response = sqs.receive_message(
    QueueUrl=QUEUE_URL,
    MaxNumberOfMessages=1,
    WaitTimeSeconds=5
)

messages = response.get("Messages", [])
if messages:
    msg = messages[0]
    print("Received:", json.loads(msg["Body"]))
    
    # Delete it — IMPORTANT, always delete after processing
    sqs.delete_message(
        QueueUrl=QUEUE_URL,
        ReceiptHandle=msg["ReceiptHandle"]
    )
    print("Deleted.")
else:
    print("No messages.")