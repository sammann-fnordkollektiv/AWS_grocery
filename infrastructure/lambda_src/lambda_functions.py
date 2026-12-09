import json
import os
from datetime import UTC, datetime

import boto3
import psycopg2

HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
}

secrets_client = boto3.client("secretsmanager")


def get_postgres_uri():
    result = secrets_client.get_secret_value(SecretId=os.environ["POSTGRES_SECRET_ARN"])
    return result["SecretString"]


def response(status_code, payload):
    return {
        "statusCode": status_code,
        "headers": HEADERS,
        "body": json.dumps(payload, default=str),
    }


def lambda_handler(event, context):
    connection = None

    try:
        connection = psycopg2.connect(
            get_postgres_uri(),
            connect_timeout=5,
            sslmode="require",
        )

        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM users")
            registered_users = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM basket_items")
            basket_items = cursor.fetchone()[0]

        return response(
            200,
            {
                "registeredUsers": registered_users,
                "basket_items": basket_items,
                "databaseStatus": "connected",
                "timestamp": datetime.now(UTC).isoformat(),
            },
        )

    except Exception:
        return response(
            500,
            {
                "error": "Statistics could not be called.",
                "databaseStatus": "unavailable",
                "timestamp": datetime.now(UTC).isoformat(),
            },
        )

    finally:
        if connection is not None:
            connection.close()
