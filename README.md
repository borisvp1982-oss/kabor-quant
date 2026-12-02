# KaBor Quant

**Modular trading system for MyFundedPerps · Powered by Claude via MCP**

<p align="center"><img src="docs/img/overview.jpg" alt="KaBor Quant 9.7 overview in the KaBor theme: one card per asset with live price, 24 h change, a price sparkline and the combined R of its bots, with REAL and SANDBOX tags" width="900"></p>

**[Read the full guide →](docs/GUIDE.md)** · [Step-by-step installation](docs/GUIDE.md#installation-step-by-step) · [Upgrading from 9.4](docs/GUIDE.md#upgrading-from-an-older-version) · [Troubleshooting](docs/GUIDE.md#troubleshooting)

Self-hosted trading-bot platform for **MyFundedPerps (MFP)**:

- many strategy bots on one Raspberry Pi or any Linux machine;
- paper trading, **sandbox** execution, and, since 9.5, **live accounts behind strict guards**;
- a web panel with login and HTTPS, in Spanish, English and French, with its own design (KaBor and Tierra themes);
- bots grouped **by asset**, with a detail page per asset;
- Telegram alerts with charts;
- **SMT**, an MCP connector that lets Claude read the bots and your chart drawings and draft trade plans that you confirm in the panel.

> **Independent project, not affiliated with or endorsed by MyFundedPerps.**
> Nothing here is financial advice or a promise of profits or challenge passes. Backtest and paper results do not
> guarantee future results. Example strategies are for learning; backtest them before you trade them.

> ⚠️ **Live accounts use real money.** With an `fp_live_` key, KaBor sends real orders that can lose money and can
> fail an evaluation or breach a funded account's rules, through strategy losses, slippage, bugs, network or MFP
> outages. Live trading is **off by default** and needs a live account, its ID, the typed confirmation and a bot set
> to `real`. Prove every strategy on paper and sandbox first, start with the smallest fixed risk, keep the
> [live guards](docs/GUIDE.md#live-accounts-and-their-guards) on, and watch it. You alone are responsible for any
> order it sends. The software is provided "as is", without warranty (Apache 2.0, section 7).

## ⚠️ Important: MFP market data needs a live API key (since 1 Dec 2026)

Since **1 December 2026, 17:00 UTC**, the MFP market-data WebSocket requires:

1. **compression** (`permessage-deflate`), and
2. a **live API key** (`fp_live_…`, *read-only is enough*) in every connection.

**Every version before 9.7.5 stops receiving prices** (bots stuck on "Loading history"). 9.7.5 handles both. You need
a live MFP key **even to run bots on paper**: create a read-only one in MFP → Settings → API Keys (environment
**Live**, level **Read only**) and put it in `config.env` as `FP_DATA_KEY=fp_live_…`, or add your live account in
the panel's Accounts page (KaBor then uses that key for prices). See the
[guide](docs/GUIDE.md#3-api-keys-what-you-need).

## What's new since 9.4

| Version | Name | Highlights |
|---|---|---|
| **9.5** | Real money | Live accounts (`fp_live_`) behind guards: allowed assets, max risk and notional per trade, total-loss lock, mandatory auto-lock, typed confirmation, no manual plans on live. Bot stages (paper → sandbox → real) with archived history. Exact real P&L per trade read from MFP (net of fees and funding) with automatic reconciliation. |
| **9.6** | Navy & gold | New KaBor design: navy and gold from the logo, IBM Plex Sans + Plex Mono for every figure, flat terminal-style panels. New **Tierra** theme (warm cream, terracotta, mustard, forest green). Fonts bundled, works offline. |
| **9.7** | By asset | Bots grouped **by asset**: price, 24 h change, sparkline and combined R; hover (or tap) to expand; a detail page per asset with price chart and a per-bot table. "By asset / By bot" switch. |
| **9.7.5** | — | **Urgent:** compression and live key for the MFP market stream; no reconnection storm when MFP rejects a connection. |

Full changelog (Spanish): [`LEEME.md`](LEEME.md).

## Requirements

- Any Linux machine with **Python 3.9 or newer**: a Raspberry Pi 3 or newer (the reference setup: cheap, silent,
  always on), a PC or mini PC, a home server, a VPS, or WSL on Windows.
- An MFP account with API access: a **live read-only key for market data** (see above) and, for orders, an
  `fp_test_` sandbox key and/or a live key.
- Run **only one copy** with the same accounts.

## Quick start (Raspberry Pi OS / Debian / Ubuntu)

```bash
cd ~
unzip kabor_quant_publico_*.zip -d ~/kcbot2-src && mv ~/kcbot2-src/kabor_quant ~/kcbot2
# or: git clone https://github.com/borisvp1982-oss/kabor-quant.git ~/kcbot2
cd ~/kcbot2
chmod +x install.sh bot.sh
./install.sh              # virtualenv, dependencies (websockets, websocket-client, pillow) and system service
./bot.sh usuario          # panel user (password stored as a scrypt hash)
./bot.sh configurar       # answer 1 to HTTPS
nano config.env           # add FP_DATA_KEY=fp_live_… (read-only live key, needed for prices)
./bot.sh comprobar        # checks everything, sends no orders
./bot.sh reiniciar && ./bot.sh panel
```

Then: panel → Accounts → add your `fp_test_` key (MFP → Settings → API Keys, Test, Read And Trade).
For the panel away from home, the **phone app** and **Claude via SMT** you need Tailscale (free) or another HTTPS route: see
[Remote access, phone app and the SMT connector](docs/GUIDE.md#remote-access-phone-app-and-the-smt-connector).
Without a public HTTPS address Claude can't reach the connector.
The [step-by-step guide](docs/GUIDE.md#installation-step-by-step) explains every command and what you should see.

## Strategies

A strategy is one `.py` file in `estrategias/`. Start with `estrategias/cruce_emas.py` (EMA crossover, fully
commented) and read `ESTRATEGIAS.md`. Test any file on real MFP candles without installing it:

```bash
./bot.sh probar estrategias/cruce_emas.py --simbolo BTC --tf 15m --dias 60
```

## MFP API usage

- **Market data:** MFP market WebSocket with compression and a live key, at most 2 connections (history requests
  and live subscriptions). A rejected connection waits 5 minutes (or MFP's `Retry-After`) instead of retrying.
- **Orders, fills and positions:** the **account stream** (one connection per key, with resume). REST is only a
  fallback while it reconnects. Each key stays under its GET limit (24/min sandbox, 60/min live); a 429 pauses every
  read on that key for the full `Retry-After`.
- Every order carries a fixed `Idempotency-Key`, so retries never duplicate an order.
- API keys stay in `data/cuentas.json` and `config.env` (owner-only) and never appear in URLs, logs or the panel
  (last 4 characters only).

## Documentation

- [Builder's guide](docs/GUIDE.md): architecture, step-by-step installation, accounts and keys, live trading
  guards, remote access and the phone app, the panel, strategies, the SMT connector, risk controls and troubleshooting.
- Built-in help in the panel (Spanish, English, French), with a settings reference generated from the code.
- Spanish docs: [`LEEME.md`](LEEME.md) (changelog and install notes) and [`ESTRATEGIAS.md`](ESTRATEGIAS.md).
- [PDF guide](docs/KaBor_Quant_Builders_Guide.pdf) (version 9.4, older).

## License

Copyright 2026 Borislav Vladimirov Petrakiev. Licensed under the [Apache License 2.0](LICENSE): free to use,
modify and redistribute, including commercially, keeping the `NOTICE` file and the copyright notices.
The "KaBor Quant" name and logo are not licensed for other products: forks must use their own (see `NOTICE`).
