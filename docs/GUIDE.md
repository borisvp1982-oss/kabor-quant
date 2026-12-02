# KaBor Quant — Builder's Guide for MyFundedPerps

<img src="img/logo.png" width="180" alt="KaBor Quant logo: faceted hexagonal gem with a Keltner channel and a gold breakout candle" />

**Contents**

- [Overview](#overview)
- [What's new in 9.5–9.7](#whats-new-in-95-97)
- [Big update: what's new in 9.x](#big-update-whats-new-in-9x)
- [Architecture](#architecture)
- [Installation step by step](#installation-step-by-step)
- [Upgrading from an older version](#upgrading-from-an-older-version)
- [Accounts and API keys](#accounts-and-api-keys)
- [Live accounts and their guards](#live-accounts-and-their-guards)
- [Remote access, phone app and the SMT connector](#remote-access-phone-app-and-the-smt-connector)
- [Panel and Telegram alerts](#panel-and-telegram-alerts)
- [Example strategy: Keltner Breakout](#example-strategy-keltner-breakout)
- [How to create your own strategy](#how-to-create-your-own-strategy)
- [Workflow: backtest → paper → sandbox](#workflow-backtest--paper--sandbox)
- [SMT: the MCP connector for Claude](#smt-the-mcp-connector-for-claude)
- [Risk and safety controls](#risk-and-safety-controls)
- [Troubleshooting](#troubleshooting)
- [Roadmap](#roadmap)

## Overview

KaBor Quant is a self-hosted trading-bot platform for MyFundedPerps (MFP). It runs many strategy bots at once on a Raspberry Pi or any Linux machine. It trades them on paper, in MFP sandbox accounts or, behind strict guards, in live accounts through the API, and Claude can read the bots and propose trades through KaBor's own MCP server, called SMT.

**Modular trading system for MyFundedPerps · Powered by Claude via MCP.** Version 9.7 runs 24/7 on a Raspberry Pi with 10 bots on BTC, ETH, XAU, NAS100 and CRWV, one of them on a live 10k evaluation account with a fixed \$5 risk. A single bot can run several strategies at once.

*Independent project, not affiliated with or endorsed by MyFundedPerps. Nothing here is financial advice or a promise of profits or challenge passes; backtest and paper results do not guarantee future results.*

**Source code:** [github.com/borisvp1982-oss/kabor-quant](https://github.com/borisvp1982-oss/kabor-quant) (Apache License 2.0).

**What it does**

- **Real-time data from MFP.** Every bot runs on closed candles from the MFP market feed, so backtests, paper trading and sandbox execution all use the same prices.

- **Pluggable strategies.** A strategy is a single `.py` file that only decides when to enter and where the stop goes. Everything else is shared: entries, filters, trade management, limits and stats.

- **Several strategies per bot.** A bot trades one instrument with up to five strategies, each with its own timeframe, settings and direction. It takes one trade at a time, and when two strategies signal on the same candle, a backtest score decides which one goes first.

- **Paper → sandbox → real.** The same signals, stops and targets become orders in one or more MFP sandbox accounts, each with its own API key and risk multiplier, and, once proven, in a live account behind the [live guards](#live-accounts-and-their-guards). Each move starts a new **stage** with clean statistics; the previous stage's trades are archived.

- **Prop-firm risk layer.** Before every order it checks the trading policy and the remaining daily loss. It adds account lockouts, global daily and weekly limits, and a guard on idempotency keys so a retry never duplicates an order.

- **Web panel.** The panel includes:
  - login and HTTPS;
  - statistics and the backtester, with a per-strategy breakdown;
  - a Monte Carlo prop-challenge simulator and a walk-forward optimizer;
  - an analysis chart for drawing levels, FVG zones and positions;
  - TradingView charts;
  - built-in help;
  - Spanish, English and French.

- **Telegram alerts** with a rendered chart for every signal, entry and exit, plus commands such as `/cuentas` and `/bloquear`.

- **SMT, the MCP connector.** Claude can read bots, trades and stats, check candles and the trader's chart drawings, and draft manual trade plans. The trader confirms each plan in the panel before anything runs.

**MFP surfaces used:**

- **Market data WebSocket**, for candles and live prices. Since 1 Dec 2026 it requires compression and a live key (read-only is enough), see [API keys](#3-api-keys-what-you-need).
- **Account stream**, `wss://account-stream…/v1/sandbox/stream` for sandbox keys and `/v1/stream` for live keys, for orders, fills, positions and balance.
- **REST API**, for accounts, trading policy, markets, quotes, orders, positions (including each closed position's realized P&L, fees and funding), exit orders, close-all and cancel-all.

`fp_test_` keys only talk to `sandbox.myfundedperpetuals.com` and `fp_live_` keys only to `developers.myfundedperpetuals.com`; any other combination is refused.

**Who it is for:** funded traders who have a rule-based edge but lose it in execution. KaBor turns the rules into code, runs them without emotion, and enforces the prop firm's limits before the firm has to.

## What's new in 9.5–9.7

Since 9.4, every version with a name brings one big change; patch versions (9.7.1, 9.7.2…) are fixes.

| Version | What's new |
|---|---|
| **9.5 — Real money** | **Live accounts** (`fp_live_` keys) behind the [live guards](#live-accounts-and-their-guards). Execution **mode** per bot: paper, sandbox or real; a real bot only uses accounts you tick, never a default one. **Stages:** moving a bot from paper to sandbox or real archives its trades (`bots/<id>/etapas/`) and starts clean statistics. **Exact real P&L:** each closed trade stores what MFP actually booked, net of fees and funding, read from `GET /v1/positions/{id}`; a reconciler fixes any close recorded without it (at start, 2 minutes after a close and every 10 minutes). The REAL tag appears on bot cards and in the menu. |
| **9.6 — Navy & gold** | A design of its own: the **KaBor** theme (navy and gold from the logo, IBM Plex Sans for text and IBM Plex Mono for every figure, flat terminal-style panels with thin rules) and the **Tierra** theme (warm cream, terracotta, mustard and forest green, Outfit font). Fonts ship inside the program, so the panel works offline. The older Cristal, Lima and Classic themes are still in Settings → Themes, and custom JSON themes can start from any of them. |
| **9.7 — By asset** | The Overview groups bots **by asset**: one card per asset with live price, 24 h change, a price sparkline and the combined R of its bots, plus REAL/SANDBOX tags. Hover (or tap on a phone) to expand the card with each bot's mode and R or open trade. Click for the **asset page**: totals, a price chart (1 week, 1 month, 6 months) and a table with every bot's mode, accounts, today/week/total R, trades, win rate, profit factor, position and curve. A "By asset / By bot" switch keeps the classic view. |
| **9.7.4–9.7.6** | **Urgent MFP change of 1 Dec 2026:** the market stream now needs compression and a live key. KaBor uses the `websockets` package (`ws_compat.py`), sends the data key, and waits after a rejected connection instead of retrying in a loop. The setup wizard asks for the data key and keeps settings it doesn't ask about. |

![Overview in the KaBor theme: one card per asset with REAL and SANDBOX tags, price, 24 h change, sparkline and combined R](img/overview.jpg)

![An asset card expanded on hover: each bot with its mode and R, the open trade, trades and win rate](img/asset-hover.jpg)

![Asset page: totals of the asset, price chart with 1 week / 1 month / 6 months, and a table with every bot](img/asset-page.jpg)

## Big update: what's new in 9.x

Version 9 is the biggest change since 8.x. The main new feature is that **a bot can run several strategies at once**. Every 9.x feature in one table:

| Area | What's new |
|---|---|
| **Several strategies per bot** (9.1) | One instrument, up to 5 strategies, **one trade at a time**. The first valid signal opens the trade and blocks the others until it closes (TP, SL, the strategy's own exit, or manual). Opposite signals never close or flip it. The strategy that opened the trade manages it. |
| **Automatic priority** (9.1) | Each strategy is scored with the SQN of its own 90-day backtest. When two strategies signal on the same candle, the better score wins. Scores are recalculated daily and after every settings change. |
| **Own timeframe and settings** (9.2) | Each strategy has its own tab and its own timeframe. A 5m bot can run a 5m ORB, a 30m Keltner breakout and a 4h Supertrend; the bot builds each strategy's candles from its own. |
| **Own direction** (9.3) | Each strategy can be set to both sides, longs only or shorts only, without touching the others. |
| **Per-strategy performance** (9.1) | Live and backtest R by strategy, an equity curve for each, and the number of signals each one lost to the one-trade rule. |
| **Backtest breakdown** (9.3) | A floating window shows the strategies side by side and a timeline of every signal: entered, blocked by another strategy's trade, filtered, or stopped by a daily limit. It also shows who blocks whom, plus longs vs shorts, hours, weekdays and exit reasons for each strategy. |
| **Laptop analysis script** (9.3) | `herramientas/analizar_estrategias.py` asks the Pi for many backtests of one bot and writes an HTML report. It tests each strategy alone, the bot without each one, every direction and every priority order. It also shows **what the blocked signals would have made**. Standard library only. |
| **Analysis chart and plans** (9.0) | Draw levels, FVG and order-block zones, trend lines and a TradingView-style long/short position tool on real MFP candles, then turn them into a manual plan with one click. Claude reads the drawings through the new SMT tool `kabor_dibujos`. |
| **TradingView page** (9.0) | The full TradingView chart of the same market MFP uses (Binance perps, Hyperliquid for the Nasdaq), with automatic symbol mapping. |
| **Account stream** (9.4) | Orders, fills and positions come from the MFP account stream instead of REST polling. An entry now costs 1–3 REST reads instead of about 12, and a close costs none. A per-key limiter stays under MFP's 30 GETs per minute, and MFP rate-limit warnings are logged and sent to Telegram. |
| **Help and languages** (9.2.1–9.4.2) | A built-in guide in Spanish, English and French with screenshots in each language. Bot and strategy settings are in separate tabs, and the strategies' own settings and notes are translated. |

![A bot running three strategies: live and backtest R per strategy, an equity curve for each, and one card per strategy with its priority, score, trades and blocked signals](img/strategy-performance.jpg)

*The screenshots in this guide come from KaBor Quant 9.4 running against a simulated MFP feed with random-walk prices, so they show what the panel looks like, not trading performance.*

![Bot settings in tabs: the «Bot» tab plus one tab per strategy, here «RSI by levels» with its own 30m timeframe and direction](img/strategy-tab.jpg)

![Backtest breakdown window: strategies compared side by side and the curve of each one](img/backtest-breakdown.jpg)

![Signal timeline: one row per strategy with every long/short signal and what happened to it, the trades as bars, and a tooltip showing a signal blocked by another strategy's trade](img/signal-timeline.jpg)

**Versioning.** Significant changes raise the minor number (9.3 → 9.4); small fixes add a patch number (9.4 → 9.4.1).

## Architecture

KaBor is one Python process with seven modules. Strategies never touch the network: the engine feeds them closed candles, and only `ejecucion.py` talks to the MFP trading endpoints.

![KaBor Quant architecture: web panel, Claude and Telegram talk to the hub on the Raspberry Pi; strategies decide, ejecucion.py sends orders to the MyFundedPerps sandbox](img/architecture.png)

Each closed candle flows top to bottom:

1. The hub hands it to every bot's engine.
2. The strategies decide.
3. The engine manages the paper trade.
4. The executor mirrors the trade in each sandbox account, once the account and risk checks pass.

The account stream keeps the executor's view of orders and positions up to date without polling.

## Installation step by step

This walks through a fresh install on a Raspberry Pi. Any Debian or Ubuntu machine (PC, mini PC, VPS, WSL) works the same way; only step 1 changes.

**Why a Raspberry Pi?** KaBor runs 24/7. A Raspberry Pi costs a fraction of a PC, draws a few watts, is silent, and has more than enough power for 10–15 bots. A Pi 4 or 5 with 4 GB or more is comfortable; a Pi 3 works with fewer bots.

**Run only one copy.** Never run two KaBor instances with the same accounts enabled: each copy would send its own orders and both would share the same API limits. To move to another machine, stop the old one first and copy the whole folder with `data/` and `config.env`.

### 1. Prepare the machine

- Raspberry Pi: flash **Raspberry Pi OS (64-bit, Lite is enough)** with Raspberry Pi Imager. In its settings, set a user, Wi-Fi and enable SSH.
- Connect by SSH (`ssh user@raspberrypi.local`) and update: `sudo apt update && sudo apt full-upgrade -y`.
- Check Python: `python3 --version` must say 3.9 or newer (Raspberry Pi OS Bookworm ships 3.11, Trixie 3.13).
- Set the time zone if needed: `sudo timedatectl set-timezone Europe/Madrid` (KaBor also has `FP_LOCAL_TZ`).

### 2. Get the code

Either clone the repository:

    cd ~
    git clone https://github.com/borisvp1982-oss/kabor-quant.git kcbot2
    cd kcbot2

or download the release zip from GitHub (Releases → Source code) and unpack it into `~/kcbot2`. **The folder name becomes the service name** (`kcbot2` here); keep it short, without spaces.

### 3. API keys: what you need

KaBor uses up to three kinds of MFP keys. Create them in MyFundedPerps → **Settings → API Keys → Create API Key**.

| Key | Environment / level | What for | Where it goes |
|---|---|---|---|
| **Data key** (required) | **Live**, **Read only** | Prices and candles. Since **1 Dec 2026, 17:00 UTC**, the MFP market stream accepts only connections with a live key and compression. Without it no bot gets prices, not even on paper. | `config.env` → `FP_DATA_KEY=fp_live_…` (the wizard asks for it). If empty, KaBor uses the key of your first live account in Accounts. |
| **Sandbox key** (optional) | **Test (Sandbox)**, **Read And Trade** | Orders in sandbox accounts. One key sees all your sandbox accounts (up to 10, \$100,000 each). | Panel → Accounts. |
| **Live key** (optional) | **Live**, **Read And Trade**, ideally limited to one challenge account | Orders in a live account, behind the [live guards](#live-accounts-and-their-guards). | Panel → Accounts, with the typed confirmation. |

The market stream allows **5 connections per key**; KaBor uses 2 for prices, plus one account-stream connection per account. If you use the same live key in other programs, create a separate read-only key for `FP_DATA_KEY`.

### 4. Install

    chmod +x install.sh bot.sh
    ./install.sh

`install.sh` (run it as your normal user, not with sudo; it asks for your password when needed):

1. installs `python3`, `python3-venv` and fonts with apt;
2. creates a virtual environment in `venv/` with **`websockets`** (compressed WebSocket, required by MFP), `websocket-client` and `pillow` (charts in Telegram alerts);
3. runs the setup wizard (step 5) if there is no `config.env` yet;
4. runs `--comprobar` (step 6);
5. installs and enables the system service `kcbot2`, which starts at boot and restarts itself if it stops.

### 5. Configure

    ./bot.sh usuario          # panel user: name and a password of 10+ characters (stored as a scrypt hash)
    ./bot.sh configurar       # wizard: port, sandbox key, data key, HTTPS, optional API token

In the wizard:

- **Port:** 8083 by default.
- **Sandbox key:** optional; it becomes the "Principal" account. You can add accounts later in the panel.
- **Data key:** paste your read-only live key (`fp_live_…`).
- **HTTPS:** answer `1`. A self-signed certificate is created in `data/tls/`; the browser warns once. If you will only use Tailscale or another HTTPS proxy, answer `0` and set `FP_WEB_PROXY_HTTPS=1`.

Everything is saved in `config.env`, readable only by your user. Settings the wizard doesn't ask about (such as the SMT token) are kept.

### 6. Check and start

    ./bot.sh comprobar        # every line should read [ok]; sends no orders
    ./bot.sh reiniciar
    ./bot.sh panel            # prints the panel address, e.g. https://192.168.1.50:8083/

`comprobar` checks the market feed (with your data key), candle history, live subscription, clock offset, strategies, charts, accounts, trading policies and HTTPS. Open the address in a browser, accept the certificate warning once, and sign in.

Within a minute or two every bot should go from **"Loading history"** to **"Looking for signals"** with a live price. If they stay on "Loading history", see [Troubleshooting](#troubleshooting).

### 7. First steps in the panel

1. **Settings → Language** (Spanish, English, French) and **Themes** (KaBor, Tierra, Cristal, Lima, Classic).
2. **Accounts → Add account:** paste the sandbox key, press "Find this key's accounts", pick one, set a risk multiplier if needed.
3. **New bot:** pick a strategy (start with *Keltner Breakout* or *EMA crossover*), symbol, timeframe and risk. It starts on **paper**.
4. Let it run on paper. When you trust it, **Settings → Bot tab → Execution in accounts → Mode `sandbox`**, tick its accounts and save. See [Workflow](#workflow-backtest--paper--sandbox).
5. Optional: **Alerts** for Telegram, and `./bot.sh conector` for the [SMT connector](#smt-the-mcp-connector-for-claude).

### Remote access

Never open the panel port on your router. To use the panel from your phone, install it as an app, or connect Claude through the SMT connector, follow [Remote access, phone app and the SMT connector](#remote-access-phone-app-and-the-smt-connector).

### Daily commands

| Command                    | What it does                                                         |
|----------------------------|----------------------------------------------------------------------|
| `./bot.sh logs`            | Live log of every bot                                                |
| `./bot.sh estado`          | Is the service running                                               |
| `./bot.sh reiniciar`       | Restart all bots                                                     |
| `./bot.sh parar` / `arrancar` | Stop / start the service                                          |
| `./bot.sh comprobar`       | Checks feed, strategies, charts, accounts and HTTPS; sends no orders |
| `./bot.sh probar FILE`     | Backtests a strategy file on real MFP candles without installing it  |
| `./bot.sh informe`         | ZIP report of every bot                                              |
| `./bot.sh pruebas`         | Runs the automatic tests (57, none connects to MFP)                  |
| `./bot.sh cerrar-sesiones` | Logs out every device (lost phone)                                   |

`config.env` also holds `FP_MAX_BOTS` (active bots at once, 10 by default; raise it on a Pi 4/5), `FP_LOCAL_TZ` and the panel options.

## Upgrading from an older version

Always back up first, and keep the zip in your home folder, not inside the install folder.

1. **If a bot trades a live account, wait until it has no open trade.** Stopping the service doesn't close positions, but nothing will manage them while it is stopped.
2. Stop, back up, install the new dependency, unpack, start:

        cd ~/kcbot2 && ./bot.sh parar
        cd ~ && tar czf kcbot2_backup_$(date +%Y%m%d_%H%M).tgz --exclude=venv kcbot2
        ~/kcbot2/venv/bin/pip install websockets
        unzip -o ~/kabor_X.Y.Z_raspberry.zip -d ~/kcbot2      # or: cd ~/kcbot2 && git pull
        cd ~/kcbot2 && ./bot.sh arrancar

3. **From 9.7.4 or older:** add the data key, either `./bot.sh configurar` or a line `FP_DATA_KEY=fp_live_…` in `config.env`, then `./bot.sh reiniciar`.
4. Reload the panel (Ctrl+F5, or close and reopen the tab on a phone).

**Rolling back:**

    cd ~/kcbot2 && ./bot.sh parar
    cd ~ && mv kcbot2 kcbot2_discarded && tar xzf kcbot2_backup_YYYYMMDD_HHMM.tgz
    cd ~/kcbot2 && ./bot.sh arrancar

Your bots, trades, accounts and settings live in `data/` and `config.env`; updates never touch them.

## Accounts and API keys

One `fp_test_` key is enough to connect every sandbox account you own; each bot then picks which accounts it trades.

1.  **Add the account in KaBor.** Panel → **Accounts** → Add account: a name, the key, then "Find this key's accounts" and pick one. Set a **risk multiplier** if needed (0.5 = half the bot's risk in this account). Keys are saved in `data/cuentas.json`, readable only by your user, and the panel shows only their last 4 characters.

2.  **Turn on "Send orders".** This is the global switch.

3.  **Point a bot at it.** Bot → Settings → «Bot» tab → Execution in accounts → Mode `sandbox` (or `real`), tick its accounts, set risk per trade (start at 0.25 % or a fixed \$ amount) and save.

4.  **Check.** `./bot.sh comprobar` reads every account and its trading policy without sending orders.

A bot sends orders only when **both** switches are on: "Send orders" in Accounts and the bot's Mode. Otherwise it stays on paper. A sandbox bot never uses a live account, and a real bot uses only the live accounts you tick: there is no default live account.

The **Accounts** page shows each account's P&L today, the MFP daily-loss bar with the auto-lock mark, balance, equity, drawdown room, account-stream status, API reads per minute, the bots using it and a lock button. The bot dashboard's **Real result** box shows what each account actually made, in \$ and R, from `ejecuciones.csv`.

**How the model maps to API calls**

| The strategy model…                                             | KaBor calls                                                                                                                                                                    |
|-----------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| gives a signal                                                  | `GET account` for the daily-loss room (the trading policy is cached for 10 minutes and the price comes from the market feed), then `POST /v1/orders` market order with `stop_loss_price` (and `take_profit_price` if fixed) and an `Idempotency-Key`; the fill and the new position arrive on the account stream |
| moves the stop or target (break-even, trailing, dynamic target) | `PUT /v1/positions/{id}/exit-orders` with `expected_position_size` and `expected_orders`; a 409 rereads and retries once                                                       |
| takes a partial                                                 | `POST /v1/positions/{id}/close` with a `size`                                                                                                                                  |
| exits at a candle close                                         | `POST /v1/positions/{id}/close`, market                                                                                                                                        |
| — the account hits SL/TP on its own                             | the account stream's `position closed` event, then `GET /v1/positions/{id}` for the realized P&L, fees and funding; the net result goes to `ejecuciones.csv` |
| account lock with "close everything"                            | `POST close-all-positions` + `cancel-all-orders`                                                                                                                               |

Order IDs follow `kc<bot>-<account>-<candle>-<side>`, so one signal sent to two accounts never collides, and a retry never doubles an order.

## Live accounts and their guards

Live trading is opt-in, per account and per bot, and protected by guards that the sandbox doesn't need. The reference setup is a 10k evaluation account with one bot, gold only, at a fixed \$5 risk.

> ⚠️ **Real money.** Orders on a live account can lose money and can fail an evaluation or breach a funded account's rules, through strategy losses, slippage, bugs, network problems or MFP outages. Only move a bot to `real` after it has proven itself on paper and sandbox, start with the smallest fixed risk, and keep watching it. You are responsible for every order it sends; the software comes without warranty (Apache 2.0).

**Adding a live account.** Accounts → Add account with an `fp_live_` key. KaBor then requires:

- the **account ID** (no "first active account" guessing);
- typing the confirmation **`OPERAR EN REAL`**;
- an **automatic lock**, which cannot be turned off for live accounts.

**Default guards** for a live account (editable in its form, all enforced before every order):

| Guard | Default | Effect |
|---|---|---|
| Allowed assets | XAU | Bots on any other asset can't send orders to this account |
| Max risk per trade | \$10 | An order whose stop would risk more is refused (⛔ Telegram alert) |
| Max notional per trade | \$5,000 | Same, for position size |
| Total loss lock | \$200 | Once the account has lost this much since it was added, it locks |
| Daily auto-lock | \$150, until the next day, closes the bots' trades, strict | Can't be lifted early |
| Manual plans | Not allowed | SMT plans never go to a live account |

Live keys only talk to `developers.myfundedperpetuals.com`, with MFP's live limit of 60 GETs per minute. A bot switched to **real** starts a new stage, and its trade table shows the exact amount MFP booked for each trade, in bold, net of fees and funding.

## Remote access, phone app and the SMT connector

At home, the panel works at `https://<pi-ip>:8083` with KaBor's own certificate (the browser warns once). Three things need more than that:

| You want… | You need | Recommended |
|---|---|---|
| The panel away from home | A private route to the Pi | **Tailscale** (`tailscale serve`) |
| The **phone app** (installable panel) | HTTPS with a **valid** certificate: Android and iPhone don't install web apps from a self-signed certificate | **Tailscale** (`*.ts.net` certificate) |
| **Claude connected through SMT** | A **public** HTTPS address: Claude's servers call the connector from the internet | **Tailscale Funnel**, publishing only `/mcp` |

**Without a public HTTPS address, Claude can't reach SMT.** Tailscale is the simplest way and is free for personal use; alternatives are at the end of this section.

### Step 1. Tailscale on the Pi

1. Create a free account at tailscale.com (Google, Microsoft, GitHub or Apple login).
2. On the Pi:

        curl -fsSL https://tailscale.com/install.sh | sh
        sudo tailscale up            # opens a login link: open it and approve the Pi

3. In the Tailscale admin console → **DNS**: turn on **MagicDNS** and **HTTPS Certificates**.
4. Find the Pi's name: `tailscale status` (for example `kabor.tail1234.ts.net`).

### Step 2. The panel through Tailscale

Publish the panel inside your tailnet only (never on the internet):

    # if KaBor runs its own HTTPS (you answered 1 in ./bot.sh configurar):
    sudo tailscale serve --bg https+insecure://127.0.0.1:8083
    # if KaBor runs plain HTTP (you answered 0):
    sudo tailscale serve --bg http://127.0.0.1:8083

Then add `FP_WEB_PROXY_HTTPS=1` to `config.env` and `./bot.sh reiniciar`, so session cookies stay secure behind the proxy. `tailscale serve status` shows the address: `https://<name>.<tailnet>.ts.net`. The home address `https://<pi-ip>:8083` keeps working.

### Step 3. Tailscale on the phone

Install **Tailscale** from the App Store or Google Play, sign in with the same account, and switch it on. Open `https://<name>.<tailnet>.ts.net` in the browser: no certificate warning.

**Leave Tailscale connected.** Without an exit node it only carries traffic to your own devices (the Pi); the rest of the phone's internet goes out normally, and the battery cost is small. A web app can't switch a VPN on or off. If you want automation: on iPhone, Tailscale's *VPN On Demand* connects by network type (for example only on mobile data); on Android you can exclude apps from Tailscale; both have a quick toggle (Control Center / quick settings).

### Step 4. Install the KaBor app

Open the panel at the `ts.net` address and sign in, then:

- **Android (Chrome or Brave):** menu ⋮ → **Install app** (or **Add to Home screen**).
- **iPhone (Safari):** Share → **Add to Home Screen**.
- **Windows / Mac (Chrome or Edge):** the install icon in the address bar.

It opens full screen with the KaBor icon. Settings → **Mobile app** explains it too.

**No install option?** You are on the self-signed address (`https://<pi-ip>:8083`): use the `ts.net` one. On iPhone, only Safari can add it. If the old icon or an old version persists, remove the app and add it again.

### Step 5. Connect Claude (SMT)

1. Create the connector token and restart:

        ./bot.sh conector        # prints the path /mcp/<token>
        ./bot.sh reiniciar

2. Publish **only** the `/mcp` path on the internet with Funnel (port 443, 8443 or 10000):

        # KaBor with its own HTTPS:
        sudo tailscale funnel --bg --https=8443 --set-path=/mcp https+insecure://127.0.0.1:8083/mcp
        # KaBor with plain HTTP:
        sudo tailscale funnel --bg --https=8443 --set-path=/mcp http://127.0.0.1:8083/mcp

   The first time, Tailscale may print a link to enable Funnel for your tailnet: open it and approve. Check with `tailscale funnel status`.

3. In Claude: **Settings → Connectors → Add custom connector**, name it `SMT` and paste:

        https://<name>.<tailnet>.ts.net:8443/mcp/<token>

   Custom connectors depend on your Claude plan. SMT needs no API key.

4. Test it: ask Claude "use SMT and show me my bots".

**The token is the password.** Anyone with the full URL can read your bots and create *pending* plans (never confirm or trade them). Don't share it; to change it, delete `FP_MCP_TOKEN` from `config.env`, run `./bot.sh conector` again, restart and update the URL in Claude. The panel stays private: Funnel only publishes `/mcp`.

### Alternatives to Tailscale

- **Your own VPN** (WireGuard on the Pi or the router's built-in VPN): private access with no third-party service. It needs a UDP port forwarded and a public IP (not CG-NAT); the certificate stays self-signed, so the phone app may not install. It doesn't give Claude a public address.
- **Cloudflare Tunnel, or your own domain** with a reverse proxy (Caddy, nginx) and Let's Encrypt: a public HTTPS address for SMT. Publish only `/mcp/…`, never the whole panel.

## Panel and Telegram alerts

The panel is where every bot is created, tuned and watched, and Telegram is where the trader hears about every signal without opening it.

![KaBor Quant sign-in screen in English: 3D gem logo, the subtitle 'Modular trading system for MyFundedPerps · Powered by Claude via MCP', and the login form over an encrypted connection](img/login.jpg)

The panel is available in Spanish, English and French (Settings → Language).

The **Overview** shows the totals of all bots and, by default, one card per **asset** (see [What's new in 9.5–9.7](#whats-new-in-95-97)); the "By bot" switch shows one card per bot instead, as in 9.4. A live price strip runs on top. Clicking an asset opens its page with every bot's breakdown; clicking a bot opens its dashboard, and **Settings** goes straight to its configuration.

![A bot's dashboard: today and week P&L against its limits, a live candle chart with the Keltner channel lines, the strategy's status sentence and the simulated trade panel](img/bot-dashboard.jpg)

Each **bot dashboard** draws the strategies' lines on a live chart and says in one sentence what each strategy is waiting for.

**Panel sections**

| Section                          | What you do there                                                                                                                         |
|----------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------|
| Summary                          | Totals of all bots, one card per asset (or per bot), live feed status, accounts, Raspberry Pi health, ZIP report                          |
| Asset page                       | Totals of one asset, price chart (1 week / 1 month / 6 months), every bot's mode, accounts, R, trades, win rate, profit factor and position |
| Bot (Dashboard / Settings)       | Live chart with the strategies' lines, open trade, per-strategy performance, activity log; settings in tabs: the bot's own, then one per strategy |
| New bot                          | Any installed strategy, or a "Manual plan" bot for SMT plans                                                                              |
| Statistics                       | Filterable stats across bots, by period, side and unit (R or \$)                                                                          |
| Analysis                         | TradingView chart of the same market MFP uses, with automatic symbol mapping                                                              |
| Plans                            | Analysis chart with drawings and the position tool; manual plans created by you or by Claude                                             |
| Journal, Monitor, Portfolio      | Notes and tags per trade; drift monitor against each bot's backtest; several bots combined as one account                                 |
| Payouts and expenses             | Payouts, costs and refunds in euros with receipts, for tax reporting                                                                      |
| Accounts                         | Each sandbox or live account: today's P&L, MFP daily-loss bar with the auto-lock mark, balance, equity, drawdown room, account-stream status, API reads per minute, bots using it, lock button |
| Strategies                       | Installed files, which bots use them, upload, download, remove                                                                            |
| Global risk, Instruments, Alerts | Cross-bot limits; MFP markets; Telegram setup and which alerts to send                                                                    |
| Settings                         | Password, two-step verification, open sessions per device, UI language, themes (KaBor, Tierra, Cristal, Lima, Classic and your own JSON themes), menu on the side or on top, mobile app, system log |
| Help                             | The full user guide in Spanish, English and French, with a settings reference generated from the code                                    |

**Telegram setup:** create a bot with @BotFather, paste its token in Alerts → Check, send `/start` to it, then "Detect my chat" and "Send test message". Commands include `/estado` (status), `/cuentas` (accounts) and `/bloquear <account> [hours]` (lock an account).

Each alert carries a chart rendered on the Pi: the candles, the strategy's lines, entry, SL and TP, plus the risk in \$. Below is a real alert from the NY-open ORB bot on BTC 5m.

<img src="img/telegram-alert.png" width="420" alt="Telegram alert: SHORT opened on BTC ORB 5m with chart, entry, SL, TP and risk" />

## Example strategy: Keltner Breakout

Keltner Breakout (`keltner_ruptura.py` v1.1) is the reference strategy. On BTC 30m it made +266R over 513 trades from Sept 2019 to Oct 2026, with a worst drawdown of 15.2R and 7 of 8 years positive (system backtest on MFP candles, 0.06 % round-trip fees).

It came out of testing every Keltner variant on 2019–2026 MFP data. Mean reversion to the channel lost on every timeframe. Breaking out of the outer band and riding until price returns to the mean was the only family that stayed positive out of sample.

**Rules (long; short is the mirror)**

1.  **Channel:** EMA(50) ± 3.75 × ATR(50) (Wilder ATR).

2.  **Signal:** a candle closes above the outer upper band while the previous candle closed below it. It must be a cross, not just a close outside.

3.  **Filter:** ADX(14) of that candle ≤ 28, so only breakouts from a market without trend count. This cut the worst drawdown by more than half.

4.  **Entry:** at the open of the next candle.

5.  **Stop:** below the low of the breakout candle, with an optional ATR buffer.

6.  **Exit:** at the close of the first candle back below the channel mean. There is no take-profit, so winners run.

**Parameters exposed in the panel**

| Key                | Default         | Purpose                                          |
|--------------------|-----------------|--------------------------------------------------|
| `kr_len`           | 50              | EMA and ATR period of the channel                |
| `kr_out` / `kr_in` | 3.75 / 2.75     | Outer and inner band multipliers                 |
| `kr_adx_max`       | 28              | Trade only if ADX is at most this (0 = off)      |
| `kr_fvg`           | off             | Optional 1h/4h Fair Value Gap filter             |
| `kr_sl`            | breakout candle | Stop on the breakout candle or on the inner band |
| `kr_sl_buf`        | 0.0             | Stop buffer in ATR                               |
| `kr_salida`        | mean            | Exit at the mean, or at a fixed RR               |

**Results**

| Test                                                      | Trades | Result                           | Worst drawdown |
|-----------------------------------------------------------|--------|----------------------------------|----------------|
| BTC 30m, ADX ≤ 28, backtest 2019–2026                     | 513    | +266R                            | 15.2R          |
| BTC 30m, no ADX filter, backtest 2019–2026                | 1,092  | +434R                            | 36.7R          |
| XAU 30m, forward test on MFP feed, 42 days to 23 Nov 2026 | 49     | +20.4R (PF 1.65, 38.8 % winners) | 8.5R           |

The edge comes from a few large moves. It wins about 1 trade in 3 and can lose 12–16 in a row, so size the risk so that streak fits inside the account's drawdown: at 0.25 % per trade, 13 losses cost about 3 %.

**The heart of the code** — the whole signal logic is one method:

``` python
def senales(self):
    P = self.P
    if self.c is None or self.mid is None or self.a is None:
        return []
    t, o, h, l, cl = self.c
    up, lo = self._bandas(P["kr_out"])
    prev, self.prev_bands = self.prev_bands, (cl, up, lo)
    if prev is None:
        return []
    pcl, pup, plo = prev
    if pcl <= pup and cl > up:
        side = 1                       # long breakout
    elif pcl >= plo and cl < lo:
        side = -1                      # short breakout
    else:
        return []
    stop = (l if side == 1 else h) - side * P["kr_sl_buf"] * self.a
    sig = {"side": side, "sl": stop}
    if P["kr_adx_max"] and (self.adx is None or self.adx > P["kr_adx_max"]):
        sig["rechazo"] = "adx_alto"    # logged as filtered, not traded
    return [sig]
```

The exit is a second small method: `salida()` returns `"MEDIA"` when the close crosses back over the mean, and KaBor closes the real position at market.

## How to create your own strategy

A new strategy is one Python file of about 50 lines. It decides only **when** to signal and **where** the stop goes; it never calls the MFP API.

KaBor does the rest identically in live trading, backtests and alerts: entry at the next candle's open, common filters (direction, session hours, higher-timeframe trend, min/max stop), management (stop, target, break-even, partials, trailing, max duration), daily limits and stats. Those common settings appear automatically in the form of every strategy.

**Step 1 — Write the file.** A complete EMA-crossover strategy in its shortest form. The package ships a fuller, commented version as \`estrategias/cruce_emas.py\`, with a trend-EMA filter and a choice of RR or opposite-cross exit:

``` python
from nucleo import F, EMA, Base

ID = "ema_cross"                     # unique: lowercase, digits, _
NOMBRE = "EMA crossover"
VERSION = "1.0"
DESCRIPCION = "Long when the fast EMA crosses above the slow one; short on the opposite cross."

PARAMETROS = [
    F("ce_fast", "EMAs", "Fast EMA", "int", 9, "", min=2, max=500),
    F("ce_slow", "EMAs", "Slow EMA", "int", 21, "", min=3, max=1000),
    F("ce_sl_atr", "Stop", "Stop (ATR)", "float", 1.5, "", min=0.1, max=20, step=0.1),
    F("ce_rr", "Objetivo y salidas", "RR", "float", 2.0, "", min=0.1, max=20, step=0.1),
]
LINEAS = [{"key": "fast", "nombre": "Fast EMA", "color": "gold", "estilo": "continua"},
          {"key": "slow", "nombre": "Slow EMA", "color": "blue", "estilo": "continua"}]


def validar(P):
    return ["Fast EMA must be shorter than slow EMA"] if P["ce_fast"] >= P["ce_slow"] else []


def calentamiento(P):
    return 4 * P["ce_slow"]          # candles the indicators need before trading


class Estrategia(Base):
    def __init__(self, P, motor):
        super().__init__(P, motor)
        self.f, self.s = EMA(P["ce_fast"]), EMA(P["ce_slow"])
        self.vf = self.vs = self.prev = None

    def actualizar(self, vela):          # start of each closed candle
        self.c = vela
        self.vf, self.vs = self.f.update(vela[4]), self.s.update(vela[4])

    def rr(self):                        # fixed RR target
        return self.P["ce_rr"]

    def senales(self):                   # at each candle close
        out, atr = [], self.m.atr
        if None not in (self.vf, self.vs, atr) and self.prev is not None:
            cl, diff = self.c[4], self.vf - self.vs
            if self.prev <= 0 < diff:
                out.append({"side": 1, "sl": cl - self.P["ce_sl_atr"] * atr})
            elif self.prev >= 0 > diff:
                out.append({"side": -1, "sl": cl + self.P["ce_sl_atr"] * atr})
        if self.vf is not None and self.vs is not None:
            self.prev = self.vf - self.vs
        return out

    def lineas(self):
        return {"fast": self.vf, "slow": self.vs} if self.vs is not None else {}

    def texto(self):
        return "Warming up." if self.vs is None else \
            "Fast EMA {} slow EMA.".format("above" if self.vf > self.vs else "below")
```

**Step 2 — Test it on real MFP candles** without installing it:

    ./bot.sh probar estrategias/cruce_emas.py --simbolo BTC --tf 15m --dias 60
    ./bot.sh probar estrategias/cruce_emas.py --simbolo BTC --tf 15m --dias 60 --ajuste ce_salida="cruce contrario"

**Step 3 — Install it.** Panel → Strategies → "Check and install", or drop the file in `estrategias/` and press "Reread folder". The file is syntax-checked and smoke-tested on sample candles first; a broken file is rejected with its line number.

![Strategies page: upload and 'Check and install' a .py file, then one card per installed strategy with version, author, description, the bots using it and a 'New bot with this one' button](img/strategies.jpg)

**Step 4 — Create a bot.** Strategies → "New bot with this one". Run it on paper first, then switch Mode to `sandbox`.

**What a strategy can return, and what happens in the account**

| Strategy returns                            | In the MFP account                           |
|---------------------------------------------|----------------------------------------------|
| `{"side": 1, "sl": price}` from `senales()` | Market order with SL attached, sized by risk |
| `rr()` or `"tp"` in the signal              | TP attached to the order                     |
| `objetivo(pos)` (dynamic target)            | TP placed and moved candle by candle         |
| `salida(pos)` returns a reason              | Market close at the candle close             |
| `nivel_be(pos)`                             | Partial close and stop moved to entry        |
| `"rechazo": "<code>"` in a signal           | Logged as filtered; no order                 |

**What the strategy has at hand:** `self.P` (all settings), `self.m.atr`, `self.m.prev` (previous candle), `self.m.pos` (open trade, read-only), `self.m.hora(t)` (local hour and weekday), and incremental indicators `EMA`, `SMA`, `RMA`, `RSI`, `Ventana(n)`. A candle is `(t_ms, open, high, low, close)`.

**Rules that keep live and backtest identical**

- Never look ahead: use only the current and earlier candles.

- Use the candle time `vela[0]` (UTC ms), never the system clock.

- The stop must sit beyond the signal close; otherwise the entry is discarded and no order is sent.

- Bound the stop distance in ATR: tiny stops create huge sizes and fees eat the trade.

- Save any extra state in `guardar()` / `cargar()` so the model and the real position resume together after a restart.

### Create a strategy with Claude: example prompt

You don't need to write the file by hand. Attach `ESTRATEGIAS.md` and `estrategias/cruce_emas.py` to a Claude chat and describe the idea with this structure. Precise rules, explicit parameters and the safety requirements are what make the first file pass `probar` without rework.

``` text
Write a strategy file for KaBor Quant. Follow ESTRATEGIAS.md exactly and use
cruce_emas.py as the style reference.

Idea: "Morning range breakout" on XAU 15m.
- Range: high and low of the candles between 08:00 and 09:00 local time
  (use self.m.hora(t), never the system clock).
- Long: first 15m candle after 09:00 that closes above the range high.
  Short: first close below the range low. At most one trade per day.
- Stop: opposite side of the range plus 0.1 ATR. Skip the day if the
  range is wider than 2 ATR.
- Target: 2R. Exit at the close of the 16:00 candle if still open.
- Panel parameters: range start and end hour, max range width (ATR),
  stop buffer (ATR), RR, exit hour. Prefix every key with mr_.

Requirements:
- Closed candles only; no look-ahead.
- The stop must sit beyond the signal close; otherwise return no signal.
- Save the day's range in guardar()/cargar() so a restart mid-day keeps it.
- Include validar(), calentamiento(), LINEAS for the range high and low,
  texto() and indicadores(), and a SALIDAS name for the time exit.

Return the complete .py file, then list the edge cases you handled.
```

Then test and install it like any other file:

    ./bot.sh probar estrategias/rango_manana.py --simbolo XAU --tf 15m --dias 90

If `probar` reports an error or the results look wrong, paste its output back into the same chat and ask for a fix. With the SMT connector enabled, Claude can also check your levels against real candles before you decide.

## Workflow: backtest → paper → sandbox

Every strategy goes through the same three stages on the same MFP prices, so a result in one stage carries over to the next.

1.  **Backtest.** `./bot.sh probar` or the panel backtester on MFP history (up to 60,000 candles), with the same fees and rules as live. External candle CSVs of the same market can extend the history. Then stress the result with the **Monte Carlo + prop challenge simulator** and the **walk-forward optimizer** to see whether the edge survives outside the period it was tuned on. Under 30 trades, a backtest says little.

2.  **Paper.** Create a bot. It trades the live MFP feed on closed candles with no orders sent, and logs every trade to `operaciones.csv` with MFE and MAE.

3.  **Sandbox.** Switch the bot's Mode to `sandbox` and tick its accounts. The paper model keeps deciding; the executor mirrors it in each account and logs the real fill, P&L in \$ and real R to `ejecuciones.csv`.

4.  **Real.** When a strategy has proven itself in sandbox, switch the bot to `real` with a live account (see [Live accounts](#live-accounts-and-their-guards)). Its paper and sandbox trades are archived as previous stages, and from then on every trade shows the exact amount MFP booked.

5.  **Compare.** The Statistics page and the ZIP report put model and real results side by side, so slippage and missed fills are visible per trade.

**What the Statistics page shows:** result, profit factor, win rate, expectancy and SQN, max drawdown with dates, streaks, an equity and drawdown curve, a P&L calendar, a weekday × hour heatmap, R distribution, exit reasons, duration vs result, MFE/MAE analysis and a bot ranking.

![Statistics page: result, profit factor, win rate, expectancy, max drawdown, recovery factor, streaks and best/worst trade, above a linked equity curve and drawdown chart (simulated data)](img/statistics.jpg)

**Analysing strategies from a laptop.** `herramientas/analizar_estrategias.py` needs only Python 3, with nothing to install. It runs a set of backtest variants on the Pi and writes an HTML report with CSVs:

- each strategy alone;
- the bot without each strategy;
- every direction of each strategy;
- every priority order.

The report also includes the blocked-signal cost, conflicts with the open trade, a 14-day signal timeline and signals by hour.

    python analizar_estrategias.py --pi https://YOUR-PANEL:8083 --usuario YOUR_USER --bot 3 --dias 90

Testing many variants and keeping the best one overfits. Change something only if it also improves on another period.

## SMT: the MCP connector for Claude

SMT is an MCP server built into KaBor that lets Claude act as an analyst for the trader: it reads live bots and results, checks the trader's levels against real MFP candles, and drafts trade plans. Claude can never confirm, trade or cancel an active plan; the trader approves every plan in the panel.

It solves a common problem for funded traders: good analysis, poor execution. The trader describes a setup in plain words ("if price reclaims the 4h FVG, long to the marked high"), Claude turns it into a plan with exact levels, and a dedicated "Manual plan" bot executes it without emotion.

**Tools exposed**

| Tool                       | Access          | What it does                                                                                                   |
|----------------------------|-----------------|----------------------------------------------------------------------------------------------------------------|
| `kabor_contexto`           | read            | Instruments, timeframes, manual-plan bots, live plans, server time                                             |
| `kabor_velas`              | read            | Candles for a symbol and timeframe, to verify FVGs, highs and lows                                             |
| `kabor_dibujos`            | read            | What the trader drew on the analysis chart: levels, zones (untouched, touched or filled), positions and trend lines |
| `kabor_bots`               | read            | Every bot: status, open position, R today/week/total, win rate, profit factor, drawdown, accounts, global risk |
| `kabor_operaciones`        | read            | Trade history                                                                                                  |
| `kabor_estadisticas`       | read            | Performance statistics                                                                                         |
| `kabor_planes`             | read            | Manual plans and their status                                                                                  |
| `kabor_crear_plan`         | write (pending) | Creates a plan as **PENDING** until the trader confirms it in the panel                                        |
| `kabor_cancelar_pendiente` | write           | Withdraws a plan that is still pending                                                                         |

**What a plan can hold:** side, entry condition (candle close beyond a level, or a **limit** at a level), stop, invalidation, expiry, a final TP plus an optional TP1 that closes a set % and moves the stop to break-even, and size by risk or in contracts. In a sandbox bot, KaBor watches the price live and sends a market order the moment a limit level is touched.

![Plans page with a pending plan created by Claude through MCP: long BTC 15m with a limit at 60,600, stop 60,150, TP1 61,500 with 50 % and break-even, TP2 62,400, R:R 4.0, size and risk, the analysis, and 'Confirm and activate' / 'Discard' buttons](img/plans.jpg)

This plan was created through the connector's `kabor_crear_plan` tool. It waits as **Pending** until the trader presses *Confirm and activate*.

![Plans page: analysis chart on real MFP candles with bearish and bullish FVG zones, a long position drawn with the position tool (entry, stop, TP1, TP and R:R) and the editable list of drawings](img/analysis-chart.jpg)

**Plans from the chart.** The trader marks the analysis on the Plans chart:

- levels and FVG zones (or «Mark FVGs» to find the open gaps);
- a long or short position with entry, stop, TP1 and TP.

Then «Create plan from chart» fills the plan form. Claude can read the same drawings through `kabor_dibujos` and check them against the candles before proposing a plan.

**Connecting it.** SMT needs a **public HTTPS address**, because Claude calls it from the internet. The step-by-step setup with Tailscale Funnel, publishing only `/mcp` so the panel stays private, is in [Step 5. Connect Claude (SMT)](#step-5-connect-claude-smt). It uses your Claude plan, with no separate API key. The token is the password: never share the URL.

**Typical session:**

1.  The trader shares a chart and the idea.

2.  Claude calls `kabor_contexto`, `kabor_dibujos` and `kabor_velas`, and flags problems: stop on the wrong side, low RR, ambiguous trigger, levels that don't match the candles.

3.  After the trader agrees in chat, Claude calls `kabor_crear_plan`.

4.  The trader confirms in the panel, and the bot executes and manages the trade.

5.  Later, Claude reviews results with `kabor_estadisticas`, keeping the quality of the analysis separate from the quality of the execution.

Every tool declares MCP **annotations**: a title and `readOnlyHint`, `destructiveHint`, `idempotentHint` and `openWorldHint`.

- Seven tools only read.
- `kabor_crear_plan` writes a *pending* plan.
- `kabor_cancelar_pendiente` cancels one.
- None of them leaves KaBor or touches an account.

## Risk and safety controls

KaBor is built to protect a funded account before it protects a trade: every order passes five layers of checks, and the trader can lock an account in one tap.

| Layer               | What it enforces                                                                                                                                                                                                                                                                                     |
|---------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Key and host check  | `fp_test_` keys only reach the sandbox host and `fp_live_` keys only the live host; live accounts need an ID, a typed confirmation and a mandatory auto-lock |
| Live guards         | Per live account: allowed assets, max \$ risk and notional per trade, total-loss lock, no manual plans (see [Live accounts](#live-accounts-and-their-guards)) |
| Pre-order checks    | Account active; trading policy free of blocks, exposure restrictions, platform halts and competition allowlists; remaining daily loss after a stop-out must stay above a set % (40 % by default); price not already past the stop; fee cost in R; market minimum size, max notional and max leverage |
| Per-bot guard       | Daily profit/loss limits in R or \$, max trades, max consecutive losses, session hours                                                                                                                                                                                                               |
| Global risk         | Daily and weekly P&L limits across all bots, and max open trades at once; "pause" until the next day or "stop" until re-enabled                                                                                                                                                                      |
| Account lock        | Manual (panel or Telegram `/bloquear`) or automatic on daily \$ loss/profit, % of MFP daily loss used, or trade count; optional close-all and cancel-all; "strict" mode cannot be lifted early                                                                                                       |

More safeguards:

- **Idempotent orders.** Only GET requests and writes with an `Idempotency-Key` are retried, so a network retry never doubles an order.

- **API read budget.** Each key stays under its GET limit (24 per minute in sandbox, where MFP allows 30; 60 on live). Periodic panel reads yield to trading, and a 429 makes every read on that key wait the full `Retry-After`.

- **Trader Lockout aware.** If the MFP web lockout is on, KaBor detects the first rejection, locks the account until the same time and stops touching it.

- **Foreign positions are left alone.** If a market already holds a position the bot did not open, it neither manages it nor opens another.

- **No stale signals.** After a restart, signals from old candles never send orders.

- **No reconnection storms.** If MFP rejects the market-data connection (key, compression or limits), KaBor waits 5 minutes or MFP's `Retry-After` instead of retrying, so it never burns the 30 connections per minute MFP allows per IP.

- **One bot per market per account,** so two bots never share a position.

- **Panel security.** scrypt password hashes, HttpOnly session cookies, CSRF protection, lockout after 5 failed logins in 15 minutes with a Telegram alert, built-in HTTPS.

### Compliance with the Builders Program rules

KaBor follows MFP's rules for bots and automation.

| MFP rule                                                          | KaBor today                                                                                                                                                                                                   |
|-------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Build and test with an `fp_test_` sandbox key                     | Every bot starts on paper, then sandbox; live is opt-in per account and bot, behind the live guards, and each key is bound to its own host |
| Use a live key and compression for market data (since 1 Dec 2026) | `FP_DATA_KEY` (read-only live key) and `permessage-deflate` via `websockets`; 2 market connections, within the 5 per key |
| Send an idempotency key when creating orders, reuse it on retries | Every order and close carries a fixed `Idempotency-Key` per bot, account and signal                                                                                                                           |
| Back off on 429 / 503 and honour Retry-After                      | A 429 waits the full `Retry-After` (up to 120 s) and pauses every read on that key; 503 retries back off; only reads and idempotent writes are retried; `X-RateLimit-Warning` headers are logged |
| Keep API keys out of browser code, URLs, logs and commits         | Keys live in `data/cuentas.json` (owner-only); the panel shows the last 4 characters; the public package excludes `data/` and a scanner blocks any key before zipping                                         |
| Use read-only access for watch-only tools                         | The SMT connector cannot trade; it only creates plans the trader must confirm                                                                                                                                 |
| Don't exploit simulated fills, price feeds or latency             | Signals use closed candles only; entries go at market at the next open with the real fill logged                                                                                                              |
| Use the WebSocket stream instead of polling                       | **Yes.** Market data uses the market WebSocket. Orders, fills and positions come from the account stream (`/v1/sandbox/stream` or `/v1/stream`, one connection per key, with resume). REST is only a fallback while the stream reconnects, plus one read per closed position for its exact P&L. |

## Troubleshooting

Start with the log: `./bot.sh logs` (live) or `journalctl -u kcbot2 --since "-15 min" --no-pager` (replace `kcbot2` with your folder name).

| Symptom | Likely cause | Fix |
|---|---|---|
| Every bot stuck on **"Loading history"**, no prices, no charts | Since 1 Dec 2026 MFP rejects market connections without compression or a live key. The log shows `compression_required`, `401` or "MyFundedPerps requires a live key" | Update to 9.7.6, `~/kcbot2/venv/bin/pip install websockets`, set `FP_DATA_KEY=fp_live_…`, `./bot.sh reiniciar`. After a rejection KaBor waits 5 minutes before trying again |
| Log: "MyFundedPerps pide esperar" or 429 | Too many connections or reads | Nothing to do: KaBor waits for MFP's `Retry-After`. Don't run a second copy or other tools with the same key |
| Sandbox accounts stay on **"connecting"** | Usually a consequence of the row above (all connections from your IP were used up) or an invalid key (401) | Fix the data key first; check the key in Accounts |
| Account says **403** | MFP blocks sandbox access after 90 days without buying a challenge | Buy or renew a challenge, or use paper |
| Panel doesn't load or F5 hangs | Before 9.7.5, hung chart requests could fill the browser's connections | Update; close the tab and reopen |
| Claude says the SMT connector can't connect | No public HTTPS address, Funnel off, wrong token or KaBor with its own HTTPS behind an `http://` target | Follow [Step 5](#step-5-connect-claude-smt); `tailscale funnel status`; use `https+insecure://` if KaBor runs its own HTTPS |
| No "Install app" option on the phone | Self-signed certificate | Open the panel at the `ts.net` address ([Step 4](#step-4-install-the-kabor-app)) |
| `./bot.sh logs` shows nothing | Wrong service name | The service is named after the folder: `systemctl status kcbot2` |
| Real trade shows `PENDIENTE` or no \$ amount | MFP hadn't booked the P&L yet | The reconciler fixes it within 2–10 minutes |
| A theme looks wrong after updating | Cached files | Ctrl+F5, or Settings → Themes and pick it again |

If something else breaks, `./bot.sh comprobar` and `./bot.sh informe` give a full picture without sending orders.

## Roadmap

KaBor Quant is public on GitHub and runs daily in sandbox on the MFP API and streams. The roadmap aims at the Builders Program **Builder** tier: a public release used by other MFP traders.

**Roadmap**

| Next | Why |
|---|---|
| Network resilience: cached DNS, longer backoff on transient errors, retry of lost partials and entries | Removes the intermittent "name resolution" failures seen on home networks |
| Installer for any Linux machine and a demo video | Lets other MFP traders install it in minutes outside a Raspberry Pi |
| Strategy gallery with documented backtests | Ready-to-test examples for new users |
| English and French Telegram alerts and system log | The panel and the help are already translated |
| Optional integration with the MFP MCP server and CLI | Account actions from Claude alongside SMT |
| La segunda opinión (9.8) | Claude reviews each closed trade against its plan and the candles, writes the note in the Journal, and reads the MFP evaluation status (daily loss left, drawdown, target) through SMT |
| Exact MFP amounts for sandbox bots | Sandbox trade tables show what MFP booked, like live bots |

**Tests.** `./bot.sh pruebas` runs 57 automatic tests in a few seconds, standard library only (`tests/`). None of them connects to MFP. They cover:

- the engine and backtester;
- several strategies per bot: one trade at a time, owner-managed exits, per-strategy direction and timeframe;
- the read limiter and 429 handling;
- the account stream against a local simulated sandbox;
- live accounts end to end against a simulated live host: guards, migration, exact net P&L and reconciliation;
- bot stages and real amounts;
- the MCP connector and its annotations;
- the translation dictionaries.

**License.** Copyright 2026 Borislav Vladimirov Petrakiev. KaBor Quant is released under the [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0): anyone may use, modify and redistribute it, commercially too, as long as they keep the `NOTICE` file and the copyright notices and mark their changes. The "KaBor Quant" name and logo are not licensed for other products, so forks must use their own.

Docs: [docs.myfundedperpetuals.com](https://docs.myfundedperpetuals.com)
