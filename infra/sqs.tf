terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "eu-central-1"
}

# Main metrics queue
resource "aws_sqs_queue" "metrics" {
  name                       = "netpulse-metrics"
  visibility_timeout_seconds = 30
  message_retention_seconds  = 345600   # 4 days
  receive_wait_time_seconds  = 20       # long polling
}

# IAM policy — only allow the specific actions your collector and detector need
resource "aws_iam_policy" "netpulse_sqs" {
  name = "netpulse-sqs-policy"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "sqs:SendMessage",          # collector needs this
          "sqs:ReceiveMessage",        # detector needs this
          "sqs:DeleteMessage",         # detector needs this
          "sqs:GetQueueAttributes",    # both need this for health checks
        ]
        Resource = [
          aws_sqs_queue.metrics.arn,
          aws_sqs_queue.metrics_dlq.arn,
        ]
      }
    ]
  })
}

# Output the queue URL so you don't have to look it up
output "metrics_queue_url" {
  value = aws_sqs_queue.metrics.url
}