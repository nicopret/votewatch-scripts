resource "aws_apigatewayv2_api" "constituencies" {
  name          = local.api_gateway_name
  protocol_type = "HTTP"
}

resource "aws_apigatewayv2_integration" "start_constituencies_update" {
  api_id                 = aws_apigatewayv2_api.constituencies.id
  integration_type       = "AWS_PROXY"
  integration_subtype    = "StepFunctions-StartExecution"
  credentials_arn        = aws_iam_role.api_gateway_step_functions.arn
  payload_format_version = "1.0"
  timeout_milliseconds   = 30000

  request_parameters = {
    Input           = "$request.body"
    StateMachineArn = aws_sfn_state_machine.download_to_s3.arn
  }
}

resource "aws_apigatewayv2_route" "post_constituencies" {
  api_id    = aws_apigatewayv2_api.constituencies.id
  route_key = "POST /constituencies"
  target    = "integrations/${aws_apigatewayv2_integration.start_constituencies_update.id}"
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.constituencies.id
  name        = "$default"
  auto_deploy = true
}
