"""Tests for the program. Run from the root of the repository:

    python -m unittest discover -s tests

The Windows only packages (wmi, pywin32), the input hooks (pynput) and the
screenshot are replaced with stubs, so these tests also run on Linux. Nothing
is sent to Discord.
"""

import base64
import hashlib
import json
import os
import random
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.dont_write_bytecode = True

REPOSITORY_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROGRAM_DIR = os.path.join(REPOSITORY_DIR, "Anti Cheat Program")
sys.path.insert(0, PROGRAM_DIR)

for module_name in ("wmi", "pythoncom", "pynput"):
    sys.modules[module_name] = mock.MagicMock()

sys.modules["wmi"].WMI.side_effect = OSError("not on Windows")

import psutil
import requests
from PIL import Image
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication

import main
from global_functions import (
    click_timing,
    hashing,
    input_logger,
    log_folder,
    monitor,
    storage,
    system_info,
    webhooks,
    windows,
)
from global_functions.input_logger import InputLogger
from global_functions.webhooks import WebhookError, decode_vac_key, encode_vac_key

WEBHOOK = "https://discord.com/api/webhooks/123/abc-DEF_4"
UUID_OUTPUT = "UUID        \r\r\n12345678-ABCD-1234-ABCD-1234567890AB  \r\r\n\r\r\n"
WAIT_TIMEOUT = 20


def create_response(status=204, headers=None):
    return types.SimpleNamespace(status_code=status, ok=status < 400, headers=headers or {})


class TemporaryFolderTestCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.temp_dir = folder.name

    def patch(self, target, name, *args, **kwargs):
        patcher = mock.patch.object(target, name, *args, **kwargs)
        self.addCleanup(patcher.stop)

        return patcher.start()


class VacKeyTests(unittest.TestCase):
    def test_round_trip(self):
        vac_key = encode_vac_key(f" {WEBHOOK}\n")
        self.assertEqual(decode_vac_key(vac_key), WEBHOOK)

    def test_invalid_keys(self):
        other_website = base64.b64encode(b"https://example.com/api/webhooks/1/a").decode()

        for key in ("", "Enter VAC Key", "é", "abc", other_website):
            with self.subTest(key=key):
                self.assertIsNone(decode_vac_key(key))

    def test_only_encodes_webhooks(self):
        invalid_urls = (
            "",
            "é",
            "http://discord.com/api/webhooks/1/a",
            "https://discord.com.evil.com/api/webhooks/1/a",
            encode_vac_key(WEBHOOK),
        )

        for url in invalid_urls:
            with self.subTest(url=url), self.assertRaises(ValueError):
                encode_vac_key(url)


class WebhookTests(TemporaryFolderTestCase):
    def setUp(self):
        super().setUp()
        self.post = self.patch(requests, "post", return_value=create_response())
        self.embed = webhooks.build_embed("Title", "Text", "HWID", "a.png")

    def test_sends_one_message_with_the_files(self):
        webhooks.send_webhook(WEBHOOK, self.embed, {"a.txt": b"1", "a.png": b"2"})
        self.post.assert_called_once()

        request = self.post.call_args.kwargs
        payload = json.loads(request["data"]["payload_json"])
        self.assertEqual(payload["embeds"][0]["thumbnail"]["url"], "attachment://a.png")

        expected_files = {"files[0]": ("a.txt", b"1"), "files[1]": ("a.png", b"2")}
        self.assertEqual(request["files"], expected_files)

    def test_errors_do_not_contain_the_webhook(self):
        self.post.side_effect = requests.ConnectionError(WEBHOOK)

        with self.assertRaises(WebhookError) as error:
            webhooks.send_webhook(WEBHOOK, self.embed)

        self.assertNotIn("abc-DEF_4", str(error.exception))

    def test_bad_status(self):
        for status in (400, 404, 413, 500):
            self.post.return_value = create_response(status)

            with self.subTest(status=status), self.assertRaises(WebhookError):
                webhooks.send_webhook(WEBHOOK, self.embed)

    def test_retries_when_rate_limited(self):
        sleep = self.patch(time, "sleep")
        rate_limited = create_response(429, {"Retry-After": "2"})
        self.post.side_effect = [rate_limited, create_response()]

        webhooks.send_webhook(WEBHOOK, self.embed)
        sleep.assert_called_once_with(2.0)

    def test_stops_retrying(self):
        self.patch(time, "sleep")
        self.post.return_value = create_response(429, {"Retry-After": "soon"})

        with self.assertRaises(WebhookError):
            webhooks.send_webhook(WEBHOOK, self.embed)

        self.assertEqual(self.post.call_count, webhooks.MAX_ATTEMPTS)


class SystemInfoTests(TemporaryFolderTestCase):
    def test_parse_uuid(self):
        self.assertEqual(windows.parse_uuid(UUID_OUTPUT), "12345678ABCD1234ABCD1234567890AB")
        self.assertIsNone(windows.parse_uuid("UUID"))

    def test_hwid_is_not_available(self):
        self.patch(system_info, "run_command", return_value=None)
        self.assertEqual(system_info.get_hwid(), "Unknown")

    def test_spoofer(self):
        self.assertEqual(system_info.check_spoofer("12345678"), "None")

        # A lot of normal motherboards have an ID like this too
        reason = system_info.check_spoofer("00000000000000000000AC1F6B123456")
        self.assertIn("normal for some motherboards", reason)

    def test_closed_process(self):
        process = mock.Mock(pid=5)

        for name in ("name", "status", "create_time", "cwd", "exe"):
            getattr(process, name).side_effect = psutil.NoSuchProcess(5)

        details = system_info.format_process(1, process)
        self.assertIn("Process 1: Unknown\nProcess ID: 5", details)


class HashTests(TemporaryFolderTestCase):
    def test_results(self):
        matching = hashing.format_hash_results("a", "abcd", " ABCD\n")
        self.assertIn("Not Edited", matching)

        different = hashing.format_hash_results("a", "abcd", "abce")
        self.assertIn("File Status: Edited", different)

        nothing_entered = hashing.format_hash_results("a", "abcd", "")
        self.assertIn("Not Compared", nothing_entered)

    def test_hash_file(self):
        path = os.path.join(self.temp_dir, "file")
        data = b"versa" * hashing.BLOCK_SIZE

        with open(path, "wb") as file:
            file.write(data)

        self.assertEqual(hashing.hash_file(path, "MD5 Hash"), hashlib.md5(data).hexdigest())


class StorageTests(TemporaryFolderTestCase):
    def test_safe_name(self):
        self.assertEqual(storage.safe_name("tristan#2230"), "tristan_2230")
        self.assertEqual(storage.safe_name("../../etc"), "etc")
        self.assertEqual(storage.safe_name("日本"), "user")

    def test_discord_user(self):
        data_file = os.path.join(self.temp_dir, "data", "data.json")
        self.assertEqual(storage.load_discord_user(data_file), "")

        storage.save_discord_user(data_file, "me")
        self.assertEqual(storage.load_discord_user(data_file), "me")

    def test_corrupt_data_file(self):
        data_file = os.path.join(self.temp_dir, "data.json")

        for content in ("", "[]", "{}", "not json"):
            with open(data_file, "w") as file:
                file.write(content)

            with self.subTest(content=content):
                self.assertEqual(storage.load_discord_user(data_file), "")


class LogFolderTests(TemporaryFolderTestCase):
    def setUp(self):
        super().setUp()
        self.patch(psutil, "cpu_percent", return_value=[1.0])
        self.folder = log_folder.LogFolder(self.temp_dir, "me/you: #1", "HWID1")

    def test_detailed_list(self):
        process = mock.Mock(pid=5)
        process.name.return_value = "プログラム.exe"
        process.create_time.return_value = 0
        self.patch(psutil, "process_iter", return_value=[process])

        path = self.folder.create_detailed_list("ABC")
        with open(path, encoding="utf-8") as file:
            text = file.read()

        for expected in (
            "User: me/you: #1",
            "File Code: ABC",
            "プログラム.exe",
            "Total RAM Installed",
        ):
            self.assertIn(expected, text)

        is_writable = os.stat(path).st_mode & 0o222
        self.assertFalse(is_writable)

    def test_names_that_are_not_valid_text(self):
        """Windows allows half of a surrogate pair in the name of a file"""
        process = mock.Mock(pid=5)
        process.name.return_value = "\ud800.exe"
        process.create_time.return_value = 0
        self.patch(psutil, "process_iter", return_value=[process])

        path = self.folder.create_detailed_list("ABC")
        self.assertGreater(os.path.getsize(path), 0)

    def test_macros_are_saved(self):
        self.folder.save_macro("first")
        path = self.folder.save_macro("second")

        with open(path, encoding="utf-8") as file:
            lines = file.read().splitlines()

        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[1].endswith("second"))

    def test_zip(self):
        self.folder.create_input_log()
        zip_path = self.folder.create_zip()

        self.assertTrue(os.path.basename(zip_path).startswith("me_you_1_"))
        self.assertGreater(os.path.getsize(zip_path), 0)

    def test_large_screenshots_are_made_smaller(self):
        path = os.path.join(self.temp_dir, "a.png")
        image = Image.effect_noise((400, 200), 100)
        self.patch(log_folder, "MAX_SCREENSHOT_SIZE", 30_000)
        log_folder.save_screenshot(image, path)

        self.assertLessEqual(os.path.getsize(path), 30_000)
        with Image.open(path) as saved:
            self.assertEqual(saved.width, saved.height * 2)

    def test_file_codes_are_not_reused(self):
        open(self.folder.get_programs_path("AAA"), "w").close()
        self.patch(log_folder, "generate_code", side_effect=["AAA", "BBB"])

        self.assertEqual(self.folder.get_new_file_code(), "BBB")


class InputLoggerTests(TemporaryFolderTestCase):
    def setUp(self):
        super().setUp()
        self.log_path = os.path.join(self.temp_dir, "logs.txt")
        self.input_logger = InputLogger(self.log_path)

    def test_only_logs_while_running(self):
        self.input_logger.on_press("before")
        self.input_logger.start()
        self.input_logger.on_press("while running")
        self.input_logger.stop()
        self.input_logger.on_press("after")

        with open(self.log_path) as file:
            lines = file.read().splitlines()

        self.assertEqual(len(lines), 1)
        self.assertIn("while running", lines[0])

    def test_stopping_before_it_has_started(self):
        """The user can press stop before the other thread has started the logger"""
        self.input_logger.stop()
        self.input_logger.start()
        self.input_logger.on_press("after")

        self.assertEqual(self.input_logger.listeners, [])
        self.assertEqual(os.path.getsize(self.log_path), 0)

    def test_waits_for_the_listeners(self):
        """A listener that hasn't started yet ignores stop(), and would keep running"""
        self.input_logger.start()
        self.addCleanup(self.input_logger.stop)

        for listener in self.input_logger.listeners:
            listener.wait.assert_called()

    def test_uses_a_precise_clock(self):
        """Until Python 3.13, time.monotonic() only changes every 15.625 ms on Windows"""
        now = 0
        self.patch(input_logger.time, "perf_counter", side_effect=lambda: now)
        self.patch(input_logger.time, "monotonic", side_effect=lambda: now // 0.015625 * 0.015625)
        self.input_logger.start()
        self.addCleanup(self.input_logger.stop)

        for _ in range(60):
            now += 0.1
            self.input_logger.on_click(1, 2, "left", True)

        clicks = self.input_logger.take_clicks()
        self.assertIsNotNone(click_timing.MacroDetector().find_macro(clicks))

    def test_clicks_are_counted_once(self):
        self.input_logger.start()
        self.addCleanup(self.input_logger.stop)

        self.input_logger.on_click(1, 2, "left", True)
        self.input_logger.on_click(1, 2, "left", False)

        buttons = [button for button, _ in self.input_logger.take_clicks()]
        self.assertEqual(buttons, ["left"])
        self.assertEqual(self.input_logger.take_clicks(), [])


class ClickTimingTests(unittest.TestCase):
    def find_macro(self, intervals):
        """Click after every interval and return what was found"""
        clicks = []
        click_time = 0

        for interval in intervals:
            click_time += interval
            clicks.append(("left", click_time))

        return click_timing.MacroDetector().find_macro(clicks)

    def test_auto_clickers(self):
        self.assertIn("every 100 milliseconds", self.find_macro([0.1] * 60))
        self.assertIn("30 clicks per second", self.find_macro([0.03, 0.036] * 200))

    def test_fifty_even_clicks_are_enough(self):
        self.assertIsNone(self.find_macro([0.1] * 49))
        self.assertIsNotNone(self.find_macro([0.1] * 50))

    def test_fast_auto_clickers_are_not_seen_as_bounces(self):
        for seed in range(50):
            random_numbers = random.Random(seed)
            intervals = [random_numbers.uniform(0.02, 0.0249) for _ in range(600)]

            with self.subTest(seed=seed):
                self.assertIn("clicks per second", self.find_macro(intervals))

    def test_two_buttons_are_separate(self):
        clicks = [("left", 0.1 * index) for index in range(30)]
        clicks += [("right", 0.1 * index) for index in range(30)]

        self.assertIsNone(click_timing.MacroDetector().find_macro(clicks))

    def test_people_are_not_accused(self):
        """Ten minutes of clicking at different speeds, with a mouse that bounces"""
        for seed in range(100):
            random_numbers = random.Random(seed)
            average = 1 / random_numbers.uniform(1, 20)
            variation = random_numbers.uniform(0.04, 0.35)
            intervals = []

            while len(intervals) < 600 / average:
                interval = random_numbers.gauss(average, average * variation)
                intervals.append(max(interval, average * 0.4))

                if random_numbers.random() < 0.1:
                    intervals.append(random_numbers.uniform(0.002, 0.02))

            with self.subTest(seed=seed):
                self.assertIsNone(self.find_macro(intervals))


class MainWindowTests(TemporaryFolderTestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        super().setUp()
        self.data_file = os.path.join(self.temp_dir, "data", "data.json")

        self.patch(main, "BASE_DIR", self.temp_dir)
        self.patch(main, "DATA_FILE", self.data_file)
        self.patch(monitor.random, "randint", return_value=0)
        self.patch(log_folder, "take_screenshot", side_effect=self.create_empty_file)
        self.patch(psutil, "cpu_percent", return_value=[1.0])
        self.send_webhook = self.patch(monitor, "send_webhook")

        self.window = main.MainWindow()
        self.addCleanup(self.window.deleteLater)

    @staticmethod
    def create_empty_file(path):
        open(path, "w").close()

    def wait_for(self, condition):
        """Process the UI events until the condition is true"""
        end = time.time() + WAIT_TIMEOUT

        while not condition():
            self.assertLess(time.time(), end, self.get_logs())
            self.app.processEvents()
            time.sleep(0.01)

    def get_logs(self):
        return self.window.ui.ac_logs_1.toPlainText()

    def get_reports(self):
        embeds = [call.args[1] for call in self.send_webhook.call_args_list]
        return [embed["description"] for embed in embeds]

    def enter_user_and_key(self):
        self.window.discord_user_input.setText("me")
        self.window.vac_key_input.setText(encode_vac_key(WEBHOOK))

    def test_menu(self):
        ui = self.window.ui

        for button, page in self.window.get_menu_pages().items():
            button.click()
            self.assertIs(ui.stackedWidget.currentWidget(), page)
            self.assertEqual(self.get_selected_buttons(), [button])

    def get_selected_buttons(self):
        """The menu buttons with the red line next to them"""
        return [
            button
            for button in self.window.get_menu_pages()
            if main.UIFunctions.is_selected(button.styleSheet())
        ]

    def test_home_opens_the_anti_cheat(self):
        ui = self.window.ui
        ui.button_open_anti_cheat.click()

        self.assertIs(ui.stackedWidget.currentWidget(), ui.anti_cheat_1)
        self.assertEqual(self.get_selected_buttons(), [ui.btn_widgets])

    def test_start_requires_a_user(self):
        self.window.start()

        self.assertIsNone(self.window.monitor)
        self.assertEqual(os.listdir(self.temp_dir), [])

    def test_start_and_stop_twice(self):
        self.enter_user_and_key()

        for _ in range(2):
            self.send_webhook.reset_mock()
            self.window.start()
            self.wait_for(lambda: self.send_webhook.call_count >= 2)
            self.window.stop()
            self.wait_for(lambda: self.window.monitor is None)

            reports = self.get_reports()
            self.assertIn("Started VAC", reports[0])
            self.assertIn("Stopped VAC", reports[-1])
            self.assertIn("**ZIP SHA-256 Hash:**", reports[-1])

            activity_files = self.send_webhook.call_args_list[1].args[2]
            extensions = {os.path.splitext(name)[1] for name in activity_files}
            self.assertEqual(extensions, {".txt", ".png"})

        self.assertEqual(storage.load_discord_user(self.data_file), "me")

    def test_network_errors_do_not_stop_the_anti_cheat(self):
        self.send_webhook.side_effect = WebhookError("Could not reach Discord")
        self.enter_user_and_key()
        self.window.start()
        self.wait_for(lambda: self.send_webhook.call_count >= 3)

        self.window.close()
        self.assertTrue(self.window.isVisible())

        self.wait_for(lambda: not self.window.isVisible())
        self.assertIn("Report Not Sent", self.get_logs())

    def test_errors_still_send_the_final_report(self):
        self.patch(monitor.Monitor, "save_activity", side_effect=RuntimeError("broken"))
        self.enter_user_and_key()

        self.window.start()
        self.wait_for(lambda: self.window.monitor is None)

        self.assertIn("Stopped Because of an Error: broken", self.get_logs())
        self.assertIn("Stopped VAC", self.get_reports()[-1])

    def test_macro_report(self):
        self.enter_user_and_key()
        user = monitor.User("me", "HWID1")
        anti_cheat = self.window.create_monitor(user, WEBHOOK)
        self.addCleanup(anti_cheat.input_logger.stop)
        # The second check happens right after the first one, so it isn't reported again
        clicks = [("left", 0.1 * index) for index in range(60)]
        self.patch(anti_cheat.input_logger, "take_clicks", side_effect=[clicks[:55], clicks[55:]])
        self.patch(anti_cheat.stop_event, "wait", side_effect=[False, True])
        anti_cheat.detect_macros()

        [report] = self.get_reports()
        self.assertIn("**Reason:** A click every 100 milliseconds", report)

    def test_macro_right_before_stopping(self):
        self.enter_user_and_key()
        self.window.start()
        self.wait_for(lambda: self.send_webhook.call_count >= 1)

        clicks = [("left", 0.1 * index) for index in range(60)]
        self.window.monitor.input_logger.clicks.extend(clicks)
        self.window.stop()
        self.wait_for(lambda: self.window.monitor is None)

        reports = self.get_reports()
        self.assertIn("Auto Clicker", "".join(reports[:-1]))
        self.assertIn("Stopped VAC", reports[-1])

    def test_no_screenshot_after_stopping(self):
        self.enter_user_and_key()
        anti_cheat = self.window.create_monitor(monitor.User("me", "HWID1"), WEBHOOK)
        self.addCleanup(anti_cheat.input_logger.stop)

        # The user presses stop while the list of programs is created
        self.patch(
            anti_cheat.folder,
            "create_program_list",
            side_effect=lambda _: anti_cheat.stop(),
        )
        anti_cheat.save_activity()

        log_folder.take_screenshot.assert_not_called()
        self.send_webhook.assert_not_called()

    def test_failed_screenshots_still_send_the_programs(self):
        """Windows doesn't allow screenshots while the computer is locked"""
        log_folder.take_screenshot.side_effect = OSError("screen grab failed")
        self.enter_user_and_key()
        anti_cheat = self.window.create_monitor(monitor.User("me", "HWID1"), WEBHOOK)
        self.addCleanup(anti_cheat.input_logger.stop)
        anti_cheat.save_activity()

        [report] = self.get_reports()
        self.assertIn("**Screenshot:** Failed", report)
        self.assertEqual(len(self.send_webhook.call_args.args[2]), 1)

    def test_user_is_a_single_short_line(self):
        self.window.discord_user_input.setText(" me \n**Status:** fake " + "a" * 5000)
        user = self.window.get_discord_user()

        self.assertTrue(user.startswith("me **Status:** fake a"))
        self.assertEqual(len(user), main.MAX_USER_LENGTH)

    def test_resizing_does_not_move_the_other_side(self):
        """A mouse event that didn't move can't change the size of the window"""
        self.window.show()
        event = mock.Mock()
        event.pos.return_value = QPoint(0, 0)

        for grip, resize in (
            (self.window.top_grip, "resize_top"),
            (self.window.left_grip, "resize_left"),
        ):
            before = self.window.geometry()
            getattr(grip, resize)(event)
            self.assertEqual(self.window.geometry(), before)

    def test_restoring_does_not_change_the_size(self):
        before = self.window.size()
        self.window.ui.maximizeRestoreAppBtn.click()
        self.window.ui.maximizeRestoreAppBtn.click()
        self.assertEqual(self.window.size(), before)

    def test_uploaded_logs_keep_their_extension(self):
        """Discord names can have 32 characters"""
        path = os.path.join(self.temp_dir, f"{'a' * 32}_2026.01.01_ABC.zip")
        self.create_empty_file(path)
        send_webhook = self.patch(main, "send_webhook")

        self.window.upload_logs(WEBHOOK, "a" * 32, path)

        [upload_name] = send_webhook.call_args.args[2]
        self.assertTrue(upload_name.endswith(".zip"))

    def test_hash_type_is_required(self):
        self.window.select_file_to_hash()

        result = self.window.ui.hash_file_result_1.toPlainText()
        self.assertEqual(result, "Select a hash type first")

    def test_hash_missing_file(self):
        missing_path = os.path.join(self.temp_dir, "missing")
        self.window.show_file_hash(missing_path, "MD5 Hash", "")

        result = self.window.ui.hash_file_result_1.toPlainText()
        self.assertIn("Could not read the file", result)

    def test_key_generator(self):
        warning = self.patch(main.QMessageBox, "warning")
        webhook_input = self.window.webhook_input

        webhook_input.setPlainText("é")
        self.window.generate_vac_key()
        warning.assert_called_once()

        webhook_input.setPlainText(WEBHOOK)
        self.window.generate_vac_key()
        self.assertEqual(decode_vac_key(webhook_input.toPlainText()), WEBHOOK)


if __name__ == "__main__":
    unittest.main()
