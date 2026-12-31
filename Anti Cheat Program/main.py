import os
import sys
import threading
import time
from datetime import datetime

from PySide6.QtCore import QDir, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QFileDialog, QMainWindow, QMessageBox

from global_functions.config import BASE_DIR, DATA_FILE, DATE_TIME_FORMAT
from global_functions.hashing import HASH_TYPES, format_hash_results, hash_file
from global_functions.input_logger import InputLogger
from global_functions.log_folder import LogFolder
from global_functions.monitor import Monitor, User
from global_functions.storage import load_discord_user, read_file, safe_name, save_discord_user
from global_functions.system_info import get_hwid
from global_functions.webhooks import (
    WebhookError,
    build_embed,
    decode_vac_key,
    encode_vac_key,
    send_webhook,
)
from modules import Ui_MainWindow, UIFunctions

WINDOW_TITLE = "Versa AC - Advanced Gaming Anti Cheat"
ICON_PATH = "images/icon.ico"

# Discord doesn't accept messages with a very long name in them
MAX_USER_LENGTH = 100


def run_in_background(function, *args):
    """Run a slow function without freezing the UI"""
    threading.Thread(target=function, args=args, daemon=True).start()


class MainWindow(QMainWindow):
    # The anti cheat runs in other threads. Qt widgets can only be used from the
    # main thread, so the threads send these signals to update the UI
    log_message = Signal(str)
    hash_result = Signal(str)
    monitor_finished = Signal()

    def __init__(self):
        super().__init__()

        # WIDGETS
        # ////////////////////////
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

        # PRIMARY VARIABLES
        # ////////////////////
        self.monitor = None  # Only set while the anti cheat is running
        self.closing = False  # Whether to close the program once the anti cheat has stopped
        self.hwid = get_hwid()

        self.vac_key_input = self.ui.enter_disc_webhook_1
        self.discord_user_input = self.ui.enter_disc_webhook_2
        self.webhook_input = self.ui.enter_disc_webhook_3
        self.hash_input = self.ui.enter_hash_code_1

        # BEGINNING FUNCTIONS
        # //////////////////////////
        self.setup_window()
        self.setup_inputs()
        self.connect_menu()
        self.connect_buttons()
        self.connect_signals()
        self.show()

    # SETUP
    # ///////////////////////////////////////////////////////////////
    def setup_window(self):
        self.setWindowTitle(WINDOW_TITLE)
        self.ui.titleRightInfo.setText(WINDOW_TITLE)
        UIFunctions.uiDefinitions(self)

        self.ui.stackedWidget.setCurrentWidget(self.ui.home)
        self.ui.btn_home.setStyleSheet(UIFunctions.selectMenu(self.ui.btn_home.styleSheet()))

    def setup_inputs(self):
        inputs = [
            self.vac_key_input,
            self.discord_user_input,
            self.webhook_input,
            self.hash_input,
        ]

        # Show the text from the ui file as a hint instead of as real input
        for field in inputs:
            field.setPlaceholderText(field.toPlainText())
            field.setPlainText("")

        self.discord_user_input.setPlainText(load_discord_user(DATA_FILE))
        self.ui.ac_logs_1.setReadOnly(True)
        self.show_running(False)

    def connect_menu(self):
        self.ui.toggleButton.clicked.connect(lambda: UIFunctions.toggleMenu(self))

        for button in self.get_menu_pages():
            button.clicked.connect(self.open_menu_page)

    def connect_buttons(self):
        self.ui.button_start_1.clicked.connect(self.start)
        self.ui.button_stop_1.clicked.connect(self.stop)
        self.ui.open_log_folder_1.clicked.connect(self.select_logs_to_upload)
        self.ui.button_start_2.clicked.connect(self.generate_vac_key)
        self.ui.select_hash_file_1.clicked.connect(self.select_file_to_hash)
        self.ui.closeAppBtn.clicked.connect(self.close)

    def connect_signals(self):
        self.log_message.connect(self.ui.ac_logs_1.appendPlainText)
        self.hash_result.connect(self.ui.hash_file_result_1.setPlainText)
        self.monitor_finished.connect(self.on_monitor_finished)

    # MENU
    # ///////////////////////////////////////////////////////////////
    def get_menu_pages(self):
        return {
            self.ui.btn_home: self.ui.home,
            self.ui.btn_widgets: self.ui.anti_cheat_1,
            self.ui.btn_new: self.ui.new_page,
        }

    def open_menu_page(self):
        button = self.sender()
        page = self.get_menu_pages()[button]

        self.ui.stackedWidget.setCurrentWidget(page)
        UIFunctions.resetStyle(self, button.objectName())

        # Reset the selected button too, so that the style isn't added twice
        style = UIFunctions.deselectMenu(button.styleSheet())
        button.setStyleSheet(UIFunctions.selectMenu(style))

    # WINDOW EVENTS
    # ///////////////////////////////////////////////////////////////
    def resizeEvent(self, _):
        UIFunctions.resize_grips(self)

    def mousePressEvent(self, event):
        self.dragPos = event.globalPosition().toPoint()

    def closeEvent(self, event):
        """
        Called however the program is closed. If the anti cheat is running, stop
        it and close once the last report is sent. Closing again skips the wait.
        """
        if self.monitor is None or self.closing:
            event.accept()
            return

        event.ignore()
        self.closing = True
        self.log_message.emit("Sending the final report before closing. Close again to skip it.")
        self.stop()

    # ANTI CHEAT
    # ///////////////////////////////////////////////////////////////
    def show_running(self, running: bool):
        self.ui.button_start_1.setEnabled(not running)
        self.ui.button_stop_1.setEnabled(running)

    def get_discord_user(self):
        """The discord user that was entered, as a single line"""
        words = self.discord_user_input.toPlainText().split()
        return " ".join(words)[:MAX_USER_LENGTH]

    def start(self):
        if self.monitor is not None:
            return

        discord_user = self.get_discord_user()
        if not discord_user:
            self.log_message.emit("Enter Your Discord ID First\n")
            return

        user = User(discord_user, self.hwid)
        webhook = decode_vac_key(self.vac_key_input.toPlainText())

        try:
            save_discord_user(DATA_FILE, discord_user)
            self.monitor = self.create_monitor(user, webhook)
        except OSError as err:
            self.log_message.emit(f"[WARNING] Could Not Create the Log Files: {err}\n")
            return

        self.show_start_message(self.monitor)
        self.show_running(True)
        self.monitor.start()

    def create_monitor(self, user: User, webhook: str | None):
        folder = LogFolder(BASE_DIR, user.discord_user, user.hwid)
        input_logger = InputLogger(folder.create_input_log())

        return Monitor(
            user,
            webhook,
            folder,
            input_logger,
            on_log=self.log_message.emit,
            on_finished=self.monitor_finished.emit,
        )

    def show_start_message(self, monitor: Monitor):
        if monitor.webhook is None:
            vac_key_message = "[WARNING] No VAC Key Loaded, logs are only saved on this computer"
        else:
            vac_key_message = "VAC Key Loaded"

        lines = [
            "Logs",
            "",
            f"User: {monitor.user.discord_user}",
            f"Started: {time.ctime()}",
            f"User ID: {monitor.user.hwid}",
            f"Log Folder: {monitor.folder.path}",
            vac_key_message,
            "",
        ]
        self.ui.ac_logs_1.setPlainText("\n".join(lines))

    def stop(self):
        if self.monitor is None or self.monitor.is_stopping():
            return

        self.monitor.stop()
        self.ui.button_stop_1.setEnabled(False)

        lines = [
            f"User: {self.monitor.user.discord_user}",
            f"Stopped: {time.ctime()} | {datetime.now()}",
            f"User ID: {self.hwid}",
            "",
        ]
        self.log_message.emit("\n".join(lines))

    def on_monitor_finished(self):
        self.monitor = None
        self.show_running(False)

        if self.closing:
            self.close()

    # UPLOAD LOGS
    # ///////////////////////////////////////////////////////////////
    def select_file(self, title: str):
        """Returns None when the dialog is cancelled"""
        dialog = QFileDialog(self, title)
        dialog.setFileMode(QFileDialog.ExistingFile)
        dialog.setFilter(QDir.Files)

        if not dialog.exec():
            return None

        return dialog.selectedFiles()[0]

    def select_logs_to_upload(self):
        webhook = decode_vac_key(self.vac_key_input.toPlainText())
        if webhook is None:
            self.log_message.emit("This Feature Requires a VAC Key\n")
            return

        path = self.select_file("Upload Logs")
        if path is None:
            return

        discord_user = self.get_discord_user()
        run_in_background(self.upload_logs, webhook, discord_user, path)

    def upload_logs(self, webhook: str, discord_user: str, path: str):
        user_name = safe_name(discord_user)
        date_time = time.strftime(DATE_TIME_FORMAT)
        original_name = safe_name(os.path.basename(path))
        upload_name = f"{user_name}_{date_time}_{original_name}"

        embed = build_embed("Log Upload", f"**User:** {discord_user}", self.hwid)

        try:
            send_webhook(webhook, embed, {upload_name: read_file(path)})
        except (OSError, WebhookError) as err:
            self.log_message.emit(f"[WARNING] Logs Not Uploaded: {err}\n")
            return

        self.log_message.emit(f"[LOG] Uploaded Logs | {time.ctime()}\n")

    # VAC KEY GENERATOR
    # ///////////////////////////////////////////////////////////////
    def generate_vac_key(self):
        try:
            vac_key = encode_vac_key(self.webhook_input.toPlainText())
        except ValueError:
            message = "Enter a Discord webhook URL (https://discord.com/api/webhooks/...)"
            QMessageBox.warning(self, "VAC Key Generator", message)
            return

        self.webhook_input.setPlainText(vac_key)

    # FILE HASHES
    # ///////////////////////////////////////////////////////////////
    def select_file_to_hash(self):
        hash_type = self.ui.select_hash_type_1.currentText()
        if hash_type not in HASH_TYPES:
            self.hash_result.emit("Select a hash type first")
            return

        path = self.select_file("Select File")
        if path is None:
            return

        self.hash_result.emit("Hashing file...")
        entered_hash = self.hash_input.toPlainText()
        run_in_background(self.show_file_hash, path, hash_type, entered_hash)

    def show_file_hash(self, path: str, hash_type: str, entered_hash: str):
        try:
            file_hash = hash_file(path, hash_type)
        except OSError as err:
            self.hash_result.emit(f"Could not read the file: {err}")
            return

        self.hash_result.emit(format_hash_results(path, file_hash, entered_hash))


def main():
    # The ui file loads the images from the current folder
    os.chdir(BASE_DIR)

    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(ICON_PATH))

    # Keep a reference to the window, or else it's deleted
    window = MainWindow()  # noqa: F841
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
