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

variable "merge_lambda_timeout" {
  description = "Timeout in seconds for the merge_constituency_downloads Lambda."
  type        = number
  default     = 600
}

variable "lambda_memory_size" {
  description = "Lambda memory size in MB."
  type        = number
  default     = 256
}

variable "step_function_merged_constituencies_default_key" {
  description = "Default S3 object key used by the Step Functions workflow for the merged constituency artifact."
  type        = string
  default     = "processed/constituencies/merged-latest.json"
}
