output "lambda_function_name" {
  description = "Environment-specific Lambda function name."
  value       = aws_lambda_function.download_to_s3.function_name
}

output "lambda_function_arn" {
  description = "ARN of the download_to_s3 Lambda."
  value       = aws_lambda_function.download_to_s3.arn
}

output "merge_lambda_function_name" {
  description = "Environment-specific Lambda function name for merge_constituency_downloads."
  value       = aws_lambda_function.merge_constituency_downloads.function_name
}

output "merge_lambda_function_arn" {
  description = "ARN of the merge_constituency_downloads Lambda."
  value       = aws_lambda_function.merge_constituency_downloads.arn
}

output "upload_json_to_dynamo_function_name" {
  description = "Environment-specific Lambda function name for upload_json_to_dynamo."
  value       = aws_lambda_function.upload_json_to_dynamo.function_name
}

output "upload_json_to_dynamo_function_arn" {
  description = "ARN of the upload_json_to_dynamo Lambda."
  value       = aws_lambda_function.upload_json_to_dynamo.arn
}

output "dynamodb_table_name" {
  description = "Environment-specific DynamoDB table name."
  value       = aws_dynamodb_table.maps.name
}

output "national_elections_table_name" {
  description = "Environment-specific DynamoDB table name for national election results."
  value       = aws_dynamodb_table.national_elections.name
}

output "national_elections_table_arn" {
  description = "ARN of the national election results DynamoDB table."
  value       = aws_dynamodb_table.national_elections.arn
}

output "national_map_table_name" {
  description = "DynamoDB table name for the national map table."
  value       = aws_dynamodb_table.national_map.name
}

output "national_map_table_arn" {
  description = "ARN of the national map DynamoDB table."
  value       = aws_dynamodb_table.national_map.arn
}

output "mps_table_name" {
  description = "Environment-specific DynamoDB table name for MPs."
  value       = aws_dynamodb_table.mps.name
}

output "mps_table_arn" {
  description = "ARN of the MPs DynamoDB table."
  value       = aws_dynamodb_table.mps.arn
}

output "s3_bucket_name" {
  description = "Environment-specific S3 bucket name."
  value       = aws_s3_bucket.geometry.bucket
}

output "lambda_role_name" {
  description = "IAM role used by the Lambda."
  value       = aws_iam_role.download_to_s3_lambda.name
}

output "merge_lambda_role_name" {
  description = "IAM role used by the merge_constituency_downloads Lambda."
  value       = aws_iam_role.merge_constituency_downloads_lambda.name
}

output "upload_json_to_dynamo_role_name" {
  description = "IAM role used by the upload_json_to_dynamo Lambda."
  value       = aws_iam_role.upload_json_to_dynamo_lambda.name
}

output "api_gateway_name" {
  description = "Environment-specific HTTP API name for the constituencies endpoint."
  value       = aws_apigatewayv2_api.constituencies.name
}

output "api_gateway_endpoint" {
  description = "Base HTTPS endpoint for the constituencies HTTP API."
  value       = aws_apigatewayv2_api.constituencies.api_endpoint
}

output "constituencies_api_url" {
  description = "POST URL for starting the constituencies_update Step Functions workflow."
  value       = "${aws_apigatewayv2_api.constituencies.api_endpoint}/constituencies"
}

output "api_gateway_role_name" {
  description = "IAM role used by API Gateway to start the Step Functions workflow."
  value       = aws_iam_role.api_gateway_step_functions.name
}

output "step_function_name" {
  description = "Environment-specific Step Functions state machine name."
  value       = aws_sfn_state_machine.download_to_s3.name
}

output "step_function_arn" {
  description = "ARN of the constituencies_update Step Functions state machine."
  value       = aws_sfn_state_machine.download_to_s3.arn
}

output "step_function_execution_input_example" {
  description = "Example execution input for the Step Functions workflow. constituenciesDownload, constituenciesOutput, and date must be supplied by the caller."
  value = {
    constituenciesDownload = "https://example.com/path/to/constituencies.geojson"
    constituenciesOutput   = "raw/constituencies/custom-input.geojson"
    date                   = "2026-05-04"
  }
}
