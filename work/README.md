This readme serves as the answer explanation to the homework assignment
Name: Arkan Fadhil Kautsar

# PART 1 - CORE DATA ANALYSIS

This section analyzes the core microstructure characteristics of the provided Polymarket dataset, focusing on spreads, liquidity, and volatility. All computations were performed in `part_1.ipynb`.

---

## 1. Spread and Liquidity

For each market, I computed:
- **Midprice**
  \[
    \text{midprice} = \frac{\text{best\_bid} + \text{best\_ask}}{2}
  \]
- **Absolute spread**  
  \[
  \text{spread} = \text{best\_ask} - \text{best\_bid}
  \]
- **Relative spread**  
  \[
  \text{relative\_spread} = 
  \frac{\text{spread}}{\frac{1}{2}(\text{best\_ask} + \text{best\_bid})}
  \]

All spreads were cleaned to remove invalid rows where `best_ask < best_bid`, which can appear in stale books and negative-risk markets

Also, because Polymarket uses a tick size of 0.001, many markets share the minimum possible spread. So, to meaningfully distinguish and rank liquidity among these tied markets, I apply standard microstructure tie-breakers, referenced in Chapter 4 of the book Algorithmic and High Frequency Trading:
(1) relative spread (spread ÷ mid-price),
(2) activity (number of quote updates),
this allows me to rank markets with identical tick spreads in a liquidity-consistent way

### Markets With the Tightest Spreads

The following markets consistently had spread = 0.001 (the smallest tick size) and the lowest relative spreads:

1. **sentient-fdv-above-200m-one-day-after-launch**  
2. **will-abigail-spanberger-win-by-15-18**  
3. **abnb-above-95-on-november-21-2025**

These markets have the deepest order books, highest liquidity, and strongest competition between market makers. Moreover, the expected maker edge is low per fill, although the fill frequency is high

---

### Markets With the Widest Spreads

These markets showed spreads close to 1.0 and the highest relative spread

1. **tgt-quarterly-earnings-nongaap-eps-11-19-2025-1pt73**  
2. **will-israel-strike-lebanon-on-november-19**  
3. **will-keir-starmer-say-cut-during-the-next-prime-ministers-questions**

These markets are extremely thin, likely due to low trader participation and high uncertainty of the events. As a result, market makers face higher adverse selection here, so spreads widen dramatically

---

### Spread's Correlation to Liquidity, Competition, and Expected Edge

| Spread Level | Liquidity and Competition | MM Expected Edge |
|--------------|----------------|------------------|
| **Tight (0.001)** | deep book, competitive | low |
| **Medium (0.01–0.10)** | some uncertainty | moderate |
| **Wide (0.10–1.00)** | thin market, high risk | high |
| **Extreme (close to 1.0)** | dead markets | not worth quoting aggressively |

---

## 2. Volatility

From the “Volatility Markets” sheet, I computed several volatility metrics, including:

- **3-hour volatility** (`3_hour`)  
- **24-hour volatility** (`24_hour`)  
- **volatility_price**  
- **volatility_sum**  
- **volatility/reward` ratio**

To identify the most and least volatile markets, I averaged these metrics per market and ranked them across all dimensions, using it as a tiebreaker (in order) as many markets have the same 3-hour volatility metric

---

### Most Volatile Markets

The following markets showed the highest short-horizon volatility across all measures:
1. **will-trump-say-china-3-times-during-saudi-investment-forum-on-november-19**  
2. **will-ciprian-ciucu-be-the-next-mayor-of-bucharest**  
3. **kss-quarterly-earnings-gaap-eps-11-25-2025-neg0pt21**

These markets exhibit extremely unstable price behavior. And as a market maker, this will result in spreads being wider, as volatility is linear with spread, quotes must refresh more frequently, inventory limits must be strict due to high risk of adverse selection. Such markets require conservative quoting and defensive positioning

---

### Least Volatile Markets

Meanwhile, the three most stable markets were:

1. **will-greta-lee-be-nominated-for-best-supporting-actress-at-the-98th-academy-awards**  
2. **will-cr-win-the-most-seats-in-the-2026-colombian-senate-election**  
3. **will-angelina-lookingglass-be-nominated-for-best-supporting-actress-at-the-98th-academy-awards**

These markets are smooth, predictable, and exhibit low short-term price movement. For a market maker, this means spreads can be tighter, stale quotes last longer without being picked off, inventory can be held more comfortably, and pricing risk is low. These markets are ideal for simple, passive spread capture.

----

## 3. Flow and Drift

Flow imbalance is defined as:

\[
\text{Flow Imbalance} = \text{Taker Buy Volume} - \text{Taker Sell Volume}
\]

A positive value indicates buy pressure (takers lifting offers), while a negative value indicates sell pressure (takers hitting bids).

Without explicit flow fields, we can still infer imbalance from:

- repeated depletion of one side of the book  
- asymmetric spread behavior  
- directional volatility  
- persistent midprice nudges in one direction  
- faster refill on one side than the other  

---

Prediction market takers are often informed, where when positive information arrives, takers buy aggressivel, but when negative information arrives, takers sell aggressively. Thus, in a buy-heavy taker flow, the short-drift will be upwards, while the reverse will happen in a sell-heavy taker flow.

Flow imbalance directly influences three core MM decisions of spread widening, quote skewing, and inventory protection.

-----
# PART 2 - STRATEGY DESIGN

Below I describe a simple, realistic Polymarket market-making model and why each design choice makes sense in a prediction-market setting.

## 1. Quoting Logic

### 1.1 Setting bid/ask relative to midprice

For each market, I compute the midprice as:

\[
\text{mid} = \frac{\text{best\_bid} + \text{best\_ask}}{2}
\]

Which I then use as a fair value anchor. Around this midprice, I set a base spread:

\[
s_{\text{base}} = \max(\text{min\_spread},\ k_{\text{vol}} \cdot \sigma_{3h})
\]

where \(\sigma_{3h}\) is the 3-hour volatility. The quotes are then:

\[
\text{bid} = \text{mid} - \frac{s_{\text{base}}}{2} + \text{skew}(Q)
\]
\[
\text{ask} = \text{mid} + \frac{s_{\text{base}}}{2} + \text{skew}(Q)
\]

and finally rounded to the market’s `tick_size`

**Rationale:**

- Using midprice keeps the strategy centered on current consensus value instead of trying to predict direction at every step
- Making spread proportional to short-horizon volatility reflects a standard microstructure idea where the more the price can move between now and your fill, the more edge you need per trade to compensate for adverse selection
- Symmetric placement around mid + a small inventory skew is a safe and passive MM posture, where you make money by selling slightly above mid and buying slightly below mid

---

### 1.2 When and why I widen spreads

On top of the volatility-based base spread, I widen in three situations:

1. **Thin books (illiquid markets)**  
   If the observed spread in the book is already large:

   \[
   \text{spread\_obs} > \text{thin\_book\_spread}
   \]

   then:

   \[
   s \leftarrow s \cdot \text{thin\_book\_widen}
   \]

   **Rationale:**  
   A wide existing spread is a strong signal that nobody wants to stand close to mid, because either there is little flow or the risk is hard to price. If I quote too tightly in a market where everyone else is wide, I become the only cheap liquidity provider and get picked off by informed traders. Widening spreads in thin books avoids being loser in this situation.

2. **Volatility spikes (short-term > long-term)**  
   If short-term volatility dominates long-term volatility:

   \[
   \sigma_{3h} > 2 \sigma_{24h}
   \]

   I widen spreads further (by a 1.5× factor).

   **Rationale:**  
   This pattern usually indicates a recent shock or breaking news: the market is repricing quickly, and historical averages are no longer stable. The MM should respond by becoming more conservative of wider spreads to help keep participation but reduce the chance of getting filled at obviously stale prices.

3. **Negative-risk markets (`neg_risk = TRUE`)**  
   In these markets, I scale the spread by `neg_risk_mult`.

   **Rationale:**  
   Negative-risk / mispriced structures can move violently once arbitrage or information enters. A market maker should not provide super-tight liquidity there; instead, spreads should reflect both event risk and structural risk.

---

## 2. Inventory Control

### 2.1 Maximum inventory allowed

I set a volatility-dependent inventory cap:

\[
Q_{\max} =
\begin{cases}
q_{\text{max,low}} & \sigma_{3h} \le \sigma_{24h} \\
q_{\text{max,high}} & \sigma_{3h} > \sigma_{24h}
\end{cases}
\]

**Rationale:**

- In calm markets (short-term ≤ long-term volatility), I can safely hold larger inventory because prices don’t move much between trades
- In turbulent markets, even a small position can hurt if the market is moving fast, so I shrink the cap
- This connects risk to volatility in the most direct way, where big volatilty risk result in small inventories

This cap is enforced in the simulation: if a trade would push inventory beyond \(|Q| > Q_{\max}\), I block that side from filling.

---

### 2.2 Rules for rebalancing skewed inventory

I applied a **linear inventory skew** in the quotes:

\[
\text{skew}(Q) = -\alpha \cdot Q
\]

- If I am long (\(Q > 0\)):  
  \(\text{skew} < 0\) then I move both bid and ask downwards, making my offers more attractive and discouraging further buys.
- If I am **short** (\(Q < 0\)):  
  \(\text{skew} > 0\) then I move both sides upwards, encouraging buys back and discouraging more shorting.

**Rationale:**

- Without skew, a MM could accumulate a huge long or short position just by passively quoting around mid
- Skew makes the MM behave like a mean-reverter in inventory space: the further you drift from zero, the more your quotes try to pull you back

In negative-risk markets, I additionally halve the size of each quote to naturally reduce the speed of inventory accumulation

---

### 2.3 When I pause quoting

I used a simple pause rule where pause only when the market is negative-risk and I already hold non-zero inventory


**Rationale:**

- Negative-risk markets can snap violently into a new equilibrium, meaning even a small position can instantly become a large loss
- If I am flat in a negative-risk market, it is still acceptable to probe with small and wide quotes, because I hold no directional exposure.
- Once I have any inventory, adding more risk becomes dangerous and pausing avoids compounding exposure until the existing position is resolved

---

## 3. Refresh Rules

### 3.1 What Counts as a Material Price Move

The model refreshes quotes only when the environment has changed enough to justify abandoning queue priority. My logic is that a refresh occurs if either mid-price or volatility shifts materially

Given:

- `mid_prev`, `mid_curr` : previous and current mid-prices  
- `sigma_prev`, `sigma_curr` : previous and current 3-hour volatility  
- `tick_size` : market tick  

The model refreshes when:

#### **1. The mid-price moves more than half a tick**

\[
|\Delta \text{mid}| > 0.5 \times \text{tick\_size}
\]

This avoids refreshing on noise-level movements that don’t justify cancelling orders

#### **2. Volatility regime changes significantly (≥20% shift)**

\[
\frac{|\sigma_{curr} - \sigma_{prev}|}{\sigma_{prev}} > 0.20
\]

A 20%+ jump in short-term volatility indicates a possible event shock or regime change, warranting updated quotes

---

### Rationale:

- Movements smaller than half a tick are usually microstructure noise on Polymarket and not worth losing queue priority over
- A 20% change in short-term volatility means the risk of being picked off just increased substantially

---

## 3.2 When to Refresh vs When to Keep Quotes

**Refresh when:**
- Mid-price moves materially
- Volatility regime shifts significantly
- Market conditions imply stale quotes or increased adverse selection risk

**Keep existing quotes when:**
- Changes are small enough to be considered noise
- Updating would cost more in lost queue priority than it gains in reduced risk

---

## Overall Rationale

All-in-all, this is a simple model, that still captures the core logic of Polymarket market-making principles

---

## Part 3 — Minimal Simulation

For Part 3, I built a small, self-contained simulator in `simulation.py` that plugs directly into the quoting and inventory logic from `mm_model.py`. The goal is not to perfectly replay Polymarket, but to stress-test the strategy under a simple, stylized flow model

---

### 3.1 Simulation Setup

The simulator runs on top of the `volatility_markets.csv` sheet as the market sample

For a given `market_slug` and hyperparameter type (`very`, `high`, `mid`, `shit`):

1. I select the corresponding row from `volatility_markets.csv`:

   - `best_bid`, `best_ask` : midprice anchor  
   - `spread` : observed spread  
   - `3_hour`, `24_hour` : short/long volatility  
   - `tick_size` : price discretization  
   - `neg_risk` : negative-risk flag  

2. I treat this row as a static snapshot for the market

3. I then simulate a sequence of `n_steps` “ticks” (default 1000)

The simulation is run via typing the followning command in the terminal:
python3 simulation.py <market_slug> <hyperparam_type>

An example testing command that I ran was:
python3 simulation.py tsla-above-400-on-november-21-2025 mid

which produced:
{
  'net_pnl': 1397.79,
  'max_inventory': 24.0,
  'avg_spread': 9.28741,
  'n_quotes': 1000,
  'n_fills': 301,
  'q_max': 50.0
}

## 3.2 Crossing Logic

At each simulation tick, the model performs the following steps:

### **1. Check pause condition**
If should_pause(env_row, inventory, params) == True, then the model does not quote on that tick

This primarily affects negative-risk markets when inventory is already non-zero  
Most normal markets continue quoting uninterrupted

---

### **2. Generate quotes**

Quotes are produced by compute_quotes(env_row, inventory, params), which returns:
- `bid`
- `ask`
- `size_bid`
- `size_ask`

We track:
- `spread = ask - bid`
- accumulate `spread_sum`
- increment `n_quotes`

---

### **3. Simulate taker flow**

With probability `fill_prob`, a taker order arrives and then the taker side is sampled uninformed 50/50:

- when "buy" is obtained, then taker buys from our ask, then we sell at `ask`
- when "sell" is obtained, then  taker sells into our bid, we buy at `bid`

This creates a symmetric, neutral flow environment

---

### **4. Inventory limits**

Before executing a fill, we enforce the volatility-based inventory cap:

q_max = compute_q_max(σ_3h, σ_24h, params)

This prevents:

- going below `-q_max` on sells (being too short)
- going above `+q_max` on buys (being too long)

---

### **5. Update state on fills**

If taker buys, then we sell:
cash += ask
inventory -= 1

While if taker sells, then we buy:
cash -= bid
inventory += 1


This tracks:
- `n_fills`
- `max_inventory = max(max_inventory, abs(inventory))`

The environment row is static, so the midprice remains constant for PnL marking

---

## 3.3 Tracked Metrics and Summary Statistics

At the end of the simulation, the model computes the following:

---

### **Net PnL**

\[
\text{net\_pnl} 
= \text{cash} + \text{inventory} \times \text{mid\_ref}
\]

where:

- `mid_ref = compute_midprice(env_row)`  
- midprice is fixed because the environment is static

---

### **Maximum inventory load**

\[
\text{max\_inventory} = \max_t |Q_t|
\]

This shows the worst-case deviation of inventory from zero

---

### **Average spread quoted**

\[
\text{avg\_spread} = 
\begin{cases}
\dfrac{\sum_t (\text{ask}_t - \text{bid}_t)}{N_{\text{quotes}}}, & N_{\text{quotes}} > 0 \\
0, & \text{otherwise}
\end{cases}
\]

---

### **Activity counts**

- `n_quotes` : total ticks with active quoting  
- `n_fills` : total executed trades  
- `q_max` : volatility-based maximum inventory bound  

---

### **Example Result**

For the market: `tsla-above-400-on-november-21-2025` with type `mid`:

- `net_pnl ≈ 1397.79`
- `max_inventory = 24` (below `q_max = 50`)
- `avg_spread ≈ 9.29`
- `n_quotes = 1000`
- `n_fills = 301`

This indicates a strategy that:

- quotes frequently  
- maintains stable inventory  
- captures spread profit in a symmetric-flow environment  

---

## 3.4 Interpretation

### What Worked

#### **Spread capture in calm, symmetric flow**
Under 50/50 taker flow and fixed midprice, the model behaves as a pure spread-capturing market maker

The positive PnL in the TSLA run shows:

- spreads + fill probability generate profit  
- inventory skew prevents runaway exposure  

#### **Inventory control**
`max_inventory` stays well inside the cap, implying:

- `inventory_skew_strength` successfully pulls inventory back
- volatility-based `q_max` works as a practical risk bound

#### **Risk awareness in negative-risk markets**
In negative-risk environments:

- quote sizes are reduced  
- spreads widen  
- quoting pauses once holding inventory  

Our strategy moves carefully but avoid accumulating dangerous positions

---

### What Failed / Limitations

#### **Static environment and no price path**
The midprice is kept constant and volatility only influences spreads, not the evolution of price. This is results in PnL showcasing the spread capture only, and no mark-to-market risk

#### **Uninformed, symmetric taker flow**
Real prediction markets have:

- informed traders  
- one-sided flow  
- event-driven spikes  

This model overlooks adverse selection

#### **Single-row environment**
Each market snapshot has:

- no volatility changes  
- no spread evolution  
- no event-deadline dynamics  

---

## 3.5 What I Would Change in the Next Iteration

With more time or richer data were available, I would extend the simulation with:

### **1. Dynamic midprice process**
Simulate midprice using:

- volatility-driven random walk  
- jump processes    

This produces real **mark-to-market PnL**

### **2. Informed vs. uninformed flow**
Separate takers into:

- uninformed (50/50 small flow)  
- informed (biased toward the future drift)  

This evaluates robustness to also account adverse selection

### **3. Time-varying environments**
Allow spreads, volatility, and negative-risk status to evolve

This simulates:

- news shocks  
- event resolution windows   

---

## 3.5 Summary

This minimal simulation successfully plugs the Part 2 model into a dynamic loop of:

- quoting  
- fills  
- inventory updates  
- PnL tracking  

The model behaves:

- profitably (under neutral flow)  
- stably (inventory controlled)  
- conservatively (negative-risk behavior)  

While simplified, it highlights:

- what works  
- where real-world risks lie  
- and how future iterations can be expanded into a more realistic Polymarket backtester

## BONUS

### A) Why Negative-Risk Markets Behave Differently

From Part 1, negative-risk markets consistently showed:

- wider spreads  
- higher short and long-horizon volatility  
- thin books and weaker reward efficiency  

This tells us these markets are structurally unstable: prices move more, liquidity disappears faster, and spreads don’t stay tight. Because of that, market makers face a much higher chance of getting picked off and naturally quote wider, smaller, and more defensively.  
That’s why in our model we widen spreads, reduce size, and pause once we hold inventory

---

### B) Simple Rule-Based Detection of Informed Trading

A lightweight practical detector is:

1. Look at a short window of taker flow. 
2. Compute flow imbalance (FI):  
   \[
   FI = \text{taker\_buy} - \text{taker\_sell}
   \]
3. Check price direction:
   - if FI > 0 and midprice is moving up → informed buyers  
   - if FI < 0 and midprice is moving down → informed sellers  

If both flow and price move the same way, we flag it as likely informed flow. In that case, a market maker should widen spreads, cut size, or skew inventory away from the pressure.
