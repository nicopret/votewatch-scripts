resource "aws_dynamodb_table" "maps" {
  name         = local.dynamodb_table_name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "slug"
  range_key    = "type"

  attribute {
    name = "slug"
    type = "S"
  }

  attribute {
    name = "type"
    type = "S"
  }
}

resource "aws_dynamodb_table" "national_elections" {
  name         = local.national_elections_table_name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "constituencySlug"
  range_key    = "electionDate"

  attribute {
    name = "constituencySlug"
    type = "S"
  }

  attribute {
    name = "electionDate"
    type = "S"
  }

  global_secondary_index {
    name            = "ElectionDateIndex"
    hash_key        = "electionDate"
    range_key       = "constituencySlug"
    projection_type = "ALL"
  }
}

resource "aws_dynamodb_table" "national_map" {
  name         = local.national_map_table_name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "constituencySlug"
  range_key    = "date"

  attribute {
    name = "constituencySlug"
    type = "S"
  }

  attribute {
    name = "date"
    type = "S"
  }
}

resource "aws_dynamodb_table" "mps" {
  name         = local.mps_table_name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "mpSlug"
  range_key    = "periodStart"

  attribute {
    name = "mpSlug"
    type = "S"
  }

  attribute {
    name = "periodStart"
    type = "S"
  }

  attribute {
    name = "constituencySlug"
    type = "S"
  }

  global_secondary_index {
    name            = "ConstituencyIndex"
    hash_key        = "constituencySlug"
    range_key       = "periodStart"
    projection_type = "ALL"
  }
}
