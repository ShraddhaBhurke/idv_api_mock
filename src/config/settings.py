"""
Application settings and configuration.
Loads environment variables and defines constants.
"""
import os
import logging
from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # AWS Configuration
    aws_region: str = Field(
        default="us-east-1",
        description="AWS region for DynamoDB"
    )
    
    # DynamoDB Tables
    customers_table_name: str = Field(
        ...,
        description="DynamoDB customers table name"
    )
    accounts_table_name: str = Field(
        ...,
        description="DynamoDB accounts table name"
    )
    otp_config_table_name: str = Field(
        ...,
        description="DynamoDB OTP configuration table name"
    )
    # SES Configuration
    ses_sender_email: str = Field(
        default="",
        description="Verified SES sender email address"
    )
    
    # Application Settings
    port: int = Field(default=8000, description="Application port")
    log_level: str = Field(default="INFO", description="Logging level")
    
    # Business Logic Constants
    cooling_period_days: int = Field(
        default=15,
        description="Number of days before a transaction can be disputed"
    )
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        extra = "allow"


# Initialize settings
settings = Settings()

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
