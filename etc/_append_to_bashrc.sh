#!/usr/bin/env bash

cat << 'EOF' >> ~/.bashrc

# AWS CDK Aliase
alias cdks='cdk synth'
alias cdkd='cdk diff'
alias cdkdep='cdk deploy'
alias cdkdepa='cdk deploy --all --require-approval never'
alias cdkdes='cdk destroy'
alias cdkls='cdk list'
alias cdkw='cdk watch'

# Untested: Switch profiles
awsp() {
  if [ -z "$1" ]; then
    echo "Current AWS_PROFILE: ${AWS_PROFILE:-default}"
  else
    export AWS_PROFILE="$1"
    echo "AWS_PROFILE switched to: $AWS_PROFILE"
  fi
}
EOF
source ~/.bashrc
