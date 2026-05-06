data "aws_caller_identity" "current" {}

locals {
  name_prefix                         = lower("${var.project_name}-${var.environment}")
  lambda_function_name                = "${local.name_prefix}-download-to-s3"
  lambda_role_name                    = "${local.name_prefix}-download-to-s3-role"
  merge_lambda_function_name          = "${local.name_prefix}-merge-constituency-downloads"
  merge_lambda_role_name              = "${local.name_prefix}-merge-constituency-downloads-role"
  upload_json_to_dynamo_function_name = "${local.name_prefix}-upload-json-to-dynamo"
  upload_json_to_dynamo_role_name     = "${local.name_prefix}-upload-json-to-dynamo-role"
  step_function_name                  = "${local.name_prefix}-constituencies-update"
  step_functions_role_name            = "${local.name_prefix}-constituencies-update-step-functions-role"
  api_gateway_name                    = "${local.name_prefix}-constituencies-api"
  api_gateway_role_name               = "${local.name_prefix}-constituencies-api-step-functions-role"
  dynamodb_table_name                 = "${local.name_prefix}-${var.dynamodb_table_base_name}"
  national_elections_table_name       = "${local.name_prefix}-national-elections"
  national_map_table_name             = "${var.project_name}-national-map"
  mps_table_name                      = "${local.name_prefix}-mps"
  s3_bucket_name                      = lower("${var.bucket_name_prefix}-${var.environment}-${data.aws_caller_identity.current.account_id}")
  step_function_definition_path       = abspath("${path.module}/step_functions/constituencies_update.asl.json")

  canonical_download_lambda_handler_path            = abspath("${path.module}/../../lambdas/download_to_s3/handler.py")
  canonical_download_lambda_requirements_path       = abspath("${path.module}/../../lambdas/download_to_s3/requirements.txt")
  canonical_download_lambda_build_dir               = abspath("${path.module}/.build/${var.environment}/download_to_s3")
  canonical_download_lambda_zip_path                = abspath("${path.module}/.build/${var.environment}/download_to_s3.zip")
  canonical_merge_lambda_handler_path               = abspath("${path.module}/../../lambdas/merge_constituency_downloads/handler.py")
  canonical_merge_lambda_requirements_path          = abspath("${path.module}/../../lambdas/merge_constituency_downloads/requirements.txt")
  canonical_merge_lambda_build_dir                  = abspath("${path.module}/.build/${var.environment}/merge_constituency_downloads")
  canonical_merge_lambda_zip_path                   = abspath("${path.module}/.build/${var.environment}/merge_constituency_downloads.zip")
  canonical_upload_json_to_dynamo_handler_path      = abspath("${path.module}/../../lambdas/upload_json_to_dynamo/handler.py")
  canonical_upload_json_to_dynamo_requirements_path = abspath("${path.module}/../../lambdas/upload_json_to_dynamo/requirements.txt")
  canonical_upload_json_to_dynamo_build_dir         = abspath("${path.module}/.build/${var.environment}/upload_json_to_dynamo")
  canonical_upload_json_to_dynamo_zip_path          = abspath("${path.module}/.build/${var.environment}/upload_json_to_dynamo.zip")
}
