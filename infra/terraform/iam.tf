data "aws_iam_policy_document" "lambda_assume_role" {
  statement {
    effect = "Allow"

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }

    actions = ["sts:AssumeRole"]
  }
}

data "aws_iam_policy_document" "step_functions_assume_role" {
  statement {
    effect = "Allow"

    principals {
      type        = "Service"
      identifiers = ["states.amazonaws.com"]
    }

    actions = ["sts:AssumeRole"]
  }
}

data "aws_iam_policy_document" "api_gateway_assume_role" {
  statement {
    effect = "Allow"

    principals {
      type        = "Service"
      identifiers = ["apigateway.amazonaws.com"]
    }

    actions = ["sts:AssumeRole"]
  }
}

resource "aws_iam_role" "download_to_s3_lambda" {
  name               = local.lambda_role_name
  assume_role_policy = data.aws_iam_policy_document.lambda_assume_role.json
}

resource "aws_iam_role" "merge_constituency_downloads_lambda" {
  name               = local.merge_lambda_role_name
  assume_role_policy = data.aws_iam_policy_document.lambda_assume_role.json
}

resource "aws_iam_role" "upload_json_to_dynamo_lambda" {
  name               = local.upload_json_to_dynamo_role_name
  assume_role_policy = data.aws_iam_policy_document.lambda_assume_role.json
}

resource "aws_iam_role" "download_to_s3_step_functions" {
  name               = local.step_functions_role_name
  assume_role_policy = data.aws_iam_policy_document.step_functions_assume_role.json
}

resource "aws_iam_role" "api_gateway_step_functions" {
  name               = local.api_gateway_role_name
  assume_role_policy = data.aws_iam_policy_document.api_gateway_assume_role.json
}

data "aws_iam_policy_document" "download_to_s3_lambda" {
  statement {
    sid    = "CloudWatchLogs"
    effect = "Allow"
    actions = [
      "logs:CreateLogGroup",
      "logs:CreateLogStream",
      "logs:PutLogEvents",
    ]
    resources = ["arn:aws:logs:*:*:*"]
  }

  statement {
    sid    = "UploadToGeometryBucket"
    effect = "Allow"
    actions = [
      "s3:PutObject",
      "s3:AbortMultipartUpload",
    ]
    resources = ["${aws_s3_bucket.geometry.arn}/*"]
  }
}

data "aws_iam_policy_document" "merge_constituency_downloads_lambda" {
  statement {
    sid    = "CloudWatchLogs"
    effect = "Allow"
    actions = [
      "logs:CreateLogGroup",
      "logs:CreateLogStream",
      "logs:PutLogEvents",
    ]
    resources = ["arn:aws:logs:*:*:*"]
  }

  statement {
    sid    = "ListGeometryBucket"
    effect = "Allow"
    actions = [
      "s3:ListBucket",
    ]
    resources = [aws_s3_bucket.geometry.arn]
  }

  statement {
    sid    = "ReadAndWriteGeometryBucket"
    effect = "Allow"
    actions = [
      "s3:GetObject",
      "s3:PutObject",
      "s3:AbortMultipartUpload",
    ]
    resources = ["${aws_s3_bucket.geometry.arn}/*"]
  }
}

data "aws_iam_policy_document" "upload_json_to_dynamo_lambda" {
  statement {
    sid    = "CloudWatchLogs"
    effect = "Allow"
    actions = [
      "logs:CreateLogGroup",
      "logs:CreateLogStream",
      "logs:PutLogEvents",
    ]
    resources = ["arn:aws:logs:*:*:*"]
  }

  statement {
    sid    = "ReadPreparedArtifacts"
    effect = "Allow"
    actions = [
      "s3:GetObject",
    ]
    resources = ["${aws_s3_bucket.geometry.arn}/*"]
  }

  statement {
    sid    = "WriteDynamoRecords"
    effect = "Allow"
    actions = [
      "dynamodb:BatchWriteItem",
      "dynamodb:PutItem",
    ]
    resources = [
      aws_dynamodb_table.national_elections.arn,
      aws_dynamodb_table.national_map.arn,
    ]
  }
}

data "aws_iam_policy_document" "download_to_s3_step_functions" {
  statement {
    sid    = "InvokeWorkflowLambdas"
    effect = "Allow"
    actions = [
      "lambda:InvokeFunction",
    ]
    resources = [
      aws_lambda_function.download_to_s3.arn,
      "${aws_lambda_function.download_to_s3.arn}:*",
      aws_lambda_function.merge_constituency_downloads.arn,
      "${aws_lambda_function.merge_constituency_downloads.arn}:*",
      aws_lambda_function.upload_json_to_dynamo.arn,
      "${aws_lambda_function.upload_json_to_dynamo.arn}:*",
    ]
  }
}

data "aws_iam_policy_document" "api_gateway_step_functions" {
  statement {
    sid    = "StartConstituenciesWorkflow"
    effect = "Allow"
    actions = [
      "states:StartExecution",
    ]
    resources = [aws_sfn_state_machine.download_to_s3.arn]
  }
}

resource "aws_iam_role_policy" "download_to_s3_lambda" {
  name   = "${local.lambda_role_name}-policy"
  role   = aws_iam_role.download_to_s3_lambda.id
  policy = data.aws_iam_policy_document.download_to_s3_lambda.json
}

resource "aws_iam_role_policy" "merge_constituency_downloads_lambda" {
  name   = "${local.merge_lambda_role_name}-policy"
  role   = aws_iam_role.merge_constituency_downloads_lambda.id
  policy = data.aws_iam_policy_document.merge_constituency_downloads_lambda.json
}

resource "aws_iam_role_policy" "upload_json_to_dynamo_lambda" {
  name   = "${local.upload_json_to_dynamo_role_name}-policy"
  role   = aws_iam_role.upload_json_to_dynamo_lambda.id
  policy = data.aws_iam_policy_document.upload_json_to_dynamo_lambda.json
}

resource "aws_iam_role_policy" "download_to_s3_step_functions" {
  name   = "${local.step_functions_role_name}-policy"
  role   = aws_iam_role.download_to_s3_step_functions.id
  policy = data.aws_iam_policy_document.download_to_s3_step_functions.json
}

resource "aws_iam_role_policy" "api_gateway_step_functions" {
  name   = "${local.api_gateway_role_name}-policy"
  role   = aws_iam_role.api_gateway_step_functions.id
  policy = data.aws_iam_policy_document.api_gateway_step_functions.json
}
