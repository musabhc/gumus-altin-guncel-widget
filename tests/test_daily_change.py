"""The daily badge is independent of the chart window and portfolio cost."""

from datetime import datetime, timedelta
import os
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import MagicMock, patch

from piyasa.market import cache, instruments, quotes, silver
from piyasa.market.history import MarketHistoryDB
from piyasa.widget import PiyasaWidget


class DailyChangeTests(TestCase):
    def test_provider_close_is_not_the_chart_reference(self):
        widget = PiyasaWidget.__new__(PiyasaWidget)
        ticker = MagicMock()
        ticker.get_history_metadata.return_value = {
            "regularMarketPrice": 344, "previousClose": 343,
            "chartPreviousClose": 337.25, "marketState": "CLOSED", "postMarketPrice": 345,
        }
        raw = {}
        with patch("piyasa.widget.yf.Tickers") as tickers:
            tickers.return_value.tickers = {"THYAO.IS": ticker}
            prices = widget._fetch_raw_prices(["THYAO.IS"], metadata=raw)
            data = cache.market_data_for_save(prices, quotes=raw)
            quote = cache.normalize_market_data(data)["quotes"]["THYAO.IS"]
            self.assertEqual(quote["previous_close"], 343)
            self.assertEqual(widget._format_change(quotes.daily_change_pct(prices["THYAO.IS"], quote)), "+0,29%")
            del ticker.get_history_metadata.return_value["previousClose"]
            widget._fetch_raw_prices(["THYAO.IS"], metadata=raw)
            self.assertNotIn("previous_close", raw["THYAO.IS"])

    def test_fast_info_and_regular_session_info_keep_their_own_reference(self):
        ticker = MagicMock()
        ticker.get_history_metadata.side_effect = ValueError()
        ticker.fast_info = {"lastPrice": 95, "regularMarketPreviousClose": 100, "previousClose": 92}
        ticker.info = {"regularMarketPrice": 101, "regularMarketPreviousClose": 100, "previousClose": 89}
        widget = PiyasaWidget.__new__(PiyasaWidget)
        with patch("piyasa.widget.yf.Tickers") as tickers:
            tickers.return_value.tickers = {"A": ticker}
            for expected in (-5, 1):
                raw = {}
                prices = widget._fetch_raw_prices(["A"], metadata=raw)
                self.assertEqual(quotes.daily_change_pct(prices["A"], raw["A"]), expected)
                ticker.fast_info = {}

    def test_no_reference_is_distinct_from_no_change(self):
        for value in (None, False, True, 0, -42, "bad", float("nan"), float("inf")):
            with self.subTest(value=value):
                self.assertIsNone(quotes.daily_change_pct(100, {"previous_close": value}))
                self.assertIsNone(quotes.daily_change_pct(value, {"previous_close": 100}))
        self.assertEqual(quotes.daily_change_pct(100, {"previous_close": 100}), 0)
        widget = PiyasaWidget.__new__(PiyasaWidget)
        self.assertEqual(widget._format_change(-0.0001), "0,00%")
        self.assertEqual(widget._format_change(None), "--")

    def test_gram_change_uses_both_closes_and_rejects_partial_fx(self):
        for item in instruments.default_watchlist()[1:3]:
            key = item["key"]
            prices = {key: 110 * 38 / instruments.TROY_OUNCE_GRAMS}
            raw = {item["symbol"]: quotes.observation("metal", "", previous_close=100)}
            for fx in (None, quotes.observation("fx", ""), quotes.observation("fx", "", previous_close=40)):
                if fx:
                    raw["TRY=X"] = fx
                merged = quotes.merge_observations(prices, {key}, {key: item}, raw, {}, "")
                change = quotes.daily_change_pct(prices[key], merged[key])
                if not fx or "previous_close" not in fx:
                    self.assertIsNone(change)
                else:
                    self.assertAlmostEqual(change, 4.5)
                    retained = quotes.merge_observations(prices, set(), {}, {}, merged, "")
                    self.assertEqual(retained[key]["state"], "cached")
                    self.assertEqual(quotes.daily_change_pct(prices[key], retained[key]), change)


class SilverCloseTests(TestCase):
    def test_previous_close_tracks_session_and_dst(self):
        for stamp, expected in (
            ("2026-12-31T19:00:00Z", "2026-12-30T17:00:00-05:00"),
            ("2026-08-01T14:00:00Z", "2026-07-30T17:00:00-04:00"),
            ("2026-08-02T22:10:00Z", "2026-07-31T17:00:00-04:00"),
            ("2026-08-03T21:30:00Z", "2026-07-31T17:00:00-04:00"),
            ("2026-08-03T22:05:00Z", "2026-08-03T17:00:00-04:00"),
            ("2026-12-28T09:00:00Z", "2026-12-24T17:00:00-05:00"),
        ):
            self.assertEqual(silver.previous_spot_close_time(stamp).isoformat(), expected)

    def test_only_recorded_spot_in_close_break_is_eligible(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        db = MarketHistoryDB(str(Path(temp) / "test.db"))
        self.addCleanup(db.conn.close)
        cutoff = datetime.fromisoformat("2026-12-30T17:00:00-05:00")
        spot = instruments.default_watchlist()[0]
        future = dict(spot, symbol="SI=F")
        db.insert_prices({"gumus_ons": 35}, [spot], cutoff - timedelta(hours=1))
        db.insert_prices({"gumus_ons": 37}, [spot], cutoff + timedelta(hours=1))
        db.insert_prices({"gumus_ons": 38}, [future], cutoff + timedelta(minutes=39))
        self.assertIsNone(db.spot_silver_close(cutoff))
        db.insert_prices({"gumus_ons": 36}, [spot], cutoff + timedelta(minutes=10))
        self.assertEqual(db.spot_silver_close(cutoff), 36)

    def test_ohlc_failures_are_throttled_and_valid_close_reused(self):
        history = MagicMock()
        history.spot_silver_close.return_value = None
        stamp = "2026-12-31T12:00:00+00:00"
        lookup = silver.SilverClose()
        with (
            patch.dict(os.environ, {"PIYASA_GOLD_API_KEY": "test"}),
            patch.object(silver.requests, "get") as get,
            patch.object(silver.clock, "monotonic", side_effect=[1, 1, 60, 602, 602]),
        ):
            get.return_value.json.return_value = {"close": 99, "endTimestamp": 123}
            self.assertIsNone(lookup.get(history, stamp))
            self.assertIsNone(lookup.get(history, stamp))
            get.assert_called_once()
            end = get.call_args.kwargs["params"]["endTimestamp"]
            get.return_value.json.return_value = {"close": 40, "endTimestamp": end}
            self.assertEqual(lookup.get(history, stamp), 40)
            self.assertEqual(lookup.get(history, stamp), 40)
            self.assertEqual(get.call_count, 2)
