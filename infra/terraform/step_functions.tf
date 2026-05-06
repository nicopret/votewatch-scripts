resource "aws_sfn_state_machine" "download_to_s3" {
  name     = local.step_function_name
  role_arn = aws_iam_role.download_to_s3_step_functions.arn

  definition = templatefile(local.step_function_definition_path, {
    download_lambda_arn              = aws_lambda_function.download_to_s3.arn
    upload_json_to_dynamo_lambda_arn = aws_lambda_function.upload_json_to_dynamo.arn
    bucket_name                      = aws_s3_bucket.geometry.bucket
    national_map_table_name          = aws_dynamodb_table.national_map.name
  })

  depends_on = [
    aws_iam_role_policy.download_to_s3_step_functions,
  ]
}
