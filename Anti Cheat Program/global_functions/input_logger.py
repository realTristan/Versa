import logging
import time
from collections import deque

from pynput import keyboard, mouse


class InputLogger:
    """Logs the key and mouse clicks to a file between start() and stop()"""

    def __init__(self, log_path: str):
        # The button and time of the clicks that weren't checked yet
        self.clicks = deque()
        self.is_started = False
        self.is_stopped = False

        self.handler = logging.FileHandler(log_path, encoding="utf-8")
        self.handler.setFormatter(logging.Formatter("%(asctime)s: %(message)s"))

        self.logger = logging.getLogger("versa.input")
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False

        self.listeners = []

    @property
    def running(self):
        return self.is_started and not self.is_stopped

    def start(self):
        """Does nothing if it was already stopped, because the user can press stop before this"""
        if self.is_stopped:
            return

        self.is_started = True
        self.logger.addHandler(self.handler)

        self.listeners = [
            mouse.Listener(on_click=self.on_click),
            keyboard.Listener(on_press=self.on_press),
        ]

        for listener in self.listeners:
            listener.start()

        # A listener that isn't ready yet ignores stop(), and would run forever
        for listener in self.listeners:
            listener.wait()

    def stop_logging(self):
        """Ignore everything from now on. This doesn't wait for anything, unlike stop()"""
        self.is_stopped = True

    def stop(self):
        self.stop_logging()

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

        # Before Python 3.13, time.monotonic() isn't precise enough on Windows
        self.clicks.append((button, time.perf_counter()))
        self.logger.info(f"Mouse Click (Position: {x}, {y}) : {button}")

    def take_clicks(self):
        """The (button, time) of every click since this was last called"""
        clicks = []

        while self.clicks:
            clicks.append(self.clicks.popleft())

        return clicks
