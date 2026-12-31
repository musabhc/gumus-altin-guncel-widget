"""Daily reference for spot silver, independent of the SI=F chart proxy."""

from datetime import datetime, time, timedelta
import os
import sqlite3
import time as clock
from zoneinfo import ZoneInfo

import requests

from piyasa.market.quotes import positive_price


NEW_YORK = ZoneInfo("America/New_York")


def previous_spot_close_time(price_at):
    """Use the 17:00 New York close. Hold the last session through its break."""
    stamp = datetime.fromisoformat(price_at).astimezone(NEW_YORK)
    session = stamp.date()
    if stamp.hour >= 18 and stamp.weekday() != 4:
        session += timedelta(days=1)

    def trading_day(day):
        while day.weekday() >= 5 or (day.month, day.day) in ((1, 1), (12, 25)):
            day -= timedelta(days=1)
        return day

    previous = trading_day(trading_day(session) - timedelta(days=1))
    return datetime.combine(previous, time(17), NEW_YORK)


class SilverClose:
    """Share one reference across both spot rows and throttle optional OHLC calls."""

    def __init__(self):
        self.cutoff = None
        self.value = None
        self.retry_after = 0

    def get(self, history, price_at):
        if not price_at:
            return None
        cutoff = previous_spot_close_time(price_at)
        if cutoff != self.cutoff:
            try:
                self.value = history.spot_silver_close(cutoff)
            except sqlite3.Error:
                return None
            self.cutoff = cutoff
        key = os.environ.get("PIYASA_GOLD_API_KEY")
        if self.value or not key or clock.monotonic() < self.retry_after:
            return self.value
        self.retry_after = clock.monotonic() + 600
        try:
            end = int(cutoff.timestamp())
            response = requests.get(
                "https://api.gold-api.com/ohlc/XAG",
                params={"startTimestamp": end - 86400, "endTimestamp": end},
                headers={"x-api-key": key}, timeout=5, allow_redirects=False,
            )
            response.raise_for_status()
            data = response.json()
            if isinstance(data, dict) and data.get("endTimestamp") == end:
                close = positive_price(data.get("close"))
                if 1 < close < 1000:
                    self.value = close
        except (requests.RequestException, ValueError):
            pass
        return self.value
