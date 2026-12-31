import os
import random
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from .click_timing import MacroDetector
from .hashing import HASH_TYPES, hash_file
from .input_logger import InputLogger
from .log_folder import LogFolder
from .storage import read_file
from .system_info import check_spoofer
from .webhooks import WebhookError, build_embed, send_webhook

MACRO_CHECK_SECONDS = 1

# Don't send the same warning over and over again
MACRO_REPORT_SECONDS = 60

# The programs and screenshot are saved at random times. These
# are the longest times to wait before and after saving them
MAX_WAIT_BEFORE_SAVE = 10
MAX_WAIT_AFTER_SAVE = 50

LOG_TITLE = "Anti Cheat Log"
MACRO_TITLE = "Macro Detected"


@dataclass
class User:
    discord_user: str
    hwid: str


class Monitor:
    """
    Runs the anti cheat in the background. It doesn't use the
    UI, on_log and on_finished are called from another thread.
    """

    def __init__(
        self,
        user: User,
        webhook: str | None,
        folder: LogFolder,
        input_logger: InputLogger,
        on_log: Callable[[str], None],
        on_finished: Callable[[], None],
    ):
        self.user = user
        self.webhook = webhook
        self.folder = folder
        self.input_logger = input_logger
        self.on_log = on_log
        self.on_finished = on_finished
        self.stop_event = threading.Event()
        self.macro_thread = threading.Thread(target=self.detect_macros, daemon=True)

    def start(self):
        threading.Thread(target=self.run, daemon=True).start()

    def stop(self):
        """Stop the anti cheat. on_finished is called once the last report is sent"""
        self.input_logger.stop_logging()
        self.stop_event.set()

    def is_stopping(self):
        return self.stop_event.is_set()

    # SESSION
    # ////////////////////////
    def run(self):
        self.run_step(self.track, "The Anti Cheat Stopped Because of an Error")

        self.stop_event.set()
        self.input_logger.stop()

        # The last macro warning has to be saved before the zip is created
        if self.macro_thread.is_alive():
            self.macro_thread.join()

        self.run_step(self.send_stop_report, "Could Not Create the Final Report")
        self.on_finished()

    def run_step(self, step: Callable[[], None], error_message: str):
        """An error in one step can't stop the final report from being sent"""
        try:
            step()
        except Exception as err:
            self.warn(f"{error_message}: {err}")

    def track(self):
        """Everything that happens between pressing start and stop"""
        self.input_logger.start()
        self.macro_thread.start()

        self.send_start_report()
        self.save_activity_until_stopped()

    def save_activity_until_stopped(self):
        while not self.wait_up_to(MAX_WAIT_BEFORE_SAVE):
            self.save_activity()

            if self.wait_up_to(MAX_WAIT_AFTER_SAVE):
                break

    def wait_up_to(self, max_seconds: int):
        """Wait for a random time. Returns True if the anti cheat was stopped"""
        seconds = random.randint(0, max_seconds)
        return self.stop_event.wait(seconds)

    def detect_macros(self):
        detector = MacroDetector()
        next_report = time.monotonic()
        is_stopped = False

        # Check one more time after stop is pressed, for the clicks right before it
        while not is_stopped:
            is_stopped = self.stop_event.wait(MACRO_CHECK_SECONDS)
            reason = detector.find_macro(self.input_logger.take_clicks())

            if reason is None or time.monotonic() < next_report:
                continue

            next_report = time.monotonic() + MACRO_REPORT_SECONDS
            self.report_macro(reason)

    # LOGS
    # ////////////////////////
    def log(self, message: str):
        self.on_log(f"[LOG] {message}\n")

    def warn(self, message: str):
        self.on_log(f"[WARNING] {message}\n")

    # REPORTS
    # ////////////////////////
    def send_report(self, title: str, lines: list[str], files=(), thumbnail: str = ""):
        """Send a message to the discord channel if there's a vac key"""
        if self.webhook is None:
            return

        description = "\n".join([f"**User:** {self.user.discord_user}", *lines])
        embed = build_embed(title, description, self.user.hwid, os.path.basename(thumbnail))

        try:
            file_data = {os.path.basename(path): read_file(path) for path in files}
            send_webhook(self.webhook, embed, file_data)
        except (OSError, WebhookError) as err:
            self.warn(f"Report Not Sent: {err}")

    def send_start_report(self):
        file_code = self.folder.get_new_file_code()
        programs = self.folder.create_detailed_list(file_code)

        lines = [
            "**Status:** Started VAC",
            f"**Spoofer:** {check_spoofer(self.user.hwid)}",
            f"**File Code:** {file_code}",
        ]
        self.send_report(LOG_TITLE, lines, files=[programs])

    def send_stop_report(self):
        file_code = self.folder.get_new_file_code()
        programs = self.folder.create_detailed_list(file_code)

        zip_path = self.folder.create_zip()
        self.log(f"Logs Saved to {zip_path}")

        lines = [
            "**Status:** Stopped VAC",
            f"**File Code:** {file_code}",
            "",
        ]
        for hash_type in HASH_TYPES:
            zip_hash = hash_file(zip_path, hash_type)
            lines.append(f"**ZIP {hash_type}:** {zip_hash}")

        self.send_report(LOG_TITLE, lines, files=[programs])

    def report_macro(self, reason: str):
        self.warn(f"Macro Detected: {reason} | {time.ctime()}")

        try:
            self.folder.save_macro(reason)
        except OSError as err:
            self.warn(f"Macro Not Saved: {err}")

        self.send_report(MACRO_TITLE, ["**Type:** Auto Clicker", f"**Reason:** {reason}"])

    def save_activity(self):
        """Save and send the running programs and a screenshot"""
        file_code = self.folder.get_new_file_code()

        try:
            programs = self.folder.create_program_list(file_code)
        except OSError as err:
            self.warn(f"Programs Not Saved: {err}")
            return

        # The list can take a while. Don't take a screenshot if stop was pressed
        if self.is_stopping():
            return

        screenshot = self.save_screenshot(file_code)
        if screenshot is None:
            lines = [f"**File Code:** {file_code}", "**Screenshot:** Failed"]
            self.send_report(LOG_TITLE, lines, files=[programs])
            return

        self.log(f"Image/File Saved {os.path.basename(screenshot)} | {time.ctime()}")
        self.send_report(
            LOG_TITLE,
            [f"**File Code:** {file_code}"],
            files=[programs, screenshot],
            thumbnail=screenshot,
        )

    def save_screenshot(self, file_code: str):
        """Returns None if it failed. Windows doesn't allow it while the computer is locked"""
        try:
            return self.folder.create_screenshot(file_code)
        except OSError as err:
            self.warn(f"Image Not Saved: {err}")
            return None
