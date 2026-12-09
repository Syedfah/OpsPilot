import os

from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def get_business_timezone():

    name = os.getenv(
        "OPSPILOT_BUSINESS_TIMEZONE",
        "Asia/Kolkata",
    )

    return ZoneInfo(name)


def business_today(now=None):

    if now is None:
        now = datetime.now(timezone.utc)

    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Timezone-aware datetime required.")

    return now.astimezone(
        get_business_timezone()
    ).date()
