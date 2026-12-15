#!/usr/bin/env python3

"""
This stack deploys AWS_Grocery from scratch

* This is not for production.
* Comment '# Testing, delete on cdk destory' destroy respective entity on
  'cdk destroy'
"""

from aws_cdk.aws_autoscaling import AutoScalingGroup

from aws_cdk.aws_ecs import AsgCapacityProvider

from aws_cdk import (
    CfnOutput,
    Duration,
    RemovalPolicy,
    SecretValue,
    Stack,
    Tags,
)
from aws_cdk import aws_apigateway as apigateway
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import (
    aws_ec2 as ec2,
)
from aws_cdk import (
    aws_ecs as ecs,
)
from aws_cdk import (
    aws_elasticloadbalancingv2 as elbv2,
)
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import (
    aws_rds as rds,
)
from aws_cdk import (
    # aws_sqs as sqs,
    aws_s3 as s3,
)
from aws_cdk import aws_secretsmanager as secretsmanager
from aws_cdk import custom_resources as cr
from aws_cdk.aws_apigateway import Resource, RestApi
from aws_cdk.aws_cloudfront import Distribution
from aws_cdk.aws_ec2 import Vpc
from aws_cdk.aws_ecs import (
    Cluster,
    ContainerDefinition,
    Ec2Service,
    Ec2TaskDefinition,
    ScalableTaskCount,
)
from aws_cdk.aws_elasticloadbalancingv2 import (
    ApplicationListener,
    ApplicationLoadBalancer,
)
from aws_cdk.aws_iam import Role
from aws_cdk.aws_lambda import Function
from aws_cdk.aws_rds import DatabaseInstance
from aws_cdk.aws_s3 import Bucket
from aws_cdk.aws_secretsmanager import ISecret, Secret
from constructs import Construct
from aws_cdk import aws_autoscaling as autoscaling


class AWSGroceryStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, id=construct_id, **kwargs)

        #######################################################################
        # 1. Create one VPC with two subnets: isolated_db, loadbalancing
        #######################################################################

        vpc: Vpc = ec2.Vpc(
            scope=self,
            id="AWSGrocery_VPC",
            max_azs=2,
            nat_gateways=0,  # a)
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="IsolatedDB",
                    subnet_type=ec2.SubnetType.PRIVATE_ISOLATED,
                    cidr_mask=24,
                ),
                ec2.SubnetConfiguration(
                    name="Loadbalancing",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24,
                ),
            ],
        )

        #######################################################################
        # 2. In isolated_db subnet create RDS Datenbank
        #######################################################################

        db_instance: DatabaseInstance = rds.DatabaseInstance(
            scope=self,
            id="AWSGrocery_DB",
            engine=rds.DatabaseInstanceEngine.postgres(
                version=rds.PostgresEngineVersion.VER_16
            ),
            instance_type=ec2.InstanceType.of(
                instance_class=ec2.InstanceClass.T3,
                instance_size=ec2.InstanceSize.MICRO,
            ),
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_ISOLATED
            ),
            credentials=rds.Credentials.from_generated_secret(
                username="grocery_user",
                exclude_characters='/@" :?#[]',
            ),
            database_name="grocerymate_db",
            multi_az=False,
            removal_policy=RemovalPolicy.DESTROY,  # Testing, delete on cdk destory
            storage_encrypted=True,
            backup_retention=Duration.days(amount=0),
        )

        db_instance.node.default_child.add_property_override(
            "SkipFinalSnapshot", True
        )  # Destroy false

        #######################################################################
        # 3. In public subnet create EC Cluster
        #######################################################################

        cluster: Cluster = ecs.Cluster(scope=self, id="EcsCluster", vpc=vpc)

        asg: AutoScalingGroup = autoscaling.AutoScalingGroup(
            scope=self,
            id="AWSGrocery_ASG",
            vpc=vpc,
            instance_type=ec2.InstanceType("t3.micro"),
            machine_image=ecs.EcsOptimizedImage.amazon_linux2023(),
            min_capacity=1,
            max_capacity=3,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC),
            associate_public_ip_address=True,
        )

        capacity_provider: AsgCapacityProvider = ecs.AsgCapacityProvider(
            scope=self,
            id="AWSGrocery_CapacityProvider",
            auto_scaling_group=asg,
            enable_managed_draining=False,
        )

        cluster.add_asg_capacity_provider(capacity_provider)

        #######################################################################
        # 4. In EC Cluster create grocery_app container with tasks and service
        #######################################################################

        task_definition: Ec2TaskDefinition = ecs.Ec2TaskDefinition(
            scope=self, id="AWSGrocery_TaskDefinition"
        )

        #######################################################################
        # 5. S3 Bucket
        #######################################################################

        bucket: Bucket = s3.Bucket(
            scope=self,
            id="AWSGrocery_Bucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,  # private
            versioned=False,  # do not version, then rollback works
            encryption=s3.BucketEncryption.S3_MANAGED,
            removal_policy=RemovalPolicy.DESTROY,  # Testing, delete on cdk destroy
            auto_delete_objects=True,  # Testing, delete on cdk destory
        )

        Tags.of(scope=bucket).add(key="Name", value="grocerymate-avatars")
        Tags.of(scope=bucket).add(key="Environment", value="Dev")

        #######################################################################
        # 6. Define secrets and allow reading
        #
        # jwt_secret because user login token. Not parameter.
        #
        #######################################################################

        jwt_secret_secret_name: str = "aws-grocery-jwt-secret"

        jwt_secret: ISecret = secretsmanager.Secret.from_secret_name_v2(
            scope=self,
            id="JwtSecret",
            secret_name=jwt_secret_secret_name,
        )

        postgres_uri_secret = secretsmanager.Secret(
            scope=self,
            id="AWSGrocery_PostgresUriSecret",
            secret_string_value=SecretValue.unsafe_plain_text(
                secret=f"postgresql://grocery_user:"
                f"{db_instance.secret.secret_value_from_json('password').to_string()}"
                f"@{db_instance.db_instance_endpoint_address}:"
                f"{db_instance.db_instance_endpoint_port}/grocerymate_db"
            ),
        )

        task_definition.add_to_task_role_policy(  # for run_more_securely.py
            statement=iam.PolicyStatement(
                actions=["secretsmanager:GetSecretValue"],
                resources=[
                    f"arn:aws:secretsmanager:{self.region}:{self.account}:secret:*"
                ],
            )
        )

        task_definition.add_to_execution_role_policy(
            statement=iam.PolicyStatement(
                actions=["secretsmanager:GetSecretValue"],
                resources=[
                    f"arn:aws:secretsmanager:{self.region}:{self.account}:secret:*"
                ],
            )
        )

        #######################################################################
        # 7. The grocery_app container
        #######################################################################

        container: ContainerDefinition = task_definition.add_container(
            id="AWSGrocery_Web",
            image=ecs.ContainerImage.from_asset(
                directory="..", file="./backend/Dockerfile"
            ),
            memory_limit_mib=385,
            environment={
                "DEPLOYMENT_ENV": "development",
                "AWS_DEFAULT_REGION": self.region,
                "SECRET_ID_JWT_SECRET_KEY": jwt_secret_secret_name,
                "S3_BUCKET_NAME": bucket.bucket_name,
                "S3_REGION": self.region,
                "USE_S3_STORAGE": "true",
                "DB_NAME": "grocerymate_db",
            },
            secrets={
                "DB_SECRET": ecs.Secret.from_secrets_manager(db_instance.secret),
                "POSTGRES_URI": ecs.Secret.from_secrets_manager(
                    secret=postgres_uri_secret
                ),
                "JWT_SECRET_KEY": ecs.Secret.from_secrets_manager(secret=jwt_secret),
            },
            logging=ecs.LogDrivers.aws_logs(stream_prefix="AWSGrocery"),
        )
        container.add_port_mappings(
            ecs.PortMapping(container_port=5000, protocol=ecs.Protocol.TCP)
        )

        #######################################################################
        # 8. The service overlooking start, re-start and monitoring
        #######################################################################

        ecs_service: Ec2Service = ecs.Ec2Service(
            scope=self,
            id="AWSGrocery_AppEcsService",
            cluster=cluster,
            task_definition=task_definition,
            circuit_breaker=ecs.DeploymentCircuitBreaker(rollback=True),
            desired_count=1,
            min_healthy_percent=0,
        )

        ecs_service.node.add_dependency(db_instance)  # cluster waits
        ecs_service.node.add_dependency(postgres_uri_secret)  # cluster waits

        #######################################################################
        # 9. Add autoscaling
        #######################################################################

        scaling: ScalableTaskCount = ecs_service.auto_scale_task_count(
            min_capacity=1,  # TODO make variable and use with min_ above
            max_capacity=3,  # TODO See above
        )

        scaling.scale_on_cpu_utilization(
            id="AWSGrocery_CpuScaling",
            target_utilization_percent=70,  # TODO parametrize?
            scale_in_cooldown=Duration.seconds(60),
            scale_out_cooldown=Duration.seconds(60),
        )

        scaling.scale_on_memory_utilization(
            id="AWSGrocery_MemoryScaling",
            target_utilization_percent=75,  # TODO parametrize?
            scale_in_cooldown=Duration.seconds(amount=60),
            scale_out_cooldown=Duration.seconds(amount=60),
        )

        #######################################################################
        # 10. Connect RDS to ECS and cluster
        #######################################################################

        db_instance.connections.allow_default_port_from(other=cluster)

        #######################################################################
        # 11. Create loadbalancer
        #######################################################################

        alb: ApplicationLoadBalancer = elbv2.ApplicationLoadBalancer(
            scope=self,
            id="AWSGrocery_ALB",
            vpc=vpc,
            internet_facing=True,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC),
        )

        listener: ApplicationListener = alb.add_listener(
            id="HttpListener", port=80, open=True
        )

        #######################################################################
        # 12. Register ECS service at loadbalancer
        #######################################################################

        listener.add_targets(
            id="AWSGrocery_EcsTargets",
            port=5000,
            protocol=elbv2.ApplicationProtocol.HTTP,
            targets=[ecs_service],
            deregistration_delay=Duration.seconds(10),
            health_check=elbv2.HealthCheck(
                path="/",
                interval=Duration.seconds(30),
                timeout=Duration.seconds(10),
                healthy_threshold_count=2,
                unhealthy_threshold_count=5,
            ),
        )

        #######################################################################
        # 13. Add CloudFront for HTTPS
        #######################################################################

        distribution: Distribution = cloudfront.Distribution(
            scope=self,
            id="AWSGrocery_CloudFront",
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.LoadBalancerV2Origin(
                    load_balancer=alb,
                    protocol_policy=cloudfront.OriginProtocolPolicy.HTTP_ONLY,
                ),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                allowed_methods=cloudfront.AllowedMethods.ALLOW_ALL,
                cache_policy=cloudfront.CachePolicy.CACHING_DISABLED,
                origin_request_policy=(
                    cloudfront.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER
                ),
            ),
        )

        CfnOutput(
            scope=self,
            id="AWSGrocery_CloudFrontURL",
            value=f"https://{distribution.distribution_domain_name}",
            description="HTTPS URL of the grocery app",
        )

        #######################################################################
        # 14. Create some output
        #######################################################################

        CfnOutput(
            scope=self,
            id="AWSGrocery_LoadBalancerDNS",
            value=f"http://{alb.load_balancer_dns_name}",
            description="Clickable public URL of load balancer",
        )

        #######################################################################
        # 15. Configure S3 bucket
        #######################################################################

        folder_key = "avatars/"

        cr.AwsCustomResource(
            scope=self,
            id="AWSGrocery_S3AvatarFolder",
            on_create=cr.AwsSdkCall(
                service="S3",
                action="putObject",
                parameters={
                    "Bucket": bucket.bucket_name,
                    "Key": folder_key,
                },
                physical_resource_id=cr.PhysicalResourceId.of(
                    id=f"{bucket.bucket_name}/{folder_key}"
                ),
            ),
            on_delete=cr.AwsSdkCall(
                service="S3",
                action="deleteObject",
                parameters={
                    "Bucket": bucket.bucket_name,
                    "Key": folder_key,
                },
            ),
            policy=cr.AwsCustomResourcePolicy.from_sdk_calls(
                resources=[bucket.arn_for_objects(key_pattern=folder_key)]
            ),
        )

        #######################################################################
        # 16. Set IAM role for ec2 on bucket
        #######################################################################

        bucket.grant_read_write(identity=task_definition.task_role)

        #######################################################################
        # 17. Add lambda for statistics
        #######################################################################

        execution_role: Role = iam.Role(
            scope=self,
            id="AWSGrocery_LambdaStatFunctionExecutionRole",
            assumed_by=iam.ServicePrincipal(service="lambda.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    managed_policy_name="service-role/AWSLambdaBasicExecutionRole"
                ),
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    managed_policy_name="service-role/AWSLambdaVPCAccessExecutionRole"
                ),
            ],
        )

        stats_lambda: Function = lambda_.Function(
            scope=self,
            id="AWSGrocery_LambdaStatFunction",
            runtime=lambda_.Runtime.PYTHON_3_11,
            timeout=Duration.seconds(amount=15),
            handler="lambda_functions.lambda_handler",
            code=lambda_.Code.from_asset(path="lambda_src"),
            role=execution_role,
            vpc=vpc,
            # NOTE: unsafe_unwrap()? Passing the plaintext URI via environment
            # variable is an intentional cost-saving trade-off for this
            # learning setup. Since the VPC has nat_gateways=0, fetching the
            # secret at runtime would require a paid Secrets Manager VPC
            # Interface Endpoint (~$7/month). In production: Add the VPC
            # endpoint and fetch the secret via boto3.
            environment={
                "POSTGRES_URI": postgres_uri_secret.secret_value.unsafe_unwrap(),
            },
        )

        postgres_uri_secret.grant_read(grantee=stats_lambda)

        db_instance.connections.allow_default_port_from(
            other=stats_lambda, description="Allow Lambda to connect to Postgres"
        )

        stats_api: RestApi = apigateway.RestApi(
            scope=self,
            id="AWSGrocery_StatsApi",
            rest_api_name="grocerymate-stats-api",
            deploy_options=apigateway.StageOptions(
                stage_name="dev",  # FIXME make variable
            ),
        )

        stats_resource: Resource = stats_api.root.add_resource(path_part="stats")

        stats_resource.add_method(
            http_method="GET",
            integration=apigateway.LambdaIntegration(
                handler=stats_lambda,
                proxy=True,
            ),
        )

        lambda_.CfnPermission(
            scope=self,
            id="AWSGrocery_LambdaInvokeFunctionPersmission",
            action="lambda:InvokeFunction",
            function_name=stats_lambda.function_arn,
            principal="apigateway.amazonaws.com",
            source_arn=stats_api.arn_for_execute_api(
                method="GET",
                path="/stats",
                stage="dev",  # FIXME make variable
            ),
        )

        CfnOutput(
            scope=self,
            id="StatsApiUrl",
            value=f"{stats_api.url}stats",
            description="URL for GET /stats",
        )

        for node in stats_api.node.find_all():
            if isinstance(node, CfnOutput):
                node.node.scope.node.try_remove_child(child_name=node.node.id)
