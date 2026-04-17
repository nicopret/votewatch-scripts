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

resource "aws_iam_role" "download_to_s3_lambda" {
  name               = local.lambda_role_name
  assume_role_policy = data.aws_iam_policy_document.lambda_assume_role.json
}

resource "aws_iam_role" "download_to_s3_step_functions" {
  name               = local.step_functions_role_name
  assume_role_policy = data.aws_iam_policy_document.step_functions_assume_role.json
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

data "aws_iam_policy_document" "download_to_s3_step_functions" {
  statement {
    sid    = "InvokeDownloadToS3Lambda"
    effect = "Allow"
    actions = [
      "lambda:InvokeFunction",
    ]
    resources = [
      aws_lambda_function.download_to_s3.arn,
      "${aws_lambda_function.download_to_s3.arn}:*",
    ]
  }
}

resource "aws_iam_role_policy" "download_to_s3_lambda" {
  name   = "${local.lambda_role_name}-policy"
  role   = aws_iam_role.download_to_s3_lambda.id
  policy = data.aws_iam_policy_document.download_to_s3_lambda.json
}

resource "aws_iam_role_policy" "download_to_s3_step_functions" {
  name   = "${local.step_functions_role_name}-policy"
  role   = aws_iam_role.download_to_s3_step_functions.id
  policy = data.aws_iam_policy_document.download_to_s3_step_functions.json
}
