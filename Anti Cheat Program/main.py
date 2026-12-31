import hashlib, json, logging, os, random, sys, threading, time
from datetime import datetime
from pynput import keyboard, mouse
from PySide6.QtCore import QDir, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QFileDialog, QMainWindow, QMessageBox
from global_functions import DiscordWebhooks, GlobalFunctions, WebhookError, decode_vac_key, encode_vac_key, safe_name
from modules import Settings, UIFunctions, Ui_MainWindow

# // The data, images and logs are kept next to the program
BASE_DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
DATA_FILE = os.path.join(BASE_DIR, "data", "data.json")

# // How many clicks per second is considered an auto clicker
MACRO_CLICKS_PER_SECOND = 15

HASH_TYPES = {
    "MD5 Hash": hashlib.md5,
    "SHA-1 Hash": hashlib.sha1,
    "SHA-256 Hash": hashlib.sha256
}

# // Writes the key and mouse logs to a file while the anti cheat is running
input_logger = logging.getLogger("versa.input")
input_logger.setLevel(logging.INFO)
input_logger.propagate = False


# // The discord user that was last entered
def load_discord_user():
    try:
        with open(DATA_FILE, encoding="utf-8") as f:
            return str(json.load(f)["id"])
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def save_discord_user(discord_user: str):
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump({"id": discord_user}, f, indent=4)


def read_file(path: str):
    with open(path, "rb") as f:
        return f.read()


class MainWindow(QMainWindow):
    # // The anti cheat runs in other threads. Qt widgets can only be used from the
    # // main thread, so the threads send these signals to update the UI
    log_message = Signal(str)
    hash_result = Signal(str)
    session_finished = Signal()

    def __init__(self):
        QMainWindow.__init__(self)

        # WIDGETS
        # ////////////////////////
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.widgets = self.ui

        # PRIMARY VARIABLES
        # ////////////////////
        self.GlobalFunctions = GlobalFunctions(BASE_DIR)
        self.running = False  # Whether the anti cheat is running
        self.closing = False  # Whether to close the program once the anti cheat has stopped
        self.session_thread = None
        self.stop_event = threading.Event()
        self.click_counter = 0  # Checking how many clicks an user does (macro detection)
        self.hwid = self.GlobalFunctions.get_hwid()  # User Hardware ID
        self.spoofer = self.GlobalFunctions.check_spoofer(self.hwid)  # Check for spoofer
        self.discord_user = ""
        self.webhook = None  # The webhook url from the vac key

        # INPUT FIELDS
        # //////////////////////////
        for field in (
            self.widgets.enter_disc_webhook_1, self.widgets.enter_disc_webhook_2,
            self.widgets.enter_disc_webhook_3, self.widgets.enter_hash_code_1
        ):
            # // Show the text from the ui file as a hint instead of as real input
            field.setPlaceholderText(field.toPlainText())
            field.setPlainText("")
        self.widgets.enter_disc_webhook_2.setPlainText(load_discord_user())

        # SETTING UP APPLICATION
        # ///////////////////////////////////////////////////////////////
        Settings.ENABLE_CUSTOM_TITLE_BAR = True

        # Window Title
        self.setWindowTitle("Versa AC - Advanced Gaming Anti Cheat")
        self.widgets.titleRightInfo.setText("Versa AC - Advanced Gaming Anti Cheat")
        self.widgets.toggleButton.clicked.connect(lambda: UIFunctions.toggleMenu(self, True))
        UIFunctions.uiDefinitions(self)

        # Home Buttons
        self.widgets.btn_home.clicked.connect(self.button_click)
        self.widgets.btn_widgets.clicked.connect(self.button_click)
        self.widgets.btn_new.clicked.connect(self.button_click)

        # Start/Stop Buttons
        self.widgets.button_start_1.clicked.connect(self.start)
        self.widgets.button_stop_1.clicked.connect(self.stop)
        self.widgets.button_stop_1.setEnabled(False)

        # Log Folder Dialog and Key Generator buttons
        self.widgets.open_log_folder_1.clicked.connect(self.upload_logs_to_discord_dialog)
        self.widgets.button_start_2.clicked.connect(self.key_generator)
        self.widgets.ac_logs_1.setReadOnly(True)

        # Hash Dialog and Exit Program Buttons
        self.widgets.select_hash_file_1.clicked.connect(self.hash_dialog)
        self.widgets.closeAppBtn.clicked.connect(self.close)

        # Updates from the other threads
        self.log_message.connect(self.widgets.ac_logs_1.appendPlainText)
        self.hash_result.connect(self.widgets.hash_file_result_1.setPlainText)
        self.session_finished.connect(self.on_session_finished)

        # Widget and StyleSheet
        self.widgets.stackedWidget.setCurrentWidget(self.widgets.home)
        self.widgets.btn_home.setStyleSheet(UIFunctions.selectMenu(self.widgets.btn_home.styleSheet()))

        # Show the UI
        self.show()

    # // On Button Click
    def button_click(self):
        button = self.sender()
        buttonName = button.objectName()
        button_names = {
            "btn_home": self.widgets.home,
            "btn_widgets": self.widgets.anti_cheat_1,
            "btn_new": self.widgets.new_page
        }
        # // Set the button style, resetting it first so that it isn't added twice
        self.widgets.stackedWidget.setCurrentWidget(button_names[buttonName])
        UIFunctions.resetStyle(self, buttonName)
        button.setStyleSheet(UIFunctions.selectMenu(UIFunctions.deselectMenu(button.styleSheet())))

    # // Resize the UI Event
    def resizeEvent(self, _):
        UIFunctions.resize_grips(self)

    # // Mouse Press Event
    def mousePressEvent(self, event):
        self.dragPos = event.globalPosition().toPoint()

    # // Called however the program is closed. If the anti cheat is running, stop
    # // it and close once the last report is sent. Closing again skips the wait
    def closeEvent(self, event):
        if self.session_thread is None or self.closing:
            return event.accept()
        event.ignore()
        self.closing = True
        self.log_message.emit("Sending the final report before closing. Close again to skip it.")
        self.stop()

    # // Function to generate key
    def key_generator(self):
        try:
            vac_key = encode_vac_key(self.widgets.enter_disc_webhook_3.toPlainText())
        except ValueError:
            return QMessageBox.warning(self, "VAC Key Generator", "Enter a Discord webhook URL (https://discord.com/api/webhooks/...)")
        self.widgets.enter_disc_webhook_3.setPlainText(vac_key)

    # // Function to select a file, returns None when the dialog is cancelled
    def select_file(self, title: str):
        dialog = QFileDialog(self, title)
        dialog.setFileMode(QFileDialog.ExistingFile)
        dialog.setFilter(QDir.Files)
        return dialog.selectedFiles()[0] if dialog.exec() else None

    # // Function to select hash through dialog
    def hash_dialog(self):
        hasher = HASH_TYPES.get(self.widgets.select_hash_type_1.currentText())
        if hasher is None:
            return self.hash_result.emit("Select a hash type first")

        file = self.select_file("Select File")
        if file:
            self.hash_result.emit("Hashing file...")
            entered_hash = self.widgets.enter_hash_code_1.toPlainText()
            threading.Thread(target=self.hash_file, args=(file, hasher(), entered_hash), daemon=True).start()

    # // Function to hash a file and show the results
    def hash_file(self, file: str, hasher, entered_hash: str):
        try:
            file_hash = self.GlobalFunctions.hash_file_data(file, hasher)
        except OSError as err:
            return self.hash_result.emit(f"Could not read the file: {err}")
        self.hash_result.emit(self.GlobalFunctions.hash_results(file, file_hash, entered_hash))

    # // Function to Upload logs to discord
    def upload_logs_to_discord_dialog(self):
        webhook = decode_vac_key(self.widgets.enter_disc_webhook_1.toPlainText())
        if webhook is None:
            return self.log_message.emit("This Feature Requires a VAC Key\n")

        file = self.select_file("Upload Logs")
        if file:
            discord_user = self.widgets.enter_disc_webhook_2.toPlainText().strip()
            threading.Thread(target=self.upload_logs, args=(webhook, discord_user, file), daemon=True).start()

    def upload_logs(self, webhook: str, discord_user: str, file: str):
        name = f"{safe_name(discord_user)}_{time.strftime('%Y.%m.%d.%H.%M')}_{safe_name(os.path.basename(file))}"
        try:
            DiscordWebhooks.send(webhook, title="Log Upload", description=f"**User:** {discord_user}", footer=self.hwid, files={name: read_file(file)})
        except (OSError, WebhookError) as err:
            return self.log_message.emit(f"[WARNING] Logs Not Uploaded: {err}\n")
        self.log_message.emit(f"[LOG] Uploaded Logs | {time.ctime()}\n")

    # // Start the anti cheat
    def start(self):
        if self.session_thread is not None:
            return

        discord_user = self.widgets.enter_disc_webhook_2.toPlainText().strip()
        if not discord_user:
            return self.log_message.emit("Enter Your Discord ID First\n")

        # // Create the log folder and save the user for next time
        try:
            self.GlobalFunctions.start_session(discord_user, self.hwid)
            log_file = self.GlobalFunctions.create_logs_file()
            save_discord_user(discord_user)
            log_handler = logging.FileHandler(log_file, encoding="utf-8")
        except OSError as err:
            return self.log_message.emit(f"[WARNING] Could Not Create the Log Files: {err}\n")

        self.discord_user = discord_user
        self.webhook = decode_vac_key(self.widgets.enter_disc_webhook_1.toPlainText())
        vac_key_message = "VAC Key Loaded" if self.webhook else "[WARNING] No VAC Key Loaded, logs are only saved on this computer"
        self.widgets.ac_logs_1.setPlainText(f"Logs\n\nUser: {discord_user}\nStarted: {time.ctime()}\nUser ID: {self.hwid}\nLog Folder: {self.GlobalFunctions.folder}\n{vac_key_message}\n")

        self.running = True
        self.stop_event = threading.Event()
        self.widgets.button_start_1.setEnabled(False)
        self.widgets.button_stop_1.setEnabled(True)
        self.session_thread = threading.Thread(target=self.run_session, args=(self.stop_event, log_handler), daemon=True)
        self.session_thread.start()

    # // Stop the anti cheat. The session thread sends the last report
    def stop(self):
        if self.running:
            self.running = False
            self.stop_event.set()
            self.widgets.button_stop_1.setEnabled(False)
            self.log_message.emit(f"User: {self.discord_user}\nStopped: {time.ctime()} | {datetime.now()}\nUser ID: {self.hwid}\n")

    # // Called once the last report is sent
    def on_session_finished(self):
        self.running = False
        self.session_thread = None
        self.widgets.button_start_1.setEnabled(True)
        self.widgets.button_stop_1.setEnabled(False)
        if self.closing:
            self.close()

    # // Send a message to the discord channel if there's a vac key
    def send_report(self, title: str, description: str, attachment_image: str = "", files=()):
        if self.webhook is None:
            return
        try:
            DiscordWebhooks.send(
                self.webhook, title=title, description=description, footer=self.hwid,
                attachment_image=os.path.basename(attachment_image),
                files={os.path.basename(file): read_file(file) for file in files}
            )
        except (OSError, WebhookError) as err:
            self.log_message.emit(f"[WARNING] Report Not Sent: {err}\n")

    # // Everything that happens between pressing start and stop
    def run_session(self, stop_event: threading.Event, log_handler: logging.Handler):
        listeners = []
        try:
            input_logger.addHandler(log_handler)
            log_handler.setFormatter(logging.Formatter("%(asctime)s: %(message)s"))
            self.click_counter = 0
            listeners = [mouse.Listener(on_click=self.on_click), keyboard.Listener(on_press=self.on_press)]
            for listener in listeners:
                listener.start()
            threading.Thread(target=self.macro_detection, args=(stop_event,), daemon=True).start()

            self.send_start_report()
            self.monitor(stop_event)
        except Exception as err:
            stop_event.set()
            self.log_message.emit(f"[WARNING] The Anti Cheat Stopped Because of an Error: {err}\n")
        finally:
            for listener in listeners:
                listener.stop()
            input_logger.removeHandler(log_handler)
            log_handler.close()

        try:
            self.send_stop_report()
        except Exception as err:
            self.log_message.emit(f"[WARNING] Could Not Create the Final Report: {err}\n")
        self.session_finished.emit()

    def send_start_report(self):
        log_file = self.GlobalFunctions.create_psutil_logs()
        self.send_report(
            "Anti Cheat Log",
            f"**User:** {self.discord_user}\n**Status:** Started VAC\n**Spoofer:** {self.spoofer}\n**File Code:** {self.GlobalFunctions.file_code(log_file)}",
            files=[log_file]
        )

    def send_stop_report(self):
        log_file = self.GlobalFunctions.create_psutil_logs()
        zip_file = self.GlobalFunctions.create_zip_file()
        md5_hash, sha1_hash, sha256_hash = (self.GlobalFunctions.hash_file_data(zip_file, hasher()) for hasher in HASH_TYPES.values())
        self.log_message.emit(f"[LOG] Logs Saved to {zip_file}\n")
        self.send_report(
            "Anti Cheat Log",
            f"**User:** {self.discord_user}\n**Status:** Stopped VAC\n**File Code:** {self.GlobalFunctions.file_code(log_file)}\n\n**ZIP MD5 Hash:** {md5_hash}\n**ZIP SHA-1 Hash:** {sha1_hash}\n**ZIP SHA-256 Hash:** {sha256_hash}",
            files=[log_file]
        )

    # // Save the running programs and a screenshot at random times
    def monitor(self, stop_event: threading.Event):
        while not stop_event.wait(random.randint(0, 10)):
            file_id = self.GlobalFunctions.new_file_id()
            try:
                log_file, screenshot = self.GlobalFunctions.create_new_log_files(file_id)
            except OSError as err:
                # // Windows doesn't allow screenshots while the computer is locked
                self.log_message.emit(f"[WARNING] Image/File Not Saved: {err}\n")
            else:
                self.log_message.emit(f"[LOG] Image/File Saved {os.path.basename(screenshot)} | {time.ctime()}\n")
                self.send_report(
                    "Anti Cheat Log", f"**User:** {self.discord_user}\n**File Code:** {file_id}",
                    attachment_image=screenshot, files=[log_file, screenshot]
                )
            if stop_event.wait(random.randint(0, 50)):
                break

    # KEY LOGGING / MACRO DETECTION
    # /////////////////////////////
    def on_press(self, key):
        if self.running:
            input_logger.info(str(key))

    # // Click Logs. This is called when a button is pressed and when it's released
    def on_click(self, x, y, button, pressed):
        if self.running and pressed:
            self.click_counter += 1
            input_logger.info(f"Mouse Click (Position: {x}, {y}) : {button}")

    # // Macro Detection (Not really that good, will be working on this in the future)
    def macro_detection(self, stop_event: threading.Event):
        while not stop_event.wait(1):
            clicks, self.click_counter = self.click_counter, 0
            if clicks > MACRO_CLICKS_PER_SECOND:
                self.log_message.emit(f"WARNING: Macro Detected {time.strftime('%Y.%m.%d.%H.%M.%S')}\n")
                self.send_report("Macro Detected", f"**User:** {self.discord_user}\n**Type:** Auto Clicker")


# // Show Application
if __name__ == "__main__":
    os.chdir(BASE_DIR)  # // The ui file loads the images from the current folder
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon("images/icon.ico"))
    window = MainWindow()
    sys.exit(app.exec())
