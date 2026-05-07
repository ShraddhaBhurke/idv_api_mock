"""
Pydantic request models for API endpoints.
"""
from pydantic import BaseModel, Field


# class VerifyCardRequest(BaseModel):
#     """Request model for card verification."""
    
#     last4Digits: str = Field(
#         ...,
#         min_length=4,
#         max_length=4,
#         description="Last 4 digits of the card number"
#     )
    
#     class Config:
#         json_schema_extra = {
#             "example": {
#                 "last4Digits": "1234"
#             }
#         }


class GetCustomerByCardRequest(BaseModel):
    """Request model for fetching customer by card last 8 digits or sort code + account number."""

    card_number: str = Field(
        default=None,
        description="8-digit card number to search in accounts table"
    )
    sort_code: str = Field(
        default=None,
        description="Sort code for UK bank accounts (format: XX-XX-XX or XXXXXX)"
    )
    account_number: str = Field(
        default=None,
        description="Account number (numeric)"
    )

    class Config:
        json_schema_extra = {
            "example_by_card": {
                "card_number": "30674568"
            },
            "example_by_acc_no": {
                "sort_code": "40-22-11",
                "account_number": "77724400"
            }
        }


class VerifyDOBAndMMNRequest(BaseModel):
    """Request model for verifying customer by date of birth and mother's maiden name."""

    date_of_birth: str = Field(
        ...,
        description="Customer's date of birth (format: YYYY-MM-DD)"
    )
    mmn: str = Field(
        ...,
        description="Mother's Maiden Name"
    )
    customer_id: str = Field(
        default=None,
        description="Customer ID for lookup"
    )
    phone_number: str = Field(
        default=None,
        description="Phone number for lookup"
    )

    class Config:
        json_schema_extra = {
            "example_by_id": {
                "date_of_birth": "2003-11-08",
                "mmn": "Williams",
                "customer_id": "CUST-003"
            },
            "example_by_phone": {
                "date_of_birth": "2003-11-08",
                "mmn": "Williams",
                "phone_number": "07911555002"
            }
        }

class SendOTPByCustomerRequest(BaseModel):
    """Request model for sending OTP to a customer by their customer ID."""

    customer_id: str = Field(
        ...,
        description="Customer ID (format: CUST-XXX or cust-xxx)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "customer_id": "CUST-001"
            }
        }


class VerifyOTPByCustomerRequest(BaseModel):
    """Request model for verifying OTP by customer ID."""

    customer_id: str = Field(
        ...,
        description="Customer ID (format: CUST-XXX or cust-xxx)"
    )
    otp: str = Field(
        ...,
        min_length=6,
        max_length=6,
        description="6-digit OTP code"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "customer_id": "CUST-001",
                "otp": "123456"
            }
        }