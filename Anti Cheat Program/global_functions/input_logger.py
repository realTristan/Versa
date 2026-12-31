import logging
import time
from collections import deque

from pynput import keyboard, mouse


class InputLogger:
    """Logs the key and mouse clicks to a file between start() and stop()"""

    def __init__(self, log_path: str):
        # The button and time of the clicks that weren't checked yet
        self.clicks = deque()
        self.running = False

        self.handler = logging.FileHandler(log_path, encoding="utf-8")
        self.handler.setFormatter(logging.Formatter("%(asctime)s: %(message)s"))

        self.logger = logging.getLogger("versa.input")
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False

        self.listeners = []

    def start(self):
        self.running = True
        self.logger.addHandler(self.handler)

        self.listeners = [
            mouse.Listener(on_click=self.on_click),
            keyboard.Listener(on_press=self.on_press),
        ]

        for listener in self.listeners:
            listener.start()

    def stop(self):
        self.running = False

        for listener in self.listeners:
            listener.stop()

        self.logger.removeHandler(self.handler)
        self.handler.close()

    def on_press(self, key):
        if self.running:
            self.logger.info(str(key))

    def on_click(self, x, y, button, pressed):
        """This is called when a button is pressed and when it's released"""
        if not self.running or not pressed:
            return

        self.clicks.append((button, time.monotonic()))
        self.logger.info(f"Mouse Click (Position: {x}, {y}) : {button}")

    def take_clicks(self):
        """The (button, time) of every click since this was last called"""
        clicks = []

        while self.clicks:
            clicks.append(self.clicks.popleft())

        return clicks
