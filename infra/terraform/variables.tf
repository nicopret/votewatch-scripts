variable "aws_region" {
  description = "AWS region for VoteWatch infrastructure."
  type        = string
  default     = "eu-west-2"
}

variable "environment" {
  description = "Environment name used for resource isolation."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9-]+$", var.environment))
    error_message = "environment must contain only lowercase letters, numbers, and hyphens."
  }
}

variable "project_name" {
  description = "Project name prefix used in resource naming."
  type        = string
  default     = "votewatch"
}

variable "bucket_name_prefix" {
  description = "Base prefix for the environment-specific S3 bucket."
  type        = string
  default     = "votewatch-geometry"
}

variable "dynamodb_table_base_name" {
  description = "Base logical name for the maps DynamoDB table."
  type        = string
  default     = "maps"
}

variable "lambda_runtime" {
  description = "Runtime for the download-to-s3 Lambda."
  type        = string
  default     = "python3.12"
}

variable "lambda_timeout" {
  description = "Lambda timeout in seconds."
  type        = number
  default     = 60
}

variable "lambda_memory_size" {
  description = "Lambda memory size in MB."
  type        = number
  default     = 256
}

variable "step_function_default_file_url" {
  description = "Default official download URL used by the download_to_s3 Step Functions workflow when started with empty input."
  type        = string
  default     = "https://open-geography-portalx-ons.hub.arcgis.com/api/download/v1/items/b49f0eeb2ce540f394831ba3a514d86e/geojson?layers=0"
}

variable "step_function_default_key" {
  description = "Default S3 object key used by the Step Functions workflow for the downloaded boundary file."
  type        = string
  default     = "raw/constituencies/uk-westminster-parliamentary-constituencies-july-2024-bgc.geojson"
}
