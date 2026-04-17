data "external" "download_to_s3_package" {
  program = ["python", "${path.module}/package_lambda.py"]

  query = {
    handler_path = local.canonical_download_lambda_handler_path
    build_dir    = local.canonical_download_lambda_build_dir
    output_path  = local.canonical_download_lambda_zip_path
    requirements = local.canonical_download_lambda_requirements_path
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
