terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
}

provider "google" {
  project = "loas-borantall"
  region  = "us-central1"
}

# 1. Provision a GCS Bucket for session backups (Category 5)
resource "google_storage_bucket" "agent_storage" {
  name          = "loas-borantall-agent-storage-bucket"
  location      = "US"
  force_destroy = true

  uniform_bucket_level_access = true
}

# 2. Provision Secret Manager Secret for GEMINI_API_KEY (Category 5)
resource "google_secret_manager_secret" "api_key_secret" {
  secret_id = "gemini-api-key"

  replication {
    auto {}
  }
}

# 3. Provision a Pub/Sub Topic for agent event tracking (Category 5)
resource "google_pubsub_topic" "agent_events" {
  name = "customer-support-agent-events"
}

# 4. Provision the Cloud Run V2 Service for the API (Category 5)
resource "google_cloud_run_v2_service" "agent_service" {
  name     = "customer-support-agent"
  location = "us-central1"
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    containers {
      image = "gcr.io/loas-borantall/customer-support-agent:latest"
      ports {
        container_port = 8080
      }
      
      env {
        name  = "GEMINI_API_KEY"
        value = "placeholder" # Safely populated at runtime via Secret Manager
      }
    }
  }
}
