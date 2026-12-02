mock_provider "google" {
  mock_resource "google_service_account" {
    defaults = { email = "refund-worker@example-project.iam.gserviceaccount.com" }
  }
}

variables { project_id = "example-project" }

run "defaults_are_consistent" {
  command = plan
  assert {
    condition     = google_pubsub_subscription.refund_workers.ack_deadline_seconds > var.worker_grace_seconds
    error_message = "ack deadline must exceed worker grace period"
  }
  assert {
    condition     = google_pubsub_subscription.refund_workers.dead_letter_policy[0].max_delivery_attempts == 5
    error_message = "expected five delivery attempts before dead-lettering"
  }
  assert {
    condition     = google_pubsub_subscription.refund_workers.enable_exactly_once_delivery == false
    error_message = "design assumes at-least-once delivery"
  }
}

run "worker_role_is_subscribe_only" {
  command = apply
  assert {
    condition     = google_pubsub_subscription_iam_member.worker_subscribe.role == "roles/pubsub.subscriber"
    error_message = "workers must not publish or administer"
  }
}

run "ack_deadline_shorter_than_grace_is_rejected" {
  command = plan
  variables { ack_deadline_seconds = 60 }
  expect_failures = [google_pubsub_subscription.refund_workers]
}

run "too_few_delivery_attempts_is_rejected" {
  command = plan
  variables { max_delivery_attempts = 2 }
  expect_failures = [var.max_delivery_attempts]
}
