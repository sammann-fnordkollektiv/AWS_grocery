#!/bin/bash

OUTPUTS_FILE="env/outputs.json"

cdk deploy \
--require-approval never \
--outputs-file "${OUTPUTS_FILE}" \
-- progress events \
&& nice "Deployment was successful. Outputs written to ${OUTPUTS_FILE}"

# cdk deploy --require-approval never --no-rollback
# yes | cdk deploy --require-approval never
