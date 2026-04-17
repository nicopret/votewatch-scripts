resource "aws_sfn_state_machine" "download_to_s3" {
  name     = local.step_function_name
  role_arn = aws_iam_role.download_to_s3_step_functions.arn

  definition = templatefile(local.step_function_definition_path, {
    lambda_function_arn = aws_lambda_function.download_to_s3.arn
    default_file_url    = var.step_function_default_file_url
    default_bucket      = aws_s3_bucket.geometry.bucket
    default_key         = var.step_function_default_key
  })

  depends_on = [
    aws_iam_role_policy.download_to_s3_step_functions,
  ]
}
