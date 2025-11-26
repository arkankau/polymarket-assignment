# mm_model.py

import math

# parameters
""" 
not in hyperparameters sheet, referenced
from Algorithmic and High Frequency Trading
- Alvaro Cartea, Sebastian Jaimungal, José Penalva 
"""

BASE_PARAMS = {
    "min_spread": 0.001,
    "k_vol": 2.0,
    "inventory_skew_strength": 0.002,
    "base_size": 50.0,

    # inventory limits
    "q_max_low_vol": 200.0,
    "q_max_high_vol": 50.0,

    # refresh logic
    "refresh_mid_ticks": 0.5,
    "refresh_vol_frac": 0.20,

    "thin_book_widen": 1.3,
    "neg_risk_mult": 2.0,
    "vol_pause_threshold": 0.20
}

# taken from hyperparameters sheet
TYPE_PARAMS = {
    "very": {
        "spread_threshold": 0.05,
        "stop_loss_threshold": -1.25,
        "take_profit_threshold": 1.5,
        "vol_window": 30,
        "sleep_period": 0
    },
    "high": {
        "spread_threshold": 0.05,
        "stop_loss_threshold": -1.5,
        "take_profit_threshold": 2.0,
        "vol_window": 20,
        "sleep_period": 1
    },
    "mid": {
        "spread_threshold": 0.10,
        "stop_loss_threshold": -3,
        "take_profit_threshold": 7,
        "vol_window": 20,
        "sleep_period": 3
    },
    "shit": {
        "spread_threshold": 0.20,
        "stop_loss_threshold": -5,
        "take_profit_threshold": 10.0,
        "vol_window": 10,
        "sleep_period": 5
    }
}


def get_params(type_name: str = "mid"):
    """
    Merge BASE_PARAMS with TYPE_PARAMS[type_name].
    """
    params = BASE_PARAMS.copy()
    type_cfg = TYPE_PARAMS.get(type_name, {})
    params.update(type_cfg)

    # map sheet's spread_threshold to internal thin_book_spread
    if "spread_threshold" in params:
        params["thin_book_spread"] = params["spread_threshold"]
    return params



# helper rounding functions
def _round_down(price, tick):
    return tick * math.floor(price / tick)


def _round_up(price, tick):
    return tick * math.ceil(price / tick)


# microstructure helper functions
def compute_midprice(row):
    return 0.5 * (float(row["best_bid"]) + float(row["best_ask"]))


def compute_q_max(vol_3h, vol_24h, params=None):
    """lower inventory limits in higher volatility"""
    if params is None:
        params = get_params()
    if vol_3h > vol_24h:
        return params["q_max_high_vol"]
    return params["q_max_low_vol"]


def compute_base_spread(row, params=None):
    """
    base spread uses 3h volatility, and widens further
    for thin books and negative-risk markets.
    """
    if params is None:
        params = get_params()

    obs_spread = float(row["spread"])
    vol_3h = float(row.get("3_hour", 0.0))
    vol_24h = float(row.get("24_hour", vol_3h))
    neg_risk = bool(row.get("neg_risk", False))

    # volatility-based component
    s = max(params["min_spread"], params["k_vol"] * vol_3h)

    # thin order book
    thin_thr = params.get("thin_book_spread", 0.05)
    if obs_spread > thin_thr:
        s *= params["thin_book_widen"]

    # extra risk when short-term vol dominates
    if vol_24h > 0 and vol_3h > 2.0 * vol_24h:
        s *= 1.5

    # negative-risk markets
    if neg_risk:
        s *= params["neg_risk_mult"]

    return s


def compute_quotes(row, inventory, params=None):
    """
    Returns a dict with:
    bid, ask, size_bid, size_ask, mid, base_spread
    """
    if params is None:
        params = get_params()

    tick = float(row.get("tick_size", 0.001))
    midprice = compute_midprice(row)
    base_spread = compute_base_spread(row, params)

    # inventory skew: if long inventory, then move quotes down to sell;
    # if short inventory,then move quotes up to buy
    skew = -params["inventory_skew_strength"] * inventory

    bid = midprice - base_spread / 2.0 + skew
    ask = midprice + base_spread / 2.0 + skew
    bid = _round_down(bid, tick)
    ask = _round_up(ask, tick)

    size_bid = params["base_size"]
    size_ask = params["base_size"]

    # smaller size in negative-risk markets
    if bool(row.get("neg_risk", False)):
        size_bid *= 0.5
        size_ask *= 0.5

    return {
        "mid": midprice,
        "base_spread": base_spread,
        "bid": bid,
        "ask": ask,
        "size_bid": size_bid,
        "size_ask": size_ask
    }



# pause and refrresh logic
def should_pause(row, inventory, params=None):
    """
    pause if market is negative-risk and we already hold inventory
    """
    if params is None:
        params = get_params()

    neg_risk = bool(row.get("neg_risk", False))

    if neg_risk and abs(inventory) > 0:
        return True

    return False


def should_refresh(prev_state, curr_state, params=None):
    if params is None:
        params = get_params()

    if prev_state is None:
        return True  # first time we always quote

    mid_prev = prev_state["mid"]
    mid_curr = curr_state["mid"]
    vol_prev = prev_state.get("vol_3h", 0.0)
    vol_curr = curr_state.get("vol_3h", vol_prev)
    tick = curr_state.get("tick_size", 0.001)

    # material mid-price move
    if abs(mid_curr - mid_prev) > params["refresh_mid_ticks"] * tick:
        return True

    # big volatility regime change
    if vol_prev > 0:
        if abs(vol_curr - vol_prev) / vol_prev > params["refresh_vol_frac"]:
            return True

    return False
