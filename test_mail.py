
import os
import smtplib
import ssl
from dotenv import load_dotenv

load_dotenv(override=True)

email = os.getenv("MAIL_USERNAME")
password = os.getenv("MAIL_PASSWORD")

try:
    print("Connecting to Gmail...")

    server = smtplib.SMTP_SSL(
        "smtp.gmail.com",
        465,
        context=ssl.create_default_context(),
        timeout=30
    )

    print("SMTP connection successful.")

    print("Testing Gmail authentication...")
    server.login(email, password)

    print("GMAIL LOGIN SUCCESSFUL!")

    server.quit()

except Exception as error:
    print("ERROR TYPE:", type(error).__name__)
    print("ERROR DETAILS:", repr(error))


