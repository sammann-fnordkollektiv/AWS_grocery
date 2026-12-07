from aws_cdk import CfnOutput, Stack
from aws_cdk import aws_apigateway as apigateway
from aws_cdk import aws_lambda as _lambda
from constructs import Construct


class HelloCdkStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        function = _lambda.Function(
            self,
            "HelloFunction",
            runtime=_lambda.Runtime.PYTHON_3_13,
            handler="index.lambda_handler",
            code=_lambda.Code.from_inline(
                """
def lambda_handler(event, context):
    name = event.get("name", "World")
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "text/plain"},
        "body": f"Hello, {name}!",
    }
"""
            ),
        )

        api = apigateway.LambdaRestApi(
            self,
            "HelloApi",
            handler=function,
            proxy=False,
        )

        hello = api.root.add_resource("hello")
        hello.add_method("GET")

        CfnOutput(self, "HelloEndpoint", value=f"{api.url}hello")
