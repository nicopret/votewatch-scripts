# Terraform Infrastructure

Terraform is the supported deployment path for VoteWatch AWS infrastructure. The previous ad hoc Lambda deployment script has been removed.

## What This Creates

- An environment-specific Lambda function for the canonical handler at `lambdas/download_to_s3/handler.py`
- An environment-specific Step Functions state machine that invokes that Lambda
- An IAM role and inline policy for Lambda logging and S3 uploads
- An IAM role and inline policy for Step Functions to invoke the Lambda
- An environment-specific DynamoDB table with `slug` as the partition key and `type` as the sort key
- An environment-specific S3 bucket for geometry and artifact uploads

## Environment Naming

Resource names are isolated per environment:

- Lambda: `<project>-<environment>-download-to-s3`
- Step Functions state machine: `<project>-<environment>-download-to-s3`
- IAM role: `<project>-<environment>-download-to-s3-role`
- Step Functions IAM role: `<project>-<environment>-download-to-s3-step-functions-role`
- DynamoDB: `<project>-<environment>-maps`
- S3 bucket: `<bucket-prefix>-<environment>-<aws-account-id>`

Including the AWS account ID in the bucket name prevents collisions because S3 bucket names are globally unique.

## Packaging

Terraform calls `package_lambda.py` during planning and apply. That script:

1. Reads the canonical handler path `lambdas/download_to_s3/handler.py`
2. Copies that file into the deployment zip as `handler.py`
3. Installs dependencies from `lambdas/download_to_s3/requirements.txt`
4. Builds a zip artifact under `infra/terraform/.build/<environment>/`

`requests` is packaged explicitly; it is not assumed to exist in the AWS Lambda runtime.

The Step Functions definition lives at `step_functions/download_to_s3.asl.json` and is rendered with `templatefile(...)` so `aws_lambda_function.download_to_s3.arn` is injected at apply time. That keeps the workflow pointed at the Terraform-managed Lambda for the selected environment.

Terraform also injects default workflow input so the Step Functions execution can be started with empty input. The default payload is:

- `fileUrl = var.step_function_default_file_url`
- `bucket = aws_s3_bucket.geometry.bucket`
- `key = var.step_function_default_key`

The bucket is always environment-specific because it comes from the Terraform-managed S3 bucket for that environment.

## Deploy

Initialize Terraform:

```bash
cd infra/terraform
terraform init
```

Deploy test:

```bash
terraform plan -var-file=environments/test.tfvars
terraform apply -var-file=environments/test.tfvars
```

Deploy production:

```bash
terraform plan -var-file=environments/production.tfvars
terraform apply -var-file=environments/production.tfvars
```

## Variables

The main inputs are:

- `environment`
- `aws_region`
- `project_name`
- `bucket_name_prefix`
- `dynamodb_table_base_name`
- `lambda_runtime`
- `lambda_timeout`
- `lambda_memory_size`
- `step_function_default_file_url`
- `step_function_default_key`

You can override any of them with `-var` or custom `.tfvars` files.
