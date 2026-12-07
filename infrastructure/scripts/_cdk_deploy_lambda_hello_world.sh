#!/usr/bin/env bash
set -euo pipefail

source "../scripts/common.sh"

OUTPUTS_FILE="../env/outputs.json"
README_FILE="../README.md"
STACK_NAME="HelloStack"

cdk deploy "$STACK_NAME" --outputs-file "$OUTPUTS_FILE"

ENDPOINT=$(python3 -c \
  'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["HelloEndpoint"])' \
  "$OUTPUTS_FILE" "$STACK_NAME")

sed -i.bak -E \
  "/My Hello World Endpoint/s|https?://[^)]*|${ENDPOINT}|g" \
  "$README_FILE"