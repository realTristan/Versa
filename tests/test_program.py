"""Tests for the program. Run from the root of the repository:

    python -m unittest discover -s tests

The Windows only packages (wmi, pywin32), the input hooks (pynput) and the
screenshot are replaced with stubs, so these tests also run on Linux. Nothing
is sent to Discord.
"""
import base64, hashlib, json, os, sys, tempfile, time, types, unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.dont_write_bytecode = True
PROGRAM_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Anti Cheat Program")
sys.path.insert(0, PROGRAM_DIR)

stubs = {name: mock.MagicMock() for name in ("wmi", "pythoncom", "pynput")}
sys.modules.update(stubs)
stubs["wmi"].WMI.side_effect = OSError("not on Windows")

import psutil, requests
from PySide6.QtWidgets import QApplication
import main
from global_functions import DiscordWebhooks, GlobalFunctions, WebhookError, _global_, decode_vac_key, encode_vac_key, safe_name

WEBHOOK = "https://discord.com/api/webhooks/123/abc-DEF_4"
UUID_OUTPUT = "UUID                                  \r\r\n12345678-ABCD-1234-ABCD-1234567890AB  \r\r\n\r\r\n"


def response(status=204, headers=None):
    return types.SimpleNamespace(status_code=status, ok=status < 400, headers=headers or {})


class VacKeyTests(unittest.TestCase):
    def test_round_trip(self):
        self.assertEqual(decode_vac_key(encode_vac_key(f" {WEBHOOK}\n")), WEBHOOK)

    def test_invalid_keys(self):
        for key in ("", "Enter VAC Key", "é", "abc", base64.b64encode(b"https://example.com/api/webhooks/1/a").decode()):
            self.assertIsNone(decode_vac_key(key), key)

    def test_only_encodes_webhooks(self):
        for url in ("", "é", "http://discord.com/api/webhooks/1/a", "https://discord.com.evil.com/api/webhooks/1/a", encode_vac_key(WEBHOOK)):
            with self.assertRaises(ValueError):
                encode_vac_key(url)


class WebhookTests(unittest.TestCase):
    def test_sends_one_message_with_the_files(self):
        with mock.patch.object(requests, "post", return_value=response()) as post:
            DiscordWebhooks.send(WEBHOOK, "Title", "Text", "HWID", "a.png", {"a.txt": b"1", "a.png": b"2"})
        embed = json.loads(post.call_args.kwargs["data"]["payload_json"])["embeds"][0]
        self.assertEqual(embed["thumbnail"]["url"], "attachment://a.png")
        self.assertEqual(post.call_args.kwargs["files"], {"files[0]": ("a.txt", b"1"), "files[1]": ("a.png", b"2")})
        post.assert_called_once()

    def test_errors_do_not_contain_the_webhook(self):
        with mock.patch.object(requests, "post", side_effect=requests.ConnectionError(WEBHOOK)):
            with self.assertRaises(WebhookError) as err:
                DiscordWebhooks.send(WEBHOOK, "Title")
        self.assertNotIn("abc-DEF_4", str(err.exception))

    def test_bad_status(self):
        for status in (400, 404, 413, 500):
            with mock.patch.object(requests, "post", return_value=response(status)), self.assertRaises(WebhookError):
                DiscordWebhooks.send(WEBHOOK, "Title")

    def test_retries_when_rate_limited(self):
        with mock.patch.object(requests, "post", side_effect=[response(429, {"Retry-After": "2"}), response()]), mock.patch.object(time, "sleep") as sleep:
            DiscordWebhooks.send(WEBHOOK, "Title")
        sleep.assert_called_once_with(2.0)


class GlobalFunctionsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.functions = GlobalFunctions(folder.name)
        self.functions.start_session("me/you: #1", "HWID1")

    def test_safe_name(self):
        self.assertEqual(safe_name("tristan#2230"), "tristan_2230")
        self.assertEqual(safe_name("../../etc"), "etc")
        self.assertEqual(safe_name("日本"), "user")

    def test_hwid(self):
        self.assertEqual(_global_.parse_uuid(UUID_OUTPUT), "12345678ABCD1234ABCD1234567890AB")
        self.assertIsNone(_global_.parse_uuid("UUID"))
        with mock.patch.object(_global_, "run_command", return_value=None):
            self.assertEqual(self.functions.get_hwid(), "Unknown")

    def test_spoofer(self):
        self.assertEqual(self.functions.check_spoofer("0000000012"), "HWID")
        self.assertEqual(self.functions.check_spoofer("12345678"), "None")

    def test_hash_results(self):
        self.assertIn("Not Edited", self.functions.hash_results("a", "abcd", " ABCD\n"))
        self.assertIn("File Status: Edited", self.functions.hash_results("a", "abcd", "abce"))
        self.assertIn("Not Compared", self.functions.hash_results("a", "abcd", ""))

    def test_closed_process(self):
        closed = mock.Mock(pid=5)
        for name in ("name", "status", "create_time", "cwd", "exe"):
            getattr(closed, name).side_effect = psutil.NoSuchProcess(5)
        self.assertIn("Process 1: Unknown\nProcess ID: 5", self.functions.process_details(1, closed))

    def test_report_files(self):
        proc = mock.Mock(pid=5)
        proc.name.return_value = "プログラム.exe"
        proc.create_time.return_value = 0
        with mock.patch.object(psutil, "process_iter", return_value=[proc]):
            log_file = self.functions.create_psutil_logs()
        with open(log_file, encoding="utf-8") as f:
            text = f.read()
        self.assertIn("User: me/you: #1", text)
        self.assertIn("プログラム.exe", text)
        self.assertIn(f"File Code: {self.functions.file_code(log_file)}", text)
        self.assertFalse(os.stat(log_file).st_mode & 0o222)

    def test_zip_and_hash(self):
        self.functions.create_logs_file()
        zip_file = self.functions.create_zip_file()
        with open(zip_file, "rb") as f:
            expected = hashlib.md5(f.read()).hexdigest()
        self.assertEqual(self.functions.hash_file_data(zip_file, hashlib.md5()), expected)

    def test_file_ids_are_not_reused(self):
        with mock.patch.object(self.functions, "generate_random_string", side_effect=["AAA", "BBB"]):
            open(self.functions.programs_file("AAA"), "w").close()
            self.assertEqual(self.functions.new_file_id(), "BBB")


class MainWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        screenshot = mock.Mock()
        screenshot.save.side_effect = lambda path: open(path, "wb").close()
        for patch in (
            mock.patch.object(main, "BASE_DIR", self.folder),
            mock.patch.object(main, "DATA_FILE", os.path.join(self.folder, "data", "data.json")),
            mock.patch.object(main.random, "randint", return_value=0),
            mock.patch("PIL.ImageGrab.grab", return_value=screenshot),
            mock.patch.object(psutil, "cpu_percent", return_value=[1.0]),
            mock.patch.object(DiscordWebhooks, "send"),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        self.window = main.MainWindow()
        self.addCleanup(self.window.deleteLater)

    # // Process the UI events until the condition is true
    def wait_for(self, condition):
        end = time.time() + 20
        while not condition():
            self.assertLess(time.time(), end, self.window.ui.ac_logs_1.toPlainText())
            self.app.processEvents()
            time.sleep(0.01)

    def titles(self):
        return [call.kwargs["description"] for call in DiscordWebhooks.send.call_args_list]

    def test_start_requires_a_user(self):
        self.window.start()
        self.assertIsNone(self.window.session_thread)
        self.assertEqual(os.listdir(self.folder), [])

    def test_start_and_stop_twice(self):
        self.window.ui.enter_disc_webhook_2.setPlainText("me")
        self.window.ui.enter_disc_webhook_1.setPlainText(encode_vac_key(WEBHOOK))
        for _ in range(2):
            DiscordWebhooks.send.reset_mock()
            self.window.start()
            self.wait_for(lambda: DiscordWebhooks.send.call_count >= 2)
            self.window.on_press("a")
            self.window.stop()
            self.window.on_press("b")
            self.wait_for(lambda: self.window.session_thread is None)
            reports = self.titles()
            self.assertIn("Started VAC", reports[0])
            self.assertIn("Stopped VAC", reports[-1])
            files = DiscordWebhooks.send.call_args_list[1].kwargs["files"]
            self.assertTrue(any(name.endswith(".png") for name in files))
        folder = self.window.GlobalFunctions.folder
        with open(os.path.join(folder, next(f for f in os.listdir(folder) if f.endswith("_logs.txt")))) as f:
            text = f.read()
        self.assertIn(": a\n", text)
        self.assertNotIn(": b\n", text)
        self.assertEqual(main.load_discord_user(), "me")

    def test_network_errors_do_not_stop_the_session(self):
        DiscordWebhooks.send.side_effect = WebhookError("Could not reach Discord")
        self.window.ui.enter_disc_webhook_2.setPlainText("me")
        self.window.ui.enter_disc_webhook_1.setPlainText(encode_vac_key(WEBHOOK))
        self.window.start()
        self.wait_for(lambda: DiscordWebhooks.send.call_count >= 3)
        self.window.close()
        self.assertTrue(self.window.isVisible())
        self.wait_for(lambda: not self.window.isVisible())
        self.assertIn("Report Not Sent", self.window.ui.ac_logs_1.toPlainText())

    def test_clicks_are_counted_once(self):
        self.window.on_click(1, 2, "left", True)
        self.assertEqual(self.window.click_counter, 0)
        self.window.running = True
        self.window.on_click(1, 2, "left", True)
        self.window.on_click(1, 2, "left", False)
        self.assertEqual(self.window.click_counter, 1)
        self.window.running = False

    def test_hash_type_is_required(self):
        self.window.hash_dialog()
        self.assertEqual(self.window.ui.hash_file_result_1.toPlainText(), "Select a hash type first")

    def test_hash_file(self):
        self.window.hash_file(os.path.join(self.folder, "missing"), hashlib.md5(), "")
        self.assertIn("Could not read the file", self.window.ui.hash_file_result_1.toPlainText())

    def test_key_generator(self):
        field = self.window.ui.enter_disc_webhook_3
        field.setPlainText("é")
        with mock.patch.object(main.QMessageBox, "warning") as warning:
            self.window.key_generator()
        warning.assert_called_once()
        field.setPlainText(WEBHOOK)
        self.window.key_generator()
        self.assertEqual(decode_vac_key(field.toPlainText()), WEBHOOK)

    def test_corrupt_data_file(self):
        os.makedirs(os.path.dirname(main.DATA_FILE))
        for content in ("", "[]", "{}", "not json"):
            with open(main.DATA_FILE, "w") as f:
                f.write(content)
            self.assertEqual(main.load_discord_user(), "")


if __name__ == "__main__":
    unittest.main()
