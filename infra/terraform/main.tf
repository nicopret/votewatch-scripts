data "aws_caller_identity" "current" {}

locals {
  name_prefix                   = lower("${var.project_name}-${var.environment}")
  lambda_function_name          = "${local.name_prefix}-download-to-s3"
  lambda_role_name              = "${local.name_prefix}-download-to-s3-role"
  step_function_name            = "${local.name_prefix}-download-to-s3"
  step_functions_role_name      = "${local.name_prefix}-download-to-s3-step-functions-role"
  dynamodb_table_name           = "${local.name_prefix}-${var.dynamodb_table_base_name}"
  s3_bucket_name                = lower("${var.bucket_name_prefix}-${var.environment}-${data.aws_caller_identity.current.account_id}")
  step_function_definition_path = abspath("${path.module}/step_functions/download_to_s3.asl.json")

  canonical_download_lambda_handler_path      = abspath("${path.module}/../../lambdas/download_to_s3/handler.py")
  canonical_download_lambda_requirements_path = abspath("${path.module}/../../lambdas/download_to_s3/requirements.txt")
  canonical_download_lambda_build_dir         = abspath("${path.module}/.build/${var.environment}/download_to_s3")
  canonical_download_lambda_zip_path          = abspath("${path.module}/.build/${var.environment}/download_to_s3.zip")
}
