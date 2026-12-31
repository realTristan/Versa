import json
import os
import re

MAX_NAME_LENGTH = 40
DEFAULT_NAME = "user"


def safe_name(name: str):
    """Make text that was typed by the user safe to use in a file name"""
    name = re.sub(r"[^A-Za-z0-9_.-]+", "_", name)
    name = name.strip("._")
    name = name[:MAX_NAME_LENGTH]

    return name or DEFAULT_NAME


def read_file(path: str):
    with open(path, "rb") as file:
        return file.read()


def load_discord_user(data_file: str):
    """The discord user that was last entered, or an empty string"""
    try:
        with open(data_file, encoding="utf-8") as file:
            data = json.load(file)

        return str(data["id"])
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def save_discord_user(data_file: str, discord_user: str):
    os.makedirs(os.path.dirname(data_file), exist_ok=True)

    with open(data_file, "w", encoding="utf-8") as file:
        json.dump({"id": discord_user}, file, indent=4)
