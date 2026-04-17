output "lambda_function_name" {
  description = "Environment-specific Lambda function name."
  value       = aws_lambda_function.download_to_s3.function_name
}

output "lambda_function_arn" {
  description = "ARN of the download_to_s3 Lambda."
  value       = aws_lambda_function.download_to_s3.arn
}

output "dynamodb_table_name" {
  description = "Environment-specific DynamoDB table name."
  value       = aws_dynamodb_table.maps.name
}

output "s3_bucket_name" {
  description = "Environment-specific S3 bucket name."
  value       = aws_s3_bucket.geometry.bucket
}

output "lambda_role_name" {
  description = "IAM role used by the Lambda."
  value       = aws_iam_role.download_to_s3_lambda.name
}

output "step_function_name" {
  description = "Environment-specific Step Functions state machine name."
  value       = aws_sfn_state_machine.download_to_s3.name
}

output "step_function_arn" {
  description = "ARN of the download_to_s3 Step Functions state machine."
  value       = aws_sfn_state_machine.download_to_s3.arn
}

output "step_function_default_input" {
  description = "Terraform-managed default payload used when the Step Functions workflow is started with empty input."
  value = {
    fileUrl = var.step_function_default_file_url
    bucket  = aws_s3_bucket.geometry.bucket
    key     = var.step_function_default_key
  }
}
