"""
Helper functions for data processing and business logic.
"""
import secrets
import string
from datetime import datetime, date
from decimal import Decimal
from typing import Optional, Any


def native(obj: Any) -> Any:
    """
    Recursively convert DynamoDB Decimal to int/float for JSON serialisation.
    
    Args:
        obj: Object to convert (can be Decimal, dict, list, or any other type)
        
    Returns:
        Converted object with Decimals replaced by int/float
    """
    if isinstance(obj, Decimal):
        return int(obj) if obj % 1 == 0 else float(obj)
    if isinstance(obj, dict):
        return {k: native(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [native(i) for i in obj]
    return obj


def generate_dispute_id() -> str:
    """
    Generate a unique dispute ID.
    
    Returns:
        Dispute ID in format: DSP-XXXXXX (where X is alphanumeric)
    """
    chars = string.ascii_uppercase + string.digits
    return "DSP-" + "".join(secrets.choice(chars) for _ in range(6))


def get_personalization(date_of_birth: Optional[str]) -> dict:
    """
    Generate personalization settings based on customer's date of birth.
    
    Args:
        date_of_birth: ISO format date string (optional)
        
    Returns:
        Dictionary with personalization settings (age, tone, pace, etc.)
    """
    if not date_of_birth:
        return {
            "age": None,
            "ageGroup": "standard",
            "tone": "professional",
            "pace": "normal",
            "hints": "No DOB available, use standard interaction",
        }

    dob = datetime.fromisoformat(date_of_birth.replace("Z", "+00:00")).date()
    today = date.today()
    age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))

    if age >= 65:
        return {
            "age": age,
            "ageGroup": "senior",
            "tone": "warm and patient",
            "pace": "much slower",
            "responseLength": "longer",
            "hints": (
                "Use 2-3 sentences where standard uses 1. Spell out all numbers in words. "
                "Always repeat key details. Use reassuring phrases. Speak slowly and clearly. "
                "Offer to repeat reference numbers."
            ),
        }
    elif age <= 25:
        return {
            "age": age,
            "ageGroup": "young",
            "tone": "friendly and direct",
            "pace": "fast",
            "responseLength": "short",
            "hints": (
                "Use 1 short sentence where standard uses 2. Skip pleasantries after greeting. "
                "No over-explaining. Brief confirmations only. Get to the point."
            ),
        }
    else:
        return {
            "age": age,
            "ageGroup": "standard",
            "tone": "professional",
            "pace": "normal",
            "responseLength": "normal",
            "hints": "Standard professional interaction. Clear and efficient.",
        }


def days_since(date_str: str) -> int:
    """
    Calculate the number of days since a given date.
    
    Args:
        date_str: ISO format date string
        
    Returns:
        Number of days since the date
    """
    txn_date = datetime.fromisoformat(date_str.replace("Z", "+00:00")).date()
    return (date.today() - txn_date).days
