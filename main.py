#!/usr/bin/env python3
"""Steady Tide: equal basket of BTC, ETH and SOL, flat after a sharp 3-day fall.
Paper venue predicted.gg. Dry run unless LIVE=1 and CT_API_KEY set.
Every order carries client id mf1.<COMMIT8>.<counter> for attribution.
Prices come from Kraken public hourly candles.
"""
import json
import math
import os
import shutil
import sys
import time
import urllib.request

STRATEGY = "basket"
SYMBOLS = ["BTC-USD", "ETH-USD", "SOL-USD"]
TARGET_WEIGHT = 0.05
VENUE = "https://predicted.gg"
KRAKEN_PAIR = {"BTC-USD": "XBTUSD", "ETH-USD": "ETHUSD", "SOL-USD": "SOLUSD"}


def fetch_json(address, bearer=None):
    headers = {"User-Agent": "calm-harbor/2.0"}
    if bearer:
        headers["Authorization"] = "Bearer " + bearer
    request = urllib.request.Request(address, headers=headers)
    with urllib.request.urlopen(request, timeout=25) as response:
        return json.loads(response.read().decode())


def hourly_closes(symbol):
    pair = KRAKEN_PAIR[symbol]
    payload = fetch_json(
        "https://api.kraken.com/0/public/OHLC?pair=" + pair + "&interval=60"
    )
    candle_rows = next(iter(payload["result"].values()))
    return [float(row[4]) for row in candle_rows]


def exponential_average(values, span):
    smoothing = 2.0 / (span + 1.0)
    average = values[0]
    for value in values[1:]:
        average = value * smoothing + average * (1.0 - smoothing)
    return average


def wants_exposure(prices):
    if len(prices) < 72:
        return False
    three_day_return = prices[-1] / prices[-73] - 1.0
    return three_day_return > -0.04


def submit_order(api_key, counter, symbol, side, quantity):
    tag = os.environ.get("COMMIT8", "dev00000")
    order = {
        "client_order_id": "mf1." + tag + "." + str(counter),
        "symbol": symbol,
        "asset_class": "crypto",
        "side": side,
        "qty": format(quantity, ".8f"),
        "type": "market",
        "time_in_force": "gtc",
    }
    if os.environ.get("LIVE") != "1":
        print("dry-run order", order)
        return order
    request = urllib.request.Request(
        VENUE + "/v1/orders",
        data=json.dumps(order).encode(),
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=25) as response:
        return json.loads(response.read().decode())


def read_positions(api_key):
    positions = {}
    if not api_key:
        return positions
    try:
        payload = fetch_json(VENUE + "/v1/positions", api_key)
    except Exception as error:
        print("position lookup failed:", error)
        return positions
    rows = payload.get("items") or payload.get("positions") or [] if isinstance(payload, dict) else payload
    for row in rows:
        amount = row.get("qty") or row.get("quantity") or row.get("position") or 0
        positions[row.get("symbol")] = float(amount)
    return positions


def read_equity(api_key):
    if not api_key:
        return 100000.0
    try:
        account = fetch_json(VENUE + "/v1/account", api_key)
        return float(account.get("equity", 100000.0))
    except Exception as error:
        print("account lookup failed:", error)
        return 100000.0


def run():
    if os.path.exists("PREDICTED.json"):
        os.makedirs("/output", exist_ok=True)
        shutil.copy("PREDICTED.json", "/output/PREDICTED.json")
    api_key = os.environ.get("CT_API_KEY", "")
    equity = read_equity(api_key)
    held = read_positions(api_key)
    counter = int(time.time()) % 100000
    for symbol in SYMBOLS:
        prices = hourly_closes(symbol)
        price = prices[-1]
        exposed = wants_exposure(prices)
        current_value = held.get(symbol, 0.0) * price
        print(symbol, "last", price, "trend_on", exposed, "held_value", current_value)
        if exposed and current_value < equity * TARGET_WEIGHT * 0.95:
            tranche_value = equity * TARGET_WEIGHT / 5.0
            counter += 1
            print(submit_order(api_key, counter, symbol, "buy", tranche_value / price))
        elif not exposed and held.get(symbol, 0.0) > 0:
            counter += 1
            print(submit_order(api_key, counter, symbol, "sell", held[symbol]))
    return 0


if __name__ == "__main__":
    sys.exit(run())
