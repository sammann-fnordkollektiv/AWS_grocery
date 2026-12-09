#!/usr/bin/env bash
set -euo pipefail

source "../scripts/common.sh"

OUTPUTS_FILE="../env/outputs.json"
README_FILE="../README.md"
STACK_NAME="AWSGroceryStack"
FLAGS=("$@")

if ! cdk deploy \
  --require-approval never \
  --outputs-file "${OUTPUTS_FILE}" \
  --progress events \
  --concurrency 3 \
  "${FLAGS[@]}" \
  "$STACK_NAME"; then

  LOG_GROUP=$(aws logs describe-log-groups \
    --log-group-name-prefix /aws/lambda/AWSGroceryStack \
    --region eu-central-1 \
    --query "logGroups[?contains(logGroupName, 'LambdaStatFunction')].logGroupName |" \
    --output text)

  if [[ -n "$LOG_GROUP" ]]; then
    aws logs tail "$LOG_GROUP" \
      --region eu-central-1 \
      --since 10m \
      --format short
  fi

  fail "Deployment failed."
fi

nice "Deployment was successful. Outputs written to ${OUTPUTS_FILE}"


echo ""

if NEW_DNS=$(python3 -c \
  'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["AWSGroceryLoadBalancerDNS"])' \
  "$OUTPUTS_FILE" "$STACK_NAME") && [[ -n "$NEW_DNS" ]]; then

  CLEAN_DNS="${NEW_DNS#http://}"

  if sed -i -E \
    "s|http://[a-zA-Z0-9.-]+\.elb\.amazonaws\.com|http://${CLEAN_DNS}|g" \
    "$README_FILE"; then
    nice "README.md updated with http://${CLEAN_DNS}"
  else
    fail "Updating README.md (sed failed)"
  fi

else
  fail "Updating README.md (could not read AWSGroceryLoadBalancerDNS from ${OUTPUTS_FILE})"
fi

echo ""

if API_URL=$(python3 -c \
  'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["StatsApiUrl"])' \
  "${OUTPUTS_FILE}" "${STACK_NAME}") && [[ -n "$API_URL" ]]; then

  info "Test: curl --fail-with-body --show-error ${API_URL}"

  if curl --fail-with-body --show-error "$API_URL"; then
    echo ""
    nice "API is reachable."
  else
    echo ""
    warn "Fetching recent Lambda logs..."
    LOG_GROUP=$(aws logs describe-log-groups \
      --log-group-name-prefix /aws/lambda/AWSGroceryStack \
      --region eu-central-1 \
      --query "logGroups[?contains(logGroupName, 'LambdaStatFunction')].logGroupName |" \
      --output text)

    if [[ -n "$LOG_GROUP" ]]; then
      aws logs tail "$LOG_GROUP" --region eu-central-1 --since 5m --format short
    fi

    fail "API is unreachable!"
  fi

else
  fail "Could not read StatsApiUrl from ${OUTPUTS_FILE}!"
fi

