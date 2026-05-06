# Terraform Infrastructure

Terraform is the supported deployment path for VoteWatch AWS infrastructure. The previous ad hoc Lambda deployment script has been removed.

## What This Creates

- An environment-specific Lambda function for the canonical handler at `lambdas/download_to_s3/handler.py`
- An environment-specific Lambda function for `lambdas/merge_constituency_downloads/handler.py`
- An environment-specific Lambda function for `lambdas/upload_json_to_dynamo/handler.py`
- An environment-specific Step Functions state machine that downloads constituency source files to S3
- An environment-specific HTTP API with `POST /constituencies` to start the Step Functions workflow
- IAM roles and inline policies for Lambda logging, S3 reads/writes, and DynamoDB writes
- An IAM role and inline policy for Step Functions to invoke the workflow Lambdas
- An IAM role and inline policy for API Gateway to start the workflow
- An environment-specific DynamoDB maps table with `slug` as the partition key and `type` as the sort key
- An environment-specific DynamoDB national elections table with `constituencySlug` as the partition key and `electionDate` as the sort key
- A DynamoDB national map table named `votewatch-national-map` with `constituencySlug` as the partition key and `date` as the sort key
- An environment-specific DynamoDB MPs table with `mpSlug` as the partition key and `periodStart` as the sort key
- An environment-specific S3 bucket for geometry and artifact uploads

## Environment Naming

Resource names are isolated per environment:

- Download Lambda: `<project>-<environment>-download-to-s3`
- Merge Lambda: `<project>-<environment>-merge-constituency-downloads`
- Upload-to-Dynamo Lambda: `<project>-<environment>-upload-json-to-dynamo`
- Step Functions state machine: `<project>-<environment>-constituencies-update`
- HTTP API: `<project>-<environment>-constituencies-api`
- Download Lambda IAM role: `<project>-<environment>-download-to-s3-role`
- Merge Lambda IAM role: `<project>-<environment>-merge-constituency-downloads-role`
- Upload-to-Dynamo Lambda IAM role: `<project>-<environment>-upload-json-to-dynamo-role`
- Step Functions IAM role: `<project>-<environment>-constituencies-update-step-functions-role`
- API Gateway IAM role: `<project>-<environment>-constituencies-api-step-functions-role`
- DynamoDB maps: `<project>-<environment>-maps`
- DynamoDB national elections: `<project>-<environment>-national-elections`
- DynamoDB national map: `<project>-national-map`
- DynamoDB MPs: `<project>-<environment>-mps`
- S3 bucket: `<bucket-prefix>-<environment>-<aws-account-id>`

Including the AWS account ID in the bucket name prevents collisions because S3 bucket names are globally unique.

## Packaging

Terraform calls `package_lambda.py` during planning and apply. That script:

1. Reads the configured Lambda handler path
2. Copies that file into the deployment zip as `handler.py`
3. Installs dependencies from the Lambda-specific `requirements.txt` when present
4. Builds a zip artifact under `infra/terraform/.build/<environment>/`

`requests` and `openpyxl` are packaged explicitly where needed; they are not assumed to exist in the AWS Lambda runtime.

The Step Functions definition lives at `step_functions/constituencies_update.asl.json` and is rendered with `templatefile(...)` so Terraform injects the managed download Lambda ARN, the upload-to-Dynamo Lambda ARN, the environment-specific bucket name, and the national map table name.

The workflow is no longer runnable with empty input. Callers must provide `constituenciesDownload`, `constituenciesOutput`, and `date` when starting an execution. This is intended to make later API Gateway integration straightforward while Terraform still supplies the environment-specific bucket and persists the downloaded data into DynamoDB.

- Execution input must include:
- `constituenciesDownload`
- `constituenciesOutput`
- `date`
- Terraform still injects:
- `constituenciesMap.bucket = aws_s3_bucket.geometry.bucket`
- `constituenciesMap.fileUrl = execution input constituenciesDownload`
- `constituenciesMap.key = execution input constituenciesOutput`
- `uploadNationalMapToDynamo.tableName = aws_dynamodb_table.national_map.name`
- `uploadNationalMapToDynamo.recordsPath = features`
- `uploadNationalMapToDynamo.primaryKeyMapping.sourceField = properties.PCON24NM`
- `uploadNationalMapToDynamo.primaryKeyMapping.transform = slugify`
- `uploadNationalMapToDynamo.primaryKeyMapping.targetField = constituencySlug`
- `uploadNationalMapToDynamo.sortKeyMapping.sourceValue = execution input date`
- `uploadNationalMapToDynamo.sortKeyMapping.targetField = date`

The bucket is always environment-specific because it comes from the Terraform-managed S3 bucket for that environment.

## API Gateway

Terraform creates an HTTP API with a single route:

- `POST /constituencies`

The route starts the Terraform-managed Step Functions state machine by calling `states:StartExecution`. The raw JSON request body is passed through as the Step Functions execution input, so the body must include:

- `constituenciesDownload`
- `constituenciesOutput`
- `date`

Example request body:

```json
{
  "constituenciesDownload": "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/Westminster_Parliamentary_Constituencies_July_2024_Boundaries_UK_BGC/FeatureServer/0/query?where=1%3D1&outFields=*&outSR=4326&f=geojson",
  "constituenciesOutput": "raw/constituencies/uk-westminster-parliamentary-constituencies-july-2024-bgc.geojson",
  "date": "2026-05-04"
}
```

The API uses the HTTP API `$default` stage, so the output URL can be called directly as `<api-endpoint>/constituencies` with no stage segment.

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
- `merge_lambda_timeout`
- `lambda_memory_size`

You can override any of them with `-var` or custom `.tfvars` files.
