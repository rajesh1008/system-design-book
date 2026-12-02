# Hypothetical Lakeshore refund command queue on Google Cloud Pub/Sub. Teaching module:
# validated and unit-tested with a mock provider; never planned or applied against a real project.
terraform {
  required_version = ">= 1.7"
  required_providers {
    google = { source = "hashicorp/google", version = "~> 6.0" }
  }
}

variable "project_id" { type = string }
variable "region" {
  type    = string
  default = "europe-west2"
}
variable "worker_grace_seconds" {
  type        = number
  default     = 120
  description = "terminationGracePeriodSeconds of the refund workers (k8s/20-worker.yaml)."
}
variable "ack_deadline_seconds" {
  type    = number
  default = 180
  validation {
    condition     = var.ack_deadline_seconds >= 10 && var.ack_deadline_seconds <= 600
    error_message = "Pub/Sub ack deadlines must be between 10 and 600 seconds."
  }
}
variable "max_delivery_attempts" {
  type    = number
  default = 5
  validation {
    condition     = var.max_delivery_attempts >= 5 && var.max_delivery_attempts <= 100
    error_message = "Dead-letter max_delivery_attempts must be between 5 and 100."
  }
}

locals {
  labels = { system = "lakeshore-agent-platform", path = "refunds", data = "hypothetical" }
}

resource "google_pubsub_topic" "refund_commands" {
  project                    = var.project_id
  name                       = "refund-commands"
  labels                     = local.labels
  message_retention_duration = "604800s"
}

resource "google_pubsub_topic" "refund_dead_letter" {
  project = var.project_id
  name    = "refund-commands-dead-letter"
  labels  = local.labels
}

resource "google_pubsub_subscription" "refund_workers" {
  project              = var.project_id
  name                 = "refund-workers"
  topic                = google_pubsub_topic.refund_commands.id
  ack_deadline_seconds = var.ack_deadline_seconds
  labels               = local.labels
  # At-least-once delivery is assumed by the design (Chapter 24); exactly-once delivery is not relied on.
  enable_exactly_once_delivery = false
  retry_policy {
    minimum_backoff = "10s"
    maximum_backoff = "300s"
  }
  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.refund_dead_letter.id
    max_delivery_attempts = var.max_delivery_attempts
  }
  lifecycle {
    precondition {
      condition     = var.ack_deadline_seconds > var.worker_grace_seconds
      error_message = "The ack deadline must exceed the worker grace period, or a draining worker's message is redelivered while it is still being processed."
    }
  }
}

resource "google_service_account" "refund_worker" {
  project      = var.project_id
  account_id   = "refund-worker"
  display_name = "Refund worker (subscribe only; effects go through the tool gateway)"
}

resource "google_pubsub_subscription_iam_member" "worker_subscribe" {
  project      = var.project_id
  subscription = google_pubsub_subscription.refund_workers.name
  role         = "roles/pubsub.subscriber"
  member       = "serviceAccount:${google_service_account.refund_worker.email}"
}

output "subscription" { value = google_pubsub_subscription.refund_workers.name }
