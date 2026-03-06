import asyncio
import json
import logging
import subprocess
import sys
import threading
import time
from pathlib import Path

from telegram.ext import Application

from config import Config

WANDERER_LAST_EVENT_ID = None
WANDERER_BASE_URL = None
WANDERER_MAP_ID = None
WANDERER_API_TOKEN = None
WANDERER_EVENT_TYPE = None
application = None
event_loop = None

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG_FILE = BASE_DIR / "wanderer_bridge.conf"

if len(sys.argv) > 1:
    CONFIG_FILE = Path(sys.argv[1])
else:
    CONFIG_FILE = DEFAULT_CONFIG_FILE

config = Config(CONFIG_FILE)
TOKEN = config.TOKEN
CHAT_ID = config.CHAT_ID
ADMIN_IDS = config.ADMIN_IDS
TOPIC_ID = config.TOPIC_IDS.get("/y", 98)
WANDERER_BASE_URL = config.WANDERER_BASE_URL
WANDERER_MAP_ID = config.WANDERER_MAP_ID
WANDERER_API_TOKEN = config.WANDERER_API_TOKEN
WANDERER_EVENT_TYPE = config.WANDERER_EVENT_TYPE


def send_wanderer_event_sync(event: dict):
    global application, event_loop

    if not application or not event_loop:
        logger.error("application or event_loop is not initialized")
        return

    if event.get("type") != WANDERER_EVENT_TYPE:
        logger.info("Skipping event type: %s", event.get("type"))
        return

    async def _send():
        try:
            payload = event.get("payload", {})
            system_name = payload.get("system_name")
            character_name = payload.get("character_name")
            message = payload.get("message")

            if not (system_name and character_name and message):
                logger.error("Incomplete payload: %s", payload)
                return

            text = (
                "<b>Mapper ping</b>\n\n"
                f"<b>System:</b> {system_name}\n"
                f"<b>Character:</b> {character_name}\n"
                f"<b>Message:</b>\n{message}"
            )

            await application.bot.send_message(
                chat_id=CHAT_ID,
                message_thread_id=TOPIC_ID,
                text=text,
                parse_mode="HTML",
            )
            logger.info("Sent to Telegram: %s (topic: %s)", WANDERER_EVENT_TYPE, TOPIC_ID)
        except Exception as exc:
            logger.error("Telegram send error: %s", exc)

    asyncio.run_coroutine_threadsafe(_send(), event_loop)


def wanderer_polling_curl():
    global WANDERER_LAST_EVENT_ID

    while True:
        try:
            url = (
                f"{WANDERER_BASE_URL}/api/maps/{WANDERER_MAP_ID}/events/stream"
                f"?events={WANDERER_EVENT_TYPE}"
            )
            if WANDERER_LAST_EVENT_ID:
                url += f"&last_event_id={WANDERER_LAST_EVENT_ID}"

            cmd = [
                "curl",
                "-N",
                "-s",
                "-S",
                "-H",
                f"Authorization: Bearer {WANDERER_API_TOKEN}",
                "-H",
                "Accept: text/event-stream",
                url,
            ]

            logger.info("Starting curl SSE stream: %s", url)
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                universal_newlines=True,
            )

            buffer = ""
            for line in process.stdout:
                if line is None:
                    continue

                line = line.rstrip("\n")

                if line.startswith("id:"):
                    WANDERER_LAST_EVENT_ID = line[3:].strip()
                elif line.startswith("data:"):
                    data_line = line[5:].strip()
                    if not data_line:
                        continue

                    buffer += data_line
                    if data_line.endswith("}") or data_line.endswith("]"):
                        try:
                            event_data = json.loads(buffer)
                            send_wanderer_event_sync(event_data)
                        except json.JSONDecodeError:
                            logger.error("JSON parse error, buffer: %s", buffer)
                        finally:
                            buffer = ""
                elif line == "" and buffer:
                    try:
                        event_data = json.loads(buffer)
                        send_wanderer_event_sync(event_data)
                    except json.JSONDecodeError:
                        logger.error("JSON parse error, buffer: %s", buffer)
                    finally:
                        buffer = ""

            return_code = process.wait()
            stderr = process.stderr.read()
            if stderr:
                logger.error("CURL stderr: %s", stderr)
            logger.warning("CURL exited with code %s, reconnecting...", return_code)

        except Exception as exc:
            logger.error("Error in curl SSE: %s", exc)

        time.sleep(5)


def start_wanderer_polling():
    wanderer_polling_curl()


async def on_post_init(app: Application):
    global application, event_loop
    application = app
    event_loop = asyncio.get_running_loop()

    sse_thread = threading.Thread(
        target=start_wanderer_polling,
        daemon=True,
        name="CURL-SSE-Thread",
    )
    sse_thread.start()

    try:
        await app.bot.send_message(chat_id=CHAT_ID, text="Wanderer bridge started successfully!")
    except Exception as exc:
        logger.error("Failed to send startup message: %s", exc)

    for admin_id in ADMIN_IDS:
        try:
            await app.bot.send_message(chat_id=admin_id, text="Wanderer bridge started successfully!")
            logger.info("Sent startup message to admin: %s", admin_id)
        except Exception as exc:
            logger.error("Failed to send startup message to admin %s: %s", admin_id, exc)


def main():
    if not WANDERER_API_TOKEN:
        raise ValueError("wanderer.api_token is not set")

    logger.info("Starting wanderer bridge...")
    app = Application.builder().token(TOKEN).post_init(on_post_init).build()
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
