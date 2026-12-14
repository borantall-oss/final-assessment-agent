variable "project_id" {
  type        = string
  default     = "loas-borantall"
  description = "The GCP Project ID"
}

variable "region" {
  type        = string
  default     = "us-central1"
  description = "The GCP region to deploy resources in"
}
