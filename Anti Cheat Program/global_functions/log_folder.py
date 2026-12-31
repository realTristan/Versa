import os
import secrets
import shutil
import stat
import string
import time
from datetime import datetime

from .config import DATE_FORMAT, DATE_TIME_FORMAT
from .storage import safe_name
from .system_info import get_computer_specs, get_process_details, get_program_lists

CODE_CHARACTERS = string.ascii_uppercase + string.digits
CODE_LENGTH = 3

MACROS_FILE = "macros.txt"

# Discord doesn't accept larger files, which a screenshot of a 4K monitor can be
MAX_SCREENSHOT_SIZE = 8 * 1024 * 1024


def generate_code():
    characters = [secrets.choice(CODE_CHARACTERS) for _ in range(CODE_LENGTH)]
    return "".join(characters)


def take_screenshot(path: str):
    from PIL import ImageGrab

    save_screenshot(ImageGrab.grab(), path)


def save_screenshot(image, path: str):
    """Save the image, and make it smaller until Discord accepts it"""
    image.save(path)

    while os.path.getsize(path) > MAX_SCREENSHOT_SIZE:
        image = image.reduce(2)
        image.save(path)


def open_text_file(path: str, mode: str):
    """The names of programs can have characters that aren't valid, so those are replaced"""
    return open(path, mode, encoding="utf-8", errors="replace")


def lock_file(path: str):
    """Mark a finished file as read only"""
    os.chmod(path, stat.S_IREAD)


class LogFolder:
    """The folder with the logs from pressing start until pressing stop"""

    def __init__(self, base_dir: str, discord_user: str, hwid: str):
        self.base_dir = base_dir
        self.discord_user = discord_user
        self.hwid = hwid
        self.file_prefix = safe_name(discord_user)
        self.path = self.create_folder()

    def create_folder(self):
        date = time.strftime(DATE_FORMAT)

        while True:
            path = os.path.join(self.base_dir, f"{date}_{generate_code()}")

            try:
                os.mkdir(path)
                return path
            except FileExistsError:
                continue

    # FILE NAMES
    # ////////////////////////
    def get_programs_path(self, file_code: str):
        return os.path.join(self.path, f"programs_{self.file_prefix}_{file_code}.txt")

    def get_screenshot_path(self, file_code: str):
        date_time = time.strftime(DATE_TIME_FORMAT)
        return os.path.join(self.path, f"{date_time}_{file_code}.png")

    def get_new_file_code(self):
        """Generate a file code that isn't already used in this folder"""
        while True:
            file_code = generate_code()

            if not os.path.exists(self.get_programs_path(file_code)):
                return file_code

    # FILES
    # ////////////////////////
    def get_file_header(self, file_code: str):
        lines = [
            "[VAC User/File Information]",
            "",
            f"User: {self.discord_user}",
            f"User ID: {self.hwid}",
            f"File Code: {file_code}",
            "",
            f"Current Time: {time.ctime()} | {datetime.now()}",
        ]
        return "\n".join(lines) + "\n\n\n"

    def write_programs_file(self, file_code: str, *sections: str):
        path = self.get_programs_path(file_code)

        with open_text_file(path, "w") as file:
            file.write(self.get_file_header(file_code))

            for section in sections:
                file.write(section)

        lock_file(path)
        return path

    def create_input_log(self):
        """Create the file for the key and mouse logs"""
        date = time.strftime(DATE_FORMAT)
        path = os.path.join(self.path, f"{date}_logs.txt")

        lines = [
            "[Key / Mouse Logs]",
            "",
            f"User: {self.discord_user}",
            f"User ID: {self.hwid}",
            f"File Created: {time.ctime()}",
        ]

        with open_text_file(path, "w") as file:
            file.write("\n".join(lines) + "\n\n\n")

        return path

    def save_macro(self, reason: str):
        """Keep a copy of the warning, because it can't always be sent to discord"""
        path = os.path.join(self.path, MACROS_FILE)

        with open_text_file(path, "a") as file:
            file.write(f"{time.ctime()}: {reason}\n")

        return path

    def create_program_list(self, file_code: str):
        return self.write_programs_file(file_code, get_program_lists())

    def create_screenshot(self, file_code: str):
        path = self.get_screenshot_path(file_code)
        take_screenshot(path)

        return path

    def create_detailed_list(self, file_code: str):
        """This takes a few seconds, so don't call it from the UI thread"""
        specs = get_computer_specs(self.hwid)
        processes = get_process_details()

        return self.write_programs_file(file_code, specs, processes)

    def create_zip(self):
        folder_name = os.path.basename(self.path)
        zip_path = os.path.join(self.base_dir, f"{self.file_prefix}_{folder_name}")

        return shutil.make_archive(zip_path, "zip", self.path)
