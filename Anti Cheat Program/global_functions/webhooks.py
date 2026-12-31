import base64
import binascii
import json
import re
import time

import requests

EMBED_COLOR = 16711758
CONNECT_TIMEOUT = 5  # Seconds
READ_TIMEOUT = 30  # Seconds

MAX_ATTEMPTS = 3
MAX_RETRY_WAIT = 10  # Longest time to wait when Discord rate limits us, in seconds
DEFAULT_RETRY_WAIT = 1

RATE_LIMITED = 429
FILE_TOO_LARGE = 413
WEBHOOK_DELETED = (401, 404)

WEBHOOK_URL = re.compile(
    r"https://(?:canary\.|ptb\.)?discord(?:app)?\.com/api/(?:v\d+/)?webhooks/\d+/[\w-]+"
)


class WebhookError(Exception):
    """Raised when a message could not be delivered to Discord"""


# VAC KEYS
# ///////////////////////////////////////////////////////////////
def is_webhook_url(url: str):
    return WEBHOOK_URL.fullmatch(url) is not None


def encode_vac_key(url: str):
    """A VAC key is the base64 encoded webhook url"""
    url = url.strip()

    if not is_webhook_url(url):
        raise ValueError("Not a Discord webhook URL")

    return base64.b64encode(url.encode("ascii")).decode("ascii")


def decode_vac_key(vac_key: str):
    """Returns the webhook url, or None if the key isn't valid"""
    try:
        url = base64.b64decode(vac_key.strip(), validate=True).decode("ascii")
    except (binascii.Error, ValueError):
        return None

    if not is_webhook_url(url):
        return None

    return url


# MESSAGES
# ///////////////////////////////////////////////////////////////
def build_embed(title: str, description: str = "", footer: str = "", thumbnail: str = ""):
    """The thumbnail is the name of one of the files that's sent with the embed"""
    embed = {"title": title, "color": EMBED_COLOR}

    if description:
        embed["description"] = description

    if footer:
        embed["footer"] = {"text": footer}

    if thumbnail:
        embed["thumbnail"] = {"url": f"attachment://{thumbnail}"}

    return embed


def build_file_parts(files: dict):
    """Files is a dict of {file name: file bytes}"""
    parts = {}

    for index, (name, data) in enumerate(files.items()):
        parts[f"files[{index}]"] = (name, data)

    return parts


def post_message(url: str, payload: dict, parts: dict):
    try:
        return requests.post(
            url,
            data=payload,
            files=parts or None,
            timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
        )
    except requests.RequestException as err:
        # The exception text contains the webhook url, so only show its type
        reason = type(err).__name__
        raise WebhookError(f"Could not reach Discord ({reason})") from None


def get_retry_wait(response):
    """How long Discord wants us to wait after a rate limit"""
    try:
        wait = float(response.headers.get("Retry-After", DEFAULT_RETRY_WAIT))
    except ValueError:
        wait = DEFAULT_RETRY_WAIT

    return min(max(wait, 0), MAX_RETRY_WAIT)


def check_response(response):
    if response.ok:
        return

    if response.status_code == FILE_TOO_LARGE:
        raise WebhookError("The file is too large for Discord")

    if response.status_code in WEBHOOK_DELETED:
        raise WebhookError("The webhook no longer exists, ask for a new VAC key")

    raise WebhookError(f"Discord returned HTTP {response.status_code}")


def send_webhook(url: str, embed: dict, files: dict | None = None):
    """Send an embed and its files as a single message"""
    payload = {"payload_json": json.dumps({"embeds": [embed]})}
    parts = build_file_parts(files or {})

    response = post_message(url, payload, parts)

    for _ in range(MAX_ATTEMPTS - 1):
        if response.status_code != RATE_LIMITED:
            break

        time.sleep(get_retry_wait(response))
        response = post_message(url, payload, parts)

    check_response(response)
