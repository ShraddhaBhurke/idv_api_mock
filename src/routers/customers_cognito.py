import boto3
import random
import string
from datetime import datetime, timedelta
from boto3.dynamodb.conditions import Key

# Initialize AWS clients
ses_client = boto3.client('ses', region_name='us-east-1')
dynamodb = boto3.resource('dynamodb', region_name='us-east-1')
otp_table = dynamodb.Table('otp_codes')

def send_otp_email(email: str, customer_id: str = None):
    """Send OTP via email using SES"""
    try:
        # Generate 6-digit OTP
        otp_code = ''.join(random.choices(string.digits, k=6))
        
        # Calculate TTL (10 minutes from now)
        ttl = int((datetime.now() + timedelta(minutes=10)).timestamp())
        
        # Store OTP in DynamoDB
        otp_table.put_item(
            Item={
                'identifier': email,
                'otp_code': otp_code,
                'created_at': int(datetime.now().timestamp()),
                'ttl': ttl,
                'attempts': 0,
                'verified': False,
                'customer_id': customer_id or 'unknown'
            }
        )
        
        # Send email via SES
        response = ses_client.send_email(
            Source='shraddhabhurke0795@gmail.com',  # Replace with your verified email
            Destination={'ToAddresses': [email]},
            Message={
                'Subject': {'Data': 'Your Verification Code'},
                'Body': {
                    'Text': {
                        'Data': f'Your verification code is: {otp_code}\n\nThis code will expire in 10 minutes.\n\nIf you did not request this code, please ignore this email.'
                    },
                    'Html': {
                        'Data': f'''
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
                        '''
                    }
                }
            },
            # ConfigurationSetName='otp-config-set'  # Optional: if you created a config set
        )
        
        print(f"✅ OTP sent to {email}, MessageId: {response['MessageId']}")
        
        return {
            "success": True,
            "message": "OTP sent to your email",
            "email": email,
            "message_id": response['MessageId']
        }
        
    except Exception as e:
        print(f"❌ Failed to send OTP to {email}: {str(e)}")
        raise

def verify_otp(identifier: str, submitted_otp: str):
    """Verify the submitted OTP"""
    try:
        # Get OTP from DynamoDB
        response = otp_table.get_item(Key={'identifier': identifier})
        
        if 'Item' not in response:
            return {"success": False, "error": "OTP not found or expired"}
        
        item = response['Item']
        
        # Check if already verified
        if item.get('verified', False):
            return {"success": False, "error": "OTP already used"}
        
        # Check attempts
        if item.get('attempts', 0) >= 3:
            return {"success": False, "error": "Maximum attempts exceeded"}
        
        # Verify OTP
        if item['otp_code'] == submitted_otp:
            # Mark as verified
            otp_table.update_item(
                Key={'identifier': identifier},
                UpdateExpression='SET verified = :verified',
                ExpressionAttributeValues={':verified': True}
            )
            return {"success": True, "message": "OTP verified successfully"}
        else:
            # Increment attempts
            otp_table.update_item(
                Key={'identifier': identifier},
                UpdateExpression='SET attempts = attempts + :inc',
                ExpressionAttributeValues={':inc': 1}
            )
            return {"success": False, "error": "Invalid OTP"}
            
    except Exception as e:
        print(f"❌ OTP verification failed: {str(e)}")
        return {"success": False, "error": "Verification failed"}

# Test the functionality
if __name__ == "__main__":
    # Test sending OTP
    result = send_otp_email("shraddhabhurke0795@gmail.com", "CUST-001")
    print(result)
    
    # Test verification (you'll need to get the OTP from email)
    otp_input = input("Enter OTP from email: ")
    verify_result = verify_otp("shraddhabhurke0795@gmail.com", otp_input)
    print(verify_result)
