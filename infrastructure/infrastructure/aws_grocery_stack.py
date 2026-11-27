#!/usr/bin/env python3

"""
This stack deploys AWS_Grocery from scratch

* This is not for production.
* Comment '# Testing, delete on cdk destory' destroy respective entity on
  'cdk destroy'

* Learnings
    * a) nat_gateways=1 for loading Docker images but requires EIP. Instead
        removed subnet from vpc
    * b) parallel: ```
        git worktree add ../infrastructure-deploy feat-set-up-s3-bucket # current branch
        cd ../infrastructure-deploy
        _cdk_deploy
        # git worktree list
        # git worktree remove ../infrastructure-deploy
        ```
  * c) ...
"""

from aws_cdk import (
    CfnOutput,
    Duration,
    RemovalPolicy,
    # Duration,
    Stack,
)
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
from aws_cdk import (
    aws_rds as rds,
)
from aws_cdk import (
    # aws_sqs as sqs,
    aws_s3 as s3,
)
from aws_cdk import aws_secretsmanager as secretsmanager
from constructs import Construct
from dotenv import dotenv_values


class AWSGroceryStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        #######################################################################
        # 1. Create one VPC with two subnets: isolated_db, loadbalancing
        #######################################################################

        vpc = ec2.Vpc(
            self,
            "AWSGrocery_VPC",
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

        db_instance = rds.DatabaseInstance(
            self,
            "AWSGrocery_DB",
            engine=rds.DatabaseInstanceEngine.postgres(
                version=rds.PostgresEngineVersion.VER_16
            ),
            instance_type=ec2.InstanceType.of(
                ec2.InstanceClass.T3, ec2.InstanceSize.MICRO
            ),
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_ISOLATED
            ),
            credentials=rds.Credentials.from_generated_secret("grocery_user"),
            database_name="grocerymate_db",
            multi_az=False,
            removal_policy=RemovalPolicy.DESTROY,  # Testing, delete on cdk destory
            storage_encrypted=True,
        )

        #######################################################################
        # 3. In public subnet create EC Cluster
        #######################################################################

        cluster = ecs.Cluster(self, "EcsCluster", vpc=vpc)
        cluster.add_capacity(
            "AWSGrocery_AutoScalingGroupCapacity",
            instance_type=ec2.InstanceType("t3.micro"),
            min_capacity=1,
            max_capacity=3,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC),
            associate_public_ip_address=True,
        )

        #######################################################################
        # 4. In EC Cluster create grocery_app container with tasks and service
        #######################################################################

        task_definition = ecs.Ec2TaskDefinition(self, "AWSGrocery_TaskDefinition")

        #######################################################################
        # 5. Allow this script (boto3) to read secrets
        #######################################################################

        task_definition.add_to_task_role_policy(
            iam.PolicyStatement(
                actions=["secretsmanager:GetSecretValue"],
                resources=[
                    f"arn:aws:secretsmanager:{self.region}:{self.account}:secret:*"
                ],
            )
        )

        #######################################################################
        # 6. S3 Bucket
        #######################################################################

        bucket = s3.Bucket(
            self,
            "AWSGrocery_Bucket",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,  # private
            versioned=True,  # versioned
            encryption=s3.BucketEncryption.S3_MANAGED,
            removal_policy=RemovalPolicy.DESTROY,  # Testing, delete on cdk destory
            auto_delete_objects=True,  # Testing, delete on cdk destory
        )

        bucket.grant_read_write(task_definition.task_role)

        #######################################################################
        # 7. Define secrets and allow reading
        #######################################################################

        jwt_secret = secretsmanager.Secret.from_secret_partial_arn(
            self,
            "JwtSecret",
            f"arn:aws:secretsmanager:{self.region}:{self.account}:secret:aws-grocery-jwt-secret",
        )

        postgres_uri = secretsmanager.Secret.from_secret_partial_arn(
            self,
            "PostgresUriSecret",  # Eigene Construct-ID!
            f"arn:aws:secretsmanager:{self.region}:{self.account}:secret:aws-grocery-postgres-uri",
        )

        execution_role = task_definition.obtain_execution_role()
        jwt_secret.grant_read(execution_role)
        postgres_uri.grant_read(execution_role)

        #######################################################################
        # 8. The grocery_app container
        #######################################################################

        container = task_definition.add_container(
            "AWSGrocery_Web",
            image=ecs.ContainerImage.from_asset(
                directory="..", file="./backend/Dockerfile"
            ),
            memory_limit_mib=512,
            environment={
                **dict(dotenv_values("./.env")),  # ./infrastructure/.env
            },
            secrets={
                "DB_SECRET": ecs.Secret.from_secrets_manager(db_instance.secret),
                "POSTGRES_URI": ecs.Secret.from_secrets_manager(postgres_uri),
                "JWT_SECRET_KEY": ecs.Secret.from_secrets_manager(jwt_secret),
            },
            logging=ecs.LogDrivers.aws_logs(stream_prefix="AWSGrocery"),
        )
        container.add_port_mappings(
            ecs.PortMapping(container_port=5000, protocol=ecs.Protocol.TCP)
        )

        #######################################################################
        # 9. The service overlooking start, re-start and monitoring
        #######################################################################

        ecs_service = ecs.Ec2Service(
            self,
            "AWSGrocery_AppEcsService",
            cluster=cluster,
            task_definition=task_definition,
            circuit_breaker=ecs.DeploymentCircuitBreaker(rollback=True),
            desired_count=1,
            min_healthy_percent=0,
        )

        #######################################################################
        # 10. Add autoscaling
        #######################################################################

        scaling = ecs_service.auto_scale_task_count(
            min_capacity=1,  # TODO make variable and use with min_ above
            max_capacity=3,  # TODO See above
        )

        scaling.scale_on_cpu_utilization(
            "CpuScaling",
            target_utilization_percent=70,  # TODO parametrize?
            scale_in_cooldown=Duration.seconds(60),
            scale_out_cooldown=Duration.seconds(60),
        )

        scaling.scale_on_memory_utilization(
            "MemoryScaling",
            target_utilization_percent=75,  # TODO parametrize?
            scale_in_cooldown=Duration.seconds(60),
            scale_out_cooldown=Duration.seconds(60),
        )

        #######################################################################
        # 11. Connect RDS to ECS and cluster
        #######################################################################

        db_instance.connections.allow_default_port_from(ecs_service)
        db_instance.connections.allow_default_port_from(cluster)

        #######################################################################
        # 12. Create loadbalancer
        #######################################################################

        alb = elbv2.ApplicationLoadBalancer(
            self,
            "AWSGrocery_ALB",
            vpc=vpc,
            internet_facing=True,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC),
        )

        listener = alb.add_listener("HttpListener", port=80, open=True)

        #######################################################################
        # 13. Register ECS service at loadbalancer
        #######################################################################

        listener.add_targets(
            "AWSGrocery_EcsTargets",
            port=5000,
            protocol=elbv2.ApplicationProtocol.HTTP,
            targets=[ecs_service],
            health_check=elbv2.HealthCheck(path="/", interval=Duration.seconds(30)),
        )

        #######################################################################
        # 14. Create some output
        #######################################################################

        CfnOutput(
            self,
            "LoadBalancerDNS",
            value=alb.load_balancer_dns_name,
            description="Public URL of load balancer",
        )
