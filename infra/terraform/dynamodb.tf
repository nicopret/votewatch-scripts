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
