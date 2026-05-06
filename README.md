# votewatch-scripts

## Overview

Terraform is the source of truth for VoteWatch AWS infrastructure in this repository. It manages:

- the canonical Python download Lambda at `lambdas/download_to_s3/handler.py`
- the Step Functions state machine that invokes that Lambda
- the API Gateway endpoint that starts that Step Functions workflow
- the Lambda IAM role and policies
- the Step Functions IAM role and policy
- the DynamoDB table for map data
- the DynamoDB table for national and constituency election results
- the DynamoDB table for current and historic MPs
- the S3 bucket for geometry and artifact uploads

Infrastructure is isolated by environment. `test` and `production` create separate Lambda functions, DynamoDB tables, IAM roles, and S3 buckets so test changes do not modify production resources.

Manual deployment scripts are no longer the supported path. Terraform replaces the previous ad hoc deployment approach, and the canonical download Lambda is deployed only from `lambdas/download_to_s3/handler.py`.

## Repository Paths

- Terraform root: `infra/terraform`
- Test variables: `infra/terraform/environments/test.tfvars`
- Production variables: `infra/terraform/environments/production.tfvars`
- Lambda source: `lambdas/download_to_s3/handler.py`
- Lambda dependencies: `lambdas/download_to_s3/requirements.txt`
- Local CLI scripts: `scripts/download_constituencies.py`

## Prerequisites

Before running Terraform, make sure you have:

- Terraform installed
- Python installed and available as `python`
- `pip` available through that Python installation
- AWS CLI installed
- AWS credentials configured locally
- access to the target AWS account and region
- network access to:
  - `registry.terraform.io` so Terraform can install providers
  - PyPI so Lambda dependencies from `requirements.txt` can be packaged

Check your AWS identity before planning or applying:

```bash
aws sts get-caller-identity
aws configure list
```

## Deployment Model

This repo uses explicit environment-specific `.tfvars` files. It does not rely on Terraform workspaces.

Use:

- `environments/test.tfvars` for test
- `environments/production.tfvars` for production

Always pass the intended `-var-file` on every `terraform plan` and `terraform apply`.

## Terraform Variables

Terraform variables are defined in `infra/terraform/variables.tf`.

Values that matter most:

- `environment`
  - required
  - set in the environment `.tfvars` file
  - current values:
    - `test` in `infra/terraform/environments/test.tfvars`
    - `production` in `infra/terraform/environments/production.tfvars`
- `aws_region`
  - defaults to `eu-west-2`
  - also set in the environment `.tfvars` files
- `project_name`
  - default: `votewatch`
- `bucket_name_prefix`
  - default: `votewatch-geometry`
- `dynamodb_table_base_name`
  - default: `maps`
- `lambda_runtime`
  - default: `python3.12`
- `lambda_timeout`
  - default: `60`
- `merge_lambda_timeout`
  - default: `600`
- `lambda_memory_size`
  - default: `256`
You can keep the defaults, or override them with `-var` or a custom `.tfvars` file.

For the Step Functions workflow, the S3 bucket is not typed manually. Terraform derives it from the environment-specific S3 bucket it creates.

## How Environments Work

Environment isolation comes from the `environment` variable and deterministic naming.

Examples:

- Lambda function:
  - test: `votewatch-test-download-to-s3`
  - production: `votewatch-production-download-to-s3`
- Step Functions state machine:
  - test: `votewatch-test-constituencies-update`
  - production: `votewatch-production-constituencies-update`
- HTTP API:
  - test: `votewatch-test-constituencies-api`
  - production: `votewatch-production-constituencies-api`
- IAM role:
  - test: `votewatch-test-download-to-s3-role`
  - production: `votewatch-production-download-to-s3-role`
- Step Functions IAM role:
  - test: `votewatch-test-constituencies-update-step-functions-role`
  - production: `votewatch-production-constituencies-update-step-functions-role`
- API Gateway IAM role:
  - test: `votewatch-test-constituencies-api-step-functions-role`
  - production: `votewatch-production-constituencies-api-step-functions-role`
- DynamoDB table:
  - test: `votewatch-test-maps`
  - production: `votewatch-production-maps`
- National elections table:
  - test: `votewatch-test-national-elections`
  - production: `votewatch-production-national-elections`
- National map table:
  - all environments: `votewatch-national-map`
- MPs table:
  - test: `votewatch-test-mps`
  - production: `votewatch-production-mps`
- S3 bucket:
  - test: `votewatch-geometry-test-<aws-account-id>`
  - production: `votewatch-geometry-production-<aws-account-id>`

The S3 bucket name includes the AWS account ID because bucket names are globally unique.

To create a new environment safely, copy one of the existing files in `infra/terraform/environments/`, set a new `environment` value, then use that file explicitly with `-var-file`.

The Step Functions execution still uses environment-specific infrastructure, but callers must now supply the constituency source URL and destination key when they start the execution.

Terraform also creates an HTTP API route at `POST /constituencies` for each environment. That route starts the environment-specific Step Functions state machine and passes the raw JSON request body through as the execution input.

## Initial Setup

Initialize Terraform from the Terraform directory:

```bash
cd infra/terraform
terraform init
```

If you want to see the resolved configuration inputs before a plan, inspect the environment file you are about to use:

```bash
type environments\test.tfvars
```

## Deploying To Test

Deploy to test first. Do not start with production.

From `infra/terraform`:

```bash
terraform plan -var-file=environments/test.tfvars -out=test.tfplan
terraform apply test.tfplan
```

This is the safest normal flow because it:

- makes the target environment explicit
- lets you review the exact plan before apply
- avoids accidentally applying production settings

If you want to inspect the planned values after planning:

```bash
terraform show test.tfplan
```

## Deploying To Production

Only deploy production after the same change has been reviewed in test.

From `infra/terraform`:

```bash
terraform plan -var-file=environments/production.tfvars -out=production.tfplan
terraform apply production.tfplan
```

Pause before `apply` and confirm:

- you are in `infra/terraform`
- the plan was created with `environments/production.tfvars`
- the resource names in the plan include `production`
- the AWS account from `aws sts get-caller-identity` is the intended production account

## Common Terraform Commands

Initialize providers:

```bash
cd infra/terraform
terraform init
```

Format Terraform files:

```bash
terraform fmt -recursive
```

Plan test:

```bash
terraform plan -var-file=environments/test.tfvars
```

Plan production:

```bash
terraform plan -var-file=environments/production.tfvars
```

Apply test:

```bash
terraform apply -var-file=environments/test.tfvars
```

Apply production:

```bash
terraform apply -var-file=environments/production.tfvars
```

Destroy a test environment:

```bash
terraform destroy -var-file=environments/test.tfvars
```

Do not run `terraform destroy` against production casually.

## Lambda Packaging

Terraform packages the Lambda as part of the workflow by running `infra/terraform/package_lambda.py`.

That packaging step:

- reads the canonical handler path `lambdas/download_to_s3/handler.py`
- copies that file into the Lambda zip as `handler.py`
- installs dependencies from `lambdas/download_to_s3/requirements.txt`
- builds a zip under `infra/terraform/.build/<environment>/`

`requests` is packaged explicitly. It is not assumed to exist in the AWS Lambda runtime.

The Step Functions state machine does not hardcode Lambda ARNs. Terraform renders `infra/terraform/step_functions/constituencies_update.asl.json` with `templatefile(...)` and injects the download Lambda ARN, the upload-to-Dynamo Lambda ARN, the environment-specific S3 bucket, and the `votewatch-national-map` table name.

## Step Functions Download Parameters

The Step Functions workflow is not runnable with empty input. Callers must provide `constituenciesDownload`, `constituenciesOutput`, and `date` when starting an execution.

Execution-time requirements:

- `constituenciesDownload` must be supplied by the caller
- `constituenciesOutput` must be supplied by the caller
- `date` must be supplied by the caller
- the S3 bucket still comes from the Terraform-managed bucket for the selected environment
- the downloaded GeoJSON is then uploaded into `votewatch-national-map` using:
- partition key from slugified `features[].properties.PCON24NM`
- sort key from the execution `date`

Example execution input:

```json
{
  "constituenciesDownload": "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/Westminster_Parliamentary_Constituencies_July_2024_Boundaries_UK_BGC/FeatureServer/0/query?where=1%3D1&outFields=*&outSR=4326&f=geojson",
  "constituenciesOutput": "raw/constituencies/uk-westminster-parliamentary-constituencies-july-2024-bgc.geojson",
  "date": "2026-05-04"
}
```

If either field is missing, the workflow fails immediately with `InvalidExecutionInput`.

## API Gateway

Terraform creates an HTTP API for this workflow. The request body for `POST /constituencies` is passed directly to Step Functions as the execution input, so it uses the same JSON shape:

```json
{
  "constituenciesDownload": "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/Westminster_Parliamentary_Constituencies_July_2024_Boundaries_UK_BGC/FeatureServer/0/query?where=1%3D1&outFields=*&outSR=4326&f=geojson",
  "constituenciesOutput": "raw/constituencies/uk-westminster-parliamentary-constituencies-july-2024-bgc.geojson",
  "date": "2026-05-04"
}
```

After apply, Terraform outputs the base API endpoint and the full `constituencies_api_url`.

## Safe Deployment Checklist

Before every apply:

- confirm the AWS account with `aws sts get-caller-identity`
- confirm the AWS region you intend to target
- confirm the correct `-var-file`
- review the `terraform plan` output
- deploy to `test` before `production`
- verify planned resource names include the intended environment

If you mean test, the command should reference `environments/test.tfvars`. If it does not, stop and fix that first.

## What Terraform Creates

Terraform currently manages:

- one environment-specific Lambda function for download-to-S3
- one environment-specific Lambda function for merge-constituency-downloads
- one environment-specific Lambda function for upload-json-to-dynamo
- one environment-specific Step Functions state machine for invoking that Lambda
- one environment-specific IAM role and inline policy for each Lambda
- one environment-specific IAM role and inline policy for that Step Functions state machine
- one environment-specific DynamoDB table with:
  - partition key: `slug`
  - sort key: `type`
- one environment-specific national elections DynamoDB table with:
  - partition key: `constituencySlug`
  - sort key: `electionDate`
  - GSI `ElectionDateIndex`:
    - partition key: `electionDate`
    - sort key: `constituencySlug`
- one environment-specific MPs DynamoDB table with:
  - partition key: `mpSlug`
  - sort key: `periodStart`
  - GSI `ConstituencyIndex`:
    - partition key: `constituencySlug`
    - sort key: `periodStart`
- one environment-specific S3 bucket with:
  - server-side encryption
  - versioning
  - public access blocked

## Additional Reference

For the Terraform-specific file layout and packaging summary, see `infra/terraform/README.md`.
