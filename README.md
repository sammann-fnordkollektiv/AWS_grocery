# sammann-fnordkollektiv/AWS_Grocery

# Overview

* [Have a look at AWS Grocery](AWSGro-AWSGr-p5js7m0pubza-1912199709.eu-central-1.elb.amazonaws.com/store)
* [My Hello World Endpoint](https://rek77u56af.execute-api.eu-central-1.amazonaws.com/prod/hello)
* [Check the respective GitHub.com repository](https://github.com/sammann-fnordkollektiv/AWS_grocery)(Screenshots in `./tests/`):
* Exercises:
  * [x] "... All those moments (before versioning) will be lost in time, like [tears in the rain](https://www.youtube.com/watch?v=HU7Ga7qTLDU)..."
  * [x] [Move all to AWS](https://academy.masterschool.com/ns/books/published/swe/Cloud/SettingUpInfrastructureWithTerraformOrAWSCDK_de/5-DeployInfrastructure.html)
    * https://github.com/manuelputzu/Terraform-demo?tab=readme-ov-file
    * https://github.com/Mazdaratti/AWS_grocery_v2/blob/main/infrastructure/modules/alb/main.tf
  * [ ] [Move avatars to S3](https://academy.masterschool.com/ns/books/published/swe/Cloud/IntegratingS3WithEC2HostedApplication_de/1-OverviewAndTask.html)
  * ...
* [x] Leave fork network to [trigger heatmap](https://docs.github.com/en/account-and-profile/reference/profile-contributions-reference).
* [x] Reference to original repository: https://github.com/AlejandroRomanIbanez/AWS_grocery
* [x] Set default branch to `main`
* [x] Link to original [README.md](./README.orginal.md)
* [x] Setup personal development environment
	* [x] [Codium](https://vscodium.com/)
	* [x] [direnv](https://direnv.net/docs/installation.html)
	* [x] [AWS Login](https://github.com/sammann-fnordkollektiv/AWS_grocery/blob/main/.envrc)
  * [x] Automate backups
    * [x] rsync
    * [x] restic
  * [x] Refactor to common.sh
* [x] Do exercises. (see above and screenshots of succes in `./tests`)
* [x] Inform tutors, that commits to forks are not counted by heatmap

## TODOS

* [ ] Extend run-more-securely.py to run on AWS _and_ locally. -> compose.yaml

## Learnings

* Docker
  * Look at files in docker `docker run --rm --entrypoint sh "$DOCKER_TAG" -c 'find /app -maxdepth 3 -type f'`
  * `docker build --file backend/Dockerfile --tag "${DOCKER_TAG}" . && docker run --rm --env-file backend/.env "${DOCKER_TAG}"`
