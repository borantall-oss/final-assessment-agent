# Terraform Configuration for Agent Deployment (Category 5)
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
    }
  }
}
