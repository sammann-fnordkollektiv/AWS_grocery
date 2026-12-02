#!/bin/bash

source "../scripts/common.sh"

OUTPUTS_FILE="../env/outputs.json"
README_FILE="../README.md"
FLAGS="${1}"

cdk deploy \
  --require-approval never \
  --outputs-file "${OUTPUTS_FILE}" \
  --progress events \
  --concurrency 3 \
  "${1}" \
&& nice "Deployment was successful. Outputs written to ${OUTPUTS_FILE}" \
&& NEW_DNS=$(python3 -c "import json; print(json.load(open('${OUTPUTS_FILE}'))['AWSGroceryStack']['LoadBalancerDNS'])") \
&& sed -i.bak -E "s|http://[a-zA-Z0-9.-]+\.elb\.amazonaws\.com|http://${NEW_DNS}|g" "${README_FILE}" \
&& rm -f "${README_FILE}.bak" \
&& nice "README.md updated with http://${NEW_DNS}"

# cdk deploy --require-approval never --no-rollback
# yes | cdk deploy --require-approval never

