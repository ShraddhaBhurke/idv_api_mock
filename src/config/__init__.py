"""Configuration package."""
from src.config.settings import settings
from src.config.database import (
    CUSTOMERS_TABLE,
    ACCOUNTS_TABLE,
    OTP_CONFIG_TABLE,
    SES_CLIENT,
    # TRANSACTIONS_TABLE,
    # DISPUTES_TABLE,
)

__all__ = [
    "settings",
    "CUSTOMERS_TABLE",
    "ACCOUNTS_TABLE",
    "OTP_CONFIG_TABLE",
    "SES_CLIENT",
    # "TRANSACTIONS_TABLE",
    # "DISPUTES_TABLE",
]
