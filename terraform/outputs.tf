output "service_url" {
  value       = google_cloud_run_v2_service.agent_service.uri
  description = "The URL of the deployed Cloud Run service"
}

output "bucket_name" {
  value       = google_storage_bucket.agent_storage.name
  description = "The name of the GCS storage bucket"
}
