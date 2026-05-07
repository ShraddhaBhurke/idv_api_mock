"""
DynamoDB database configuration and table initialization.
"""
import boto3
import logging
from src.config.settings import settings

logger = logging.getLogger(__name__)

try:
    # Initialize DynamoDB resource
    _dynamodb = boto3.resource("dynamodb", region_name=settings.aws_region)
    
    # Initialize table references
    CUSTOMERS_TABLE = _dynamodb.Table(settings.customers_table_name)
    ACCOUNTS_TABLE = _dynamodb.Table(settings.accounts_table_name)
    OTP_CONFIG_TABLE = _dynamodb.Table(settings.otp_config_table_name)
    # TRANSACTIONS_TABLE = _dynamodb.Table(settings.transactions_table_name)
    # DISPUTES_TABLE = _dynamodb.Table(settings.disputes_table_name)

    # Initialize SES client
    SES_CLIENT = boto3.client("ses", region_name=settings.aws_region)
    
    logger.info("DynamoDB tables initialized successfully")
    
except Exception as e:
    logger.error(f"Failed to initialize DynamoDB tables: {e}")
    raise
