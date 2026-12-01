import logging
import datetime
import time

import pywhatkit

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("ledger.whatsapp")

DEFAULT_GROUP_ID = "Eq1u5gzjA5x7iMkrnSIPM5"


def send_whatsapp_message(message: str, group_id: str = DEFAULT_GROUP_ID) -> bool:
    now = datetime.datetime.now()
    send_time = now + datetime.timedelta(minutes=2)
    hour, minute = send_time.hour, send_time.minute

    logger.info("Current time is %d:%02d", now.hour, now.minute)
    logger.info("Message scheduled for %d:%02d", hour, minute)

    try:
        pywhatkit.sendwhatmsg_to_group(
            group_id=group_id,
            message=message,
            time_hour=hour,
            time_min=minute,
            wait_time=60,
            tab_close=True,
            close_time=10,
        )
        time.sleep(10)
        logger.info("Message sent to group at %d:%02d", hour, minute)
        return True
    except Exception as exc:
        logger.error("Failed to send message: %s", exc)
        return False