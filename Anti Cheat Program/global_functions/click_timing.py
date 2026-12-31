"""
Finds auto clickers from the time between the clicks. This is the same idea
as in Reborn, and the limits were picked to not accuse people who click fast.
"""

import statistics
from collections import deque

# Worn out mice click twice within a few milliseconds. No finger is this fast. This has to be
# at most half of the time between clicks at the limit below, or else fast macros are missed
BOUNCE_SECONDS = 0.02

# A longer pause than this starts over the comparison of the times
MAX_PAUSE_SECONDS = 5

# The fastest people reach around 15 clicks per second, and 20 with two fingers
MAX_CLICKS_PER_SECOND = 25
RATE_SECONDS = 5

# How much the time between the clicks has to vary, compared to its average.
# People are at 5% to 30%, trained drummers at around 2.5%
MIN_VARIATION = 0.02

# There are 49 times between 50 clicks
INTERVAL_COUNT = 49


class ClickTiming:
    """The timing of a single mouse button"""

    def __init__(self):
        self.last_click = None
        self.recent_clicks = deque()
        self.intervals = deque(maxlen=INTERVAL_COUNT)

    def add_click(self, click_time: float):
        """Returns why the clicks can't be from a person, or None"""
        if not self.add_interval(click_time):
            return None

        self.add_recent_click(click_time)
        return self.check_rate() or self.check_intervals()

    def add_interval(self, click_time: float):
        """Returns False if the button only bounced"""
        last_click = self.last_click

        if last_click is None:
            self.last_click = click_time
            return True

        interval = click_time - last_click
        if interval < BOUNCE_SECONDS:
            return False

        self.last_click = click_time

        if interval > MAX_PAUSE_SECONDS:
            self.intervals.clear()
        else:
            self.intervals.append(interval)

        return True

    def add_recent_click(self, click_time: float):
        self.recent_clicks.append(click_time)

        while self.recent_clicks[0] < click_time - RATE_SECONDS:
            self.recent_clicks.popleft()

    def check_rate(self):
        clicks_per_second = len(self.recent_clicks) / RATE_SECONDS

        if clicks_per_second < MAX_CLICKS_PER_SECOND:
            return None

        return f"{clicks_per_second:.0f} clicks per second for {RATE_SECONDS} seconds"

    def check_intervals(self):
        if len(self.intervals) < INTERVAL_COUNT:
            return None

        average = statistics.fmean(self.intervals)
        variation = statistics.pstdev(self.intervals, average) / average

        if variation >= MIN_VARIATION:
            return None

        return f"A click every {average * 1000:.0f} milliseconds, too evenly for a person"


class MacroDetector:
    """Checks the clicks of every mouse button"""

    def __init__(self):
        self.timings = {}

    def find_macro(self, clicks: list):
        """
        Clicks is a list of (button, time). Returns
        the reason if there's a macro in it, or None.
        """
        reason = None

        for button, click_time in clicks:
            timing = self.timings.setdefault(button, ClickTiming())
            reason = timing.add_click(click_time) or reason

        return reason
