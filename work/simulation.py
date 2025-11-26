# simulation.py

import random
import pandas as pd
import sys
from mm_model import (
    get_params,
    compute_midprice,
    compute_quotes,
    should_pause,
    compute_q_max,
)


def simulate_market(df_market: pd.DataFrame,
                    type_name: str = "mid",
                    n_steps: int = 1000,
                    fill_prob: float = 0.3,
                    seed: int = 42):
    """
    run a toy market-making simulation for a single market.

    df_market: DataFrame with at least one row describing this market
               if there are multiple rows per market, we randomly sample them
    type_name: one of the hyperparameter types defined in mm_model.TYPE_PARAMS
    n_steps:   number of simulation ticks
    fill_prob: probability that a taker order arrives and
               hits one side of our quotes
    """
    # randomly sample row
    random.seed(seed)
    params = get_params(type_name)
    env_row = df_market.iloc[0]

    # micrtostructure setup
    mid_ref = compute_midprice(env_row)
    vol_3h = float(env_row.get("3_hour", 0.0))
    vol_24h = float(env_row.get("24_hour", vol_3h))
    q_max = compute_q_max(vol_3h, vol_24h, params)
    inventory = 0.0
    cash = 0.0
    n_quotes = 0
    spread_sum = 0.0
    max_inventory = 0.0
    n_fills = 0

    for step in range(n_steps):
        # decide to pause or not
        if should_pause(env_row, inventory, params):
            continue

        # compute quotes
        q = compute_quotes(env_row, inventory, params)
        bid = q["bid"]
        ask = q["ask"]
        spread = ask - bid
        spread_sum += spread
        n_quotes += 1

        max_inventory = max(max_inventory, abs(inventory))

        # if at inventory limit, only allow fills that reduce inventory
        if random.random() < fill_prob:
            # assume uninformed trader: buy or sell with 50/50 probability
            side = random.choice(["buy", "sell"])

            if side == "buy":
                # only allow if it does not breach q_max in the wrong direction
                if inventory - 1 >= -q_max:
                    cash += ask
                    inventory -= 1
                    n_fills += 1
            else:
                if inventory + 1 <= q_max:
                    cash -= bid
                    inventory += 1
                    n_fills += 1


    final_pnl = cash + inventory * mid_ref
    avg_spread = spread_sum / n_quotes if n_quotes > 0 else 0.0

    return {
        "net_pnl": final_pnl,
        "max_inventory": max_inventory,
        "avg_spread": avg_spread,
        "n_quotes": n_quotes,
        "n_fills": n_fills,
        "q_max": q_max,
    }


if __name__ == "__main__":
    """example usage: python simulation.py <market_slug> <hyperparam_type>"""

    df = pd.read_csv("../data/volatility_markets.csv")
    slug = sys.argv[1]
    hyperparam_type = sys.argv[2]
    df_mkt = df[df["market_slug"] == slug]

    results = simulate_market(df_mkt, type_name=hyperparam_type, n_steps=1000)

    print(f"Simulation results for {slug}:")
    print(results)
