data "external" "download_to_s3_package" {
  program = ["python", "${path.module}/package_lambda.py"]

  query = {
    handler_path = local.canonical_download_lambda_handler_path
    build_dir    = local.canonical_download_lambda_build_dir
    output_path  = local.canonical_download_lambda_zip_path
    requirements = local.canonical_download_lambda_requirements_path
  }
}

data "external" "merge_constituency_downloads_package" {
  program = ["python", "${path.module}/package_lambda.py"]

  query = {
    handler_path = local.canonical_merge_lambda_handler_path
    build_dir    = local.canonical_merge_lambda_build_dir
    output_path  = local.canonical_merge_lambda_zip_path
    requirements = local.canonical_merge_lambda_requirements_path
  }
}

data "external" "upload_json_to_dynamo_package" {
  program = ["python", "${path.module}/package_lambda.py"]

  query = {
    handler_path = local.canonical_upload_json_to_dynamo_handler_path
    build_dir    = local.canonical_upload_json_to_dynamo_build_dir
    output_path  = local.canonical_upload_json_to_dynamo_zip_path
    requirements = local.canonical_upload_json_to_dynamo_requirements_path
  }
}

resource "aws_lambda_function" "download_to_s3" {
  function_name = local.lambda_function_name
  role          = aws_iam_role.download_to_s3_lambda.arn
  runtime       = var.lambda_runtime
  handler       = "handler.handler"

  filename         = data.external.download_to_s3_package.result.output_path
  source_code_hash = data.external.download_to_s3_package.result.source_code_hash

  timeout     = var.lambda_timeout
  memory_size = var.lambda_memory_size

  depends_on = [
    aws_iam_role_policy.download_to_s3_lambda,
    aws_s3_bucket.geometry,
  ]
}

resource "aws_lambda_function" "merge_constituency_downloads" {
  function_name = local.merge_lambda_function_name
  role          = aws_iam_role.merge_constituency_downloads_lambda.arn
  runtime       = var.lambda_runtime
  handler       = "handler.handler"

  filename         = data.external.merge_constituency_downloads_package.result.output_path
  source_code_hash = data.external.merge_constituency_downloads_package.result.source_code_hash

  timeout     = var.merge_lambda_timeout
  memory_size = var.lambda_memory_size

  depends_on = [
    aws_iam_role_policy.merge_constituency_downloads_lambda,
    aws_s3_bucket.geometry,
  ]
}

resource "aws_lambda_function" "upload_json_to_dynamo" {
  function_name = local.upload_json_to_dynamo_function_name
  role          = aws_iam_role.upload_json_to_dynamo_lambda.arn
  runtime       = var.lambda_runtime
  handler       = "handler.handler"

  filename         = data.external.upload_json_to_dynamo_package.result.output_path
  source_code_hash = data.external.upload_json_to_dynamo_package.result.source_code_hash

  timeout     = var.lambda_timeout
  memory_size = var.lambda_memory_size

  depends_on = [
    aws_iam_role_policy.upload_json_to_dynamo_lambda,
    aws_s3_bucket.geometry,
  ]
}
