"""Application settings, read from the environment."""

import os

SMS_API_KEY = os.environ.get("SMS_API_KEY", "")
CURRENCY = "GHS"
