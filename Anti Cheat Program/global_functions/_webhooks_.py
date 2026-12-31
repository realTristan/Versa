import base64, binascii, json, re, time
import requests

EMBED_COLOR = 16711758
TIMEOUT = (5, 30)  # // Connect / read timeouts in seconds
MAX_RETRY_WAIT = 10  # // Longest time to wait when Discord rate limits us
WEBHOOK_URL = re.compile(r"https://(?:canary\.|ptb\.)?discord(?:app)?\.com/api/(?:v\d+/)?webhooks/\d+/[\w-]+")


class WebhookError(Exception):
    """Raised when a message could not be delivered to Discord"""


# // A VAC key is the base64 encoded webhook url
def encode_vac_key(url: str):
    url = url.strip()
    if not WEBHOOK_URL.fullmatch(url):
        raise ValueError("Not a Discord webhook URL")
    return base64.b64encode(url.encode("ascii")).decode("ascii")


# // Returns the webhook url, or None if the key isn't valid
def decode_vac_key(vac_key: str):
    try:
        url = base64.b64decode(vac_key.strip(), validate=True).decode("ascii")
    except (binascii.Error, ValueError):
        return None
    return url if WEBHOOK_URL.fullmatch(url) else None


class DiscordWebhooks:
    # // files is a dict of {file name: file bytes}. Use attachment_image to show
    # // one of the files as the thumbnail of the embed.
    @staticmethod
    def build_embed(title: str, description: str = "", footer: str = "", attachment_image: str = ""):
        embed = {"title": title, "color": EMBED_COLOR}
        if description:
            embed["description"] = description
        if footer:
            embed["footer"] = {"text": footer}
        if attachment_image:
            embed["thumbnail"] = {"url": f"attachment://{attachment_image}"}
        return embed

    # // Send an embed and its files as a single message
    @staticmethod
    def send(url: str, title: str, description: str = "", footer: str = "", attachment_image: str = "", files=None):
        embed = DiscordWebhooks.build_embed(title, description, footer, attachment_image)
        payload = {"payload_json": json.dumps({"embeds": [embed]})}
        parts = {f"files[{i}]": (name, data) for i, (name, data) in enumerate((files or {}).items())}

        for attempt in range(3):
            try:
                response = requests.post(url, data=payload, files=parts or None, timeout=TIMEOUT)
            except requests.RequestException as err:
                # // The exception text contains the webhook url, so only show its type
                raise WebhookError(f"Could not reach Discord ({type(err).__name__})") from None
            if response.status_code != 429 or attempt == 2:
                break
            time.sleep(min(DiscordWebhooks.retry_after(response), MAX_RETRY_WAIT))

        if response.status_code == 413:
            raise WebhookError("The file is too large for Discord")
        if response.status_code in (401, 404):
            raise WebhookError("The webhook no longer exists, ask for a new VAC key")
        if not response.ok:
            raise WebhookError(f"Discord returned HTTP {response.status_code}")

    # // How long Discord wants us to wait after a rate limit
    @staticmethod
    def retry_after(response):
        try:
            return max(0.0, float(response.headers.get("Retry-After", 1)))
        except ValueError:
            return 1.0
