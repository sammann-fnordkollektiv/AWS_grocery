#!/usr/bin/env bash
set -euo pipefail

source "../scripts/common.sh"

OUTPUTS_FILE="../env/outputs.json"
README_FILE="../README.md"
STACK_NAME="AWSGroceryStack"
FLAGS=("$@")

cdk deploy \
  --require-approval never \
  --outputs-file "$OUTPUTS_FILE" \
  --progress events \
  --concurrency 3 \
  "${FLAGS[@]}" \
  "$STACK_NAME" \
&& nice "Deployment was successful. Outputs written to ${OUTPUTS_FILE}" \
&& NEW_DNS=$(python3 -c \
  'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["LoadBalancerDNS"])' \
  "$OUTPUTS_FILE" "$STACK_NAME") \
&& sed -i.bak -E \
  "s|http://[a-zA-Z0-9.-]+\.elb\.amazonaws\.com|http://${NEW_DNS}|g" \
  "$README_FILE" \
&& rm -f "${README_FILE}.bak" \
&& nice "README.md updated with http://${NEW_DNS}"
