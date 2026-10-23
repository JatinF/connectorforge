# applied: false
# terraform apply was not run. terraform-apply is not-run.
# This file does not configure a cloud provider, a database, or a cluster.

variable "name" {
  type    = string
  default = "connectorforge"
}

output "deployment_decision" {
  value = "NO-GO"
}
