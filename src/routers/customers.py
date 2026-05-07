"""
Customer-related API endpoints.
"""
import logging
import random
import string
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from src.config import CUSTOMERS_TABLE, ACCOUNTS_TABLE, OTP_CONFIG_TABLE, SES_CLIENT
from src.config.settings import settings
from src.models import GetCustomerByCardRequest, VerifyDOBAndMMNRequest, SendOTPByCustomerRequest, VerifyOTPByCustomerRequest
from src.utils import native, get_personalization

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/phone/{phone_number}")
def get_customer_by_phone(phone_number: str):
    """
    Get customer information by phone number.
    
    Args:
        phone_number: Customer's phone number
        
    Returns:
        Customer details with personalization settings
        
    Raises:
        HTTPException: If customer not found or DynamoDB error
    """
    logger.info(f"get_customer_by_phone phone={phone_number!r}")

    try:
        result = CUSTOMERS_TABLE.query(
            IndexName="PhoneIndex",
            KeyConditionExpression=Key("phoneNumber").eq(phone_number),
        )
    except ClientError as e:
        error_code = e.response['Error']['Code']
        error_msg = e.response['Error']['Message']
        
        if error_code == 'ResourceNotFoundException':
            logger.error(f"DynamoDB table or index not found: {error_msg}")
            raise HTTPException(
                status_code=500,
                detail={
                    "error": "Database configuration error",
                    "message": "Customer table or PhoneIndex not found. Please check DynamoDB configuration.",
                    "hint": "Verify CUSTOMERS_TABLE_NAME in .env matches your actual DynamoDB table name"
                }
            )
        else:
            logger.error(f"DynamoDB error: {error_code} - {error_msg}")
            raise HTTPException(status_code=500, detail=f"Database error: {error_msg}")

    if not result.get("Items"):
        raise HTTPException(
            status_code=404,
            detail="Customer not found for the given phone number"
        )

    customer = native(result["Items"][0])
    personalization = get_personalization(customer.get("dateOfBirth"))

    return {"customer": customer, "personalization": personalization}


@router.post("/verification")
def verify_dob_and_mmn(body: VerifyDOBAndMMNRequest):
    """
    Verify customer's date of birth and mother's maiden name.

    Args:
        body: Request body containing:
            - date_of_birth: Customer's DOB (format: YYYY-MM-DD)
            - mmn: Mother's Maiden Name
            - customer_id OR phone_number: Identifier to fetch customer

    Returns:
        Verification result with customer details if match found

    Raises:
        HTTPException: If validation fails, customer not found, or data doesn't match
    """
    logger.info(f"verify_dob_and_mmn customer_id={body.customer_id!r} phone_number={body.phone_number!r}")

    # Validate input: either customer_id OR phone_number
    if body.customer_id:
        return _verify_dob_mmn_by_customer_id(body.customer_id, body.date_of_birth, body.mmn)
    elif body.phone_number:
        return _verify_dob_mmn_by_phone(body.phone_number, body.date_of_birth, body.mmn)
    else:
        raise HTTPException(
            status_code=400,
            detail="Invalid request. Provide either 'customer_id' OR 'phone_number'."
        )


def _normalize_customer_id(customer_id: str) -> str:
    """
    Normalize customer ID to standard format (CUST-XXX).

    Handles: cust003, CUST003, cust-003, CUST-003 → CUST-003
    """
    # Convert to uppercase and remove hyphens
    normalized = customer_id.upper().replace("-", "")

    # If it looks like CUSTxxx format, add hyphen before the last 3 digits
    if normalized.startswith("CUST") and len(normalized) > 4:
        return normalized[:4] + "-" + normalized[4:]

    return normalized


def _verify_dob_mmn_by_customer_id(customer_id: str, date_of_birth: str, mmn: str):
    """
    Verify DOB and MMN by customer ID.

    Args:
        customer_id: Customer ID (case-insensitive, with or without hyphen)
        date_of_birth: Expected date of birth (YYYY-MM-DD)
        mmn: Expected mother's maiden name

    Returns:
        Verification result with customer details
    """
    # Normalize customer ID
    normalized_customer_id = _normalize_customer_id(customer_id)
    logger.info(f"_verify_dob_mmn_by_customer_id called with customer_id={customer_id!r} → normalized={normalized_customer_id!r}")

    # Validate date format (basic check)
    if not date_of_birth or len(date_of_birth) != 10:
        raise HTTPException(
            status_code=400,
            detail="Invalid date of birth format. Must be YYYY-MM-DD."
        )

    if not mmn or not mmn.strip():
        raise HTTPException(
            status_code=400,
            detail="Mother's maiden name is required."
        )

    try:
        logger.info(f"Fetching customer with ID: {normalized_customer_id!r}")
        result = CUSTOMERS_TABLE.get_item(Key={"customerId": normalized_customer_id})
        logger.info(f"DynamoDB get_item response keys: {list(result.keys())}")

        customer = result.get("Item")
        if not customer:
            logger.error(f"Customer not found for ID: {normalized_customer_id!r}")
            raise HTTPException(status_code=404, detail="Customer not found")

        # Use native() to deserialize DynamoDB types
        customer = native(customer)
        logger.info(f"Customer found: {customer.get('customerId')!r}")
    except ClientError as e:
        error_code = e.response['Error']['Code']
        error_msg = e.response['Error']['Message']
        logger.error(f"DynamoDB error fetching customer: {error_code} - {error_msg}")
        raise HTTPException(status_code=500, detail=f"Database error: {error_msg}")

    # Verify DOB and MMN
    stored_dob = customer.get("dateOfBirth") or ""
    stored_mmn = (customer.get("MMN") or "").strip().lower()
    mmn_input = mmn.strip().lower()

    verified = stored_dob == date_of_birth and stored_mmn == mmn_input

    if verified:
        logger.info(f"verify_dob_and_mmn success customerId={normalized_customer_id!r}")
        return {
            "verified": True,
            "customerId": normalized_customer_id,
            "firstName": customer.get("firstName"),
            "lastName": customer.get("lastName")
        }
    else:
        logger.info(f"verify_dob_and_mmn failed — data mismatch customerId={normalized_customer_id!r}")
        return {
            "verified": False,
            "message": "Date of birth or mother's maiden name does not match our records."
        }


def _verify_dob_mmn_by_phone(phone_number: str, date_of_birth: str, mmn: str):
    """
    Verify DOB and MMN by phone number.

    Args:
        phone_number: Customer's phone number
        date_of_birth: Expected date of birth (YYYY-MM-DD)
        mmn: Expected mother's maiden name

    Returns:
        Verification result with customer details
    """
    # Validate date format (basic check)
    if not date_of_birth or len(date_of_birth) != 10:
        raise HTTPException(
            status_code=400,
            detail="Invalid date of birth format. Must be YYYY-MM-DD."
        )

    if not mmn or not mmn.strip():
        raise HTTPException(
            status_code=400,
            detail="Mother's maiden name is required."
        )

    try:
        # Query customers table by phone_number using PhoneIndex GSI
        result = CUSTOMERS_TABLE.query(
            IndexName="PhoneIndex",
            KeyConditionExpression=Key("phoneNumber").eq(phone_number)
        )
        logger.info(f"Query returned {len(result.get('Items', []))} items")
    except ClientError as e:
        error_code = e.response['Error']['Code']
        error_msg = e.response['Error']['Message']
        logger.error(f"DynamoDB error: {error_code} - {error_msg}")
        raise HTTPException(status_code=500, detail=f"Database error: {error_msg}")

    if not result.get("Items"):
        raise HTTPException(
            status_code=404,
            detail="Customer not found for the given phone number"
        )

    customer = native(result["Items"][0])
    customer_id = customer.get("customerId")

    # Verify DOB and MMN
    stored_dob = customer.get("dateOfBirth") or ""
    stored_mmn = (customer.get("MMN") or "").strip().lower()
    mmn_input = mmn.strip().lower()

    verified = stored_dob == date_of_birth and stored_mmn == mmn_input

    if verified:
        logger.info(f"verify_dob_and_mmn success customerId={customer_id!r} phone={phone_number!r}")
        return {
            "verified": True,
            "customerId": customer_id,
            "firstName": customer.get("firstName"),
            "lastName": customer.get("lastName")
        }
    else:
        logger.info(f"verify_dob_and_mmn failed — data mismatch phone={phone_number!r}")
        return {
            "verified": False,
            "message": "Date of birth or mother's maiden name does not match our records."
        }


@router.post("/identification-lookup")
def get_customer_by_card_no(body: GetCustomerByCardRequest):
    """
    Get customer information by 8-digit card number or sort code + account number
    (both search in accounts table).

    Args:
        body: Request body containing either:
            - card_number: 8-digit card number to search in accounts table
            - sort_code + account_number: To search in accounts table

    Returns:
        Customer details with personalization settings and matching account

    Raises:
        HTTPException: If validation fails, customer not found, or DynamoDB error
    """
    logger.info(f"get_customer_by_card_no card_number={body.card_number!r} sort_code={body.sort_code!r} account_number={body.account_number!r}")

    # Validate input: either card_number OR (sort_code AND account_number)
    if body.card_number:
        # Option 1: Search by 8-digit card number in accounts table
        logger.info("Lookup method: Card number from accounts table")
        return _lookup_customer_by_card_number(body.card_number)

    elif body.sort_code and body.account_number:
        # Option 2: Search by sort code and account number in accounts table
        logger.info("Lookup method: Sort code + account number from accounts table")
        return _lookup_customer_by_sort_and_account(body.sort_code, body.account_number)

    else:
        raise HTTPException(
            status_code=400,
            detail="Invalid request. Provide either 'card_number' OR both 'sort_code' and 'account_number'."
        )


def _lookup_customer_by_card_number(card_number: str):
    """
    Lookup customer by 8-digit card number from accounts table,
    then fetch customer details from customers table.

    Args:
        card_number: 8-digit card number

    Returns:
        Customer details with account information and personalization
    """
    # Validate card number format (8 digits)
    if not card_number or not card_number.isdigit() or len(card_number) != 8:
        raise HTTPException(
            status_code=400,
            detail="Invalid card number. Must be exactly 8 digits."
        )

    try:
        # Query accounts table by cardNumber using cardNumber_index GSI
        result = ACCOUNTS_TABLE.query(
            IndexName="cardNumber_index",
            KeyConditionExpression=Key("cardNumber").eq(card_number)
        )
        logger.info(f"Query returned {len(result.get('Items', []))} items")
    except ClientError as e:
        error_code = e.response['Error']['Code']
        error_msg = e.response['Error']['Message']
        logger.error(f"DynamoDB error during accounts query: {error_code} - {error_msg}")
        raise HTTPException(status_code=500, detail=f"Database error: {error_msg}")

    if not result.get("Items"):
        raise HTTPException(
            status_code=404,
            detail="No account found with the provided card number"
        )

    # Get customer details using customerId from account
    matching_account = native(result["Items"][0])
    customer_id = matching_account.get("customerId")
    try:
        customer = CUSTOMERS_TABLE.get_item(Key={"customerId": customer_id}).get("Item")
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
    except ClientError as e:
        error_code = e.response['Error']['Code']
        error_msg = e.response['Error']['Message']
        logger.error(f"DynamoDB error fetching customer: {error_code} - {error_msg}")
        raise HTTPException(status_code=500, detail=f"Database error: {error_msg}")

    logger.info(f"Customer found by card_number customerId={customer_id!r}")
    personalization = get_personalization(customer.get("dateOfBirth"))

    return {
        "customer": customer,
        "account": {
            "accountId": matching_account.get("accountId"),
            "accountType": matching_account.get("accountType"),
            "accountNumber": matching_account.get("accountNumber"),
            "balance": native(matching_account.get("balance")),
            "currency": matching_account.get("currency"),
            "status": matching_account.get("status"),
        },
        "personalization": personalization,
        "lookup_method": "card_number"
    }

def _lookup_customer_by_sort_and_account(sort_code: str, account_number: str):
    """
    Lookup customer by sort code and account number from accounts table,
    then fetch customer details from customers table.

    Args:
        sort_code: Sort code for UK bank account (format: XX-XX-XX)
        account_number: Account number

    Returns:
        Customer details with account information and personalization
    """
    # Validate sort code format (can be with or without hyphens)
    if not sort_code:
        raise HTTPException(
            status_code=400,
            detail="Sort code is required."
        )

    # Normalize sort code: remove hyphens for validation, then format as stored in DB (XX-XX-XX)
    sort_code_digits = sort_code.replace("-", "")
    if not sort_code_digits.isdigit() or len(sort_code_digits) != 6:
        raise HTTPException(
            status_code=400,
            detail="Invalid sort code. Must be 6 digits (format: XX-XX-XX or XXXXXX)."
        )

    # Format sort code as stored in DB (XX-XX-XX)
    db_sort_code = f"{sort_code_digits[:2]}-{sort_code_digits[2:4]}-{sort_code_digits[4:]}"

    # Validate account number format
    if not account_number or not account_number.isdigit():
        raise HTTPException(
            status_code=400,
            detail="Invalid account number. Must contain only digits."
        )

    try:
        # Query accounts table by sortCode and accountNumber using sortCode_index GSI
        result = ACCOUNTS_TABLE.query(
            IndexName="sortCode_index",
            KeyConditionExpression=Key("sortCode").eq(db_sort_code) & Key("accountNumber").eq(account_number)
        )
        logger.info(f"Query returned {len(result.get('Items', []))} items")
    except ClientError as e:
        error_code = e.response['Error']['Code']
        error_msg = e.response['Error']['Message']
        logger.error(f"DynamoDB error during accounts query: {error_code} - {error_msg}")
        raise HTTPException(status_code=500, detail=f"Database error: {error_msg}")

    if not result.get("Items"):
        raise HTTPException(
            status_code=404,
            detail="No account found with the provided sort code and account number"
        )

    # Get customer details using customerId from account
    matching_account = native(result["Items"][0])
    customer_id = matching_account.get("customerId")
    try:
        customer = CUSTOMERS_TABLE.get_item(Key={"customerId": customer_id}).get("Item")
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
    except ClientError as e:
        error_code = e.response['Error']['Code']
        error_msg = e.response['Error']['Message']
        logger.error(f"DynamoDB error fetching customer: {error_code} - {error_msg}")
        raise HTTPException(status_code=500, detail=f"Database error: {error_msg}")

    logger.info(f"Customer found by sort_code+account_number customerId={customer_id!r}")
    personalization = get_personalization(customer.get("dateOfBirth"))

    return {
        "customer": customer,
        "account": {
            "accountId": matching_account.get("accountId"),
            "accountType": matching_account.get("accountType"),
            "sortCode": matching_account.get("sortCode"),
            "accountNumber": matching_account.get("accountNumber"),
            "balance": native(matching_account.get("balance")),
            "currency": matching_account.get("currency"),
            "status": matching_account.get("status"),
        },
        "personalization": personalization,
        "lookup_method": "sort_code_and_account_number"
    }

@router.post("/send-otp")
def send_otp(body: SendOTPByCustomerRequest):
    """
    Send OTP to a customer's registered email address.

    Args:
        body: Request body containing:
            - customer_id: Customer ID (case-insensitive, with or without hyphen)

    Returns:
        Success response with masked email address

    Raises:
        HTTPException: If customer not found, no email on record, or send fails
    """
    logger.info(f"send_otp customer_id={body.customer_id!r}")

    normalized_customer_id = _normalize_customer_id(body.customer_id)

    # Fetch customer to get email
    try:
        result = CUSTOMERS_TABLE.get_item(Key={"customerId": normalized_customer_id})
        customer = result.get("Item")
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        customer = native(customer)
    except ClientError as e:
        error_msg = e.response['Error']['Message']
        logger.error(f"DynamoDB error fetching customer: {error_msg}")
        raise HTTPException(status_code=500, detail=f"Database error: {error_msg}")

    email = customer.get("email") or customer.get("emailAddress")
    if not email:
        raise HTTPException(status_code=400, detail="No email address on record for this customer")

    # Generate OTP and store in OTP table
    otp_code = ''.join(random.choices(string.digits, k=6))
    now = datetime.now(timezone.utc)
    ttl = int((now + timedelta(minutes=10)).timestamp())

    try:
        OTP_CONFIG_TABLE.put_item(
            Item={
                "identifier": email,
                "customer_id": normalized_customer_id,
                "otp_code": otp_code,
                "created_at": int(now.timestamp()),
                "ttl": ttl,
                "attempts": 0,
                "verified": False,
            }
        )
    except ClientError as e:
        error_msg = e.response['Error']['Message']
        logger.error(f"DynamoDB error storing OTP: {error_msg}")
        raise HTTPException(status_code=500, detail=f"Database error: {error_msg}")

    # Send OTP via SES
    try:
        logger.info("source email:",settings.ses_sender_email)
        ses_response = SES_CLIENT.send_email(
            Source=settings.ses_sender_email,
            Destination={"ToAddresses": [email]},
            Message={
                "Subject": {"Data": "Your Verification Code"},
                "Body": {
                    "Text": {
                        "Data": f"Your verification code is: {otp_code}\n\nThis code will expire in 10 minutes.\n\nIf you did not request this code, please ignore this email."
                    },
                    "Html": {
                        "Data": f"""
                        <html>
                        <body style="font-family: Arial, sans-serif;">
                            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                                <h2 style="color: #333;">Your Verification Code</h2>
                                <div style="background-color: #f8f9fa; padding: 20px; border-radius: 5px; text-align: center; margin: 20px 0;">
                                    <h1 style="color: #007bff; font-size: 32px; margin: 0;">{otp_code}</h1>
                                </div>
                                <p>This code will expire in <strong>10 minutes</strong>.</p>
                                <p style="color: #666; font-size: 14px;">If you did not request this code, please ignore this email.</p>
                            </div>
                        </body>
                        </html>
                        """
                    }
                }
            }
        )
    except ClientError as e:
        error_msg = e.response['Error']['Message']
        logger.error(f"SES error sending OTP to {email}: {error_msg}")
        raise HTTPException(status_code=500, detail=f"Failed to send OTP email: {error_msg}")

    logger.info(f"send_otp success customerId={normalized_customer_id!r} messageId={ses_response['MessageId']}")

    # Mask email for response: sh*****@gmail.com
    at_idx = email.index("@")
    masked_email = email[:2] + "*" * (at_idx - 2) + email[at_idx:]

    return {
        "success": True,
        "message": "OTP sent to your registered email address",
        "email": masked_email,
        "customerId": normalized_customer_id,
    }


@router.post("/verify-otp")
def verify_otp(body: VerifyOTPByCustomerRequest):
    """
    Verify OTP code for a customer.

    Args:
        body: Request body containing:
            - customer_id: Customer ID (case-insensitive, with or without hyphen)
            - otp: 6-digit OTP code

    Returns:
        Success response with customer details if OTP matches

    Raises:
        HTTPException: If validation fails, customer not found, or OTP doesn't match
    """
    logger.info(f"verify_otp customer_id={body.customer_id!r}")

    normalized_customer_id = _normalize_customer_id(body.customer_id)

    # Fetch customer to get email
    try:
        result = CUSTOMERS_TABLE.get_item(Key={"customerId": normalized_customer_id})
        customer = result.get("Item")
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        customer = native(customer)
    except ClientError as e:
        error_msg = e.response['Error']['Message']
        logger.error(f"DynamoDB error fetching customer: {error_msg}")
        raise HTTPException(status_code=500, detail=f"Database error: {error_msg}")

    email = customer.get("email") or customer.get("emailAddress")
    if not email:
        raise HTTPException(status_code=400, detail="No email address on record for this customer")

    # Fetch OTP record from OTP table using email as identifier
    try:
        otp_result = OTP_CONFIG_TABLE.get_item(Key={"identifier": email})
    except ClientError as e:
        error_msg = e.response['Error']['Message']
        logger.error(f"DynamoDB error fetching OTP record: {error_msg}")
        raise HTTPException(status_code=500, detail=f"Database error: {error_msg}")

    if "Item" not in otp_result:
        raise HTTPException(status_code=400, detail="No OTP found. Please request a new OTP.")

    otp_item = otp_result["Item"]

    # Ensure OTP belongs to this customer
    if otp_item.get("customer_id") != normalized_customer_id:
        raise HTTPException(status_code=400, detail="OTP does not match the provided customer ID.")

    if otp_item.get("verified", False):
        raise HTTPException(status_code=400, detail="OTP already used. Please request a new OTP.")

    if otp_item.get("attempts", 0) >= 3:
        raise HTTPException(status_code=400, detail="Maximum OTP attempts exceeded. Please request a new OTP.")

    # Check expiry via TTL field
    if int(datetime.now(timezone.utc).timestamp()) > otp_item.get("ttl", 0):
        raise HTTPException(status_code=400, detail="OTP has expired. Please request a new OTP.")

    if otp_item.get("otp_code") != body.otp:
        # Increment failed attempts
        try:
            OTP_CONFIG_TABLE.update_item(
                Key={"identifier": email},
                UpdateExpression="SET attempts = attempts + :inc",
                ExpressionAttributeValues={":inc": 1},
            )
        except ClientError:
            pass
        logger.info(f"verify_otp failed — OTP mismatch customerId={normalized_customer_id!r}")
        raise HTTPException(status_code=401, detail="Invalid OTP.")

    # Mark OTP as verified
    try:
        OTP_CONFIG_TABLE.update_item(
            Key={"identifier": email},
            UpdateExpression="SET verified = :v",
            ExpressionAttributeValues={":v": True},
        )
    except ClientError as e:
        error_msg = e.response['Error']['Message']
        logger.error(f"DynamoDB error updating OTP verified status: {error_msg}")
        raise HTTPException(status_code=500, detail=f"Database error: {error_msg}")

    logger.info(f"verify_otp success customerId={normalized_customer_id!r}")
    return {
        "verified": True,
        "customerId": normalized_customer_id,
        "firstName": customer.get("firstName"),
        "lastName": customer.get("lastName"),
        "message": "OTP verified successfully",
    }