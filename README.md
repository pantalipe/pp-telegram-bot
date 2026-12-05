# pp-telegram-bot

Telegram bot for the PandaPoints ecosystem.

> "This bot will help you in the journey with the token PandaPoints - pandapointscoin.com"

## Commands

| Command | Description |
|---|---|
| `/hello` | Greet the user |
| `/contract` | Show the PandaPoints BSC contract address |
| `/site` | Show the official website |
| `/price_bnb` | Current PP price in BNB (live on-chain) |
| `/price_pbrl` | Current PP price in PBRL (buy limit + buy price) |

Prices are cached for 5 minutes (configurable via `CACHE_TTL_SECONDS`).

The bot also automatically deletes messages containing Ethereum addresses posted by non-admin users in group chats.

## Setup

### 1. Clone and install dependencies

```bash
git clone https://github.com/pantalipe/pp-telegram-bot.git
cd pp-telegram-bot
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env and set TELEGRAM_BOT_TOKEN
```

### 3. Run locally

```bash
python bot.py
```

### 4. Validate and deploy

Run the local suite with python -m unittest discover -s tests.
Run python bot.py --check-config with a fake token of the right format to
validate configuration without network or polling. The bot reports quote
timestamps in UTC and labels stale cached data.

For PM2, build the release-specific .venv and follow [the VPS cutover guide](docs/vps-cutover.md).
Do not start a second poller using the production token.

## Environment variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `TELEGRAM_BOT_TOKEN` | ✅ | — | Bot token from @BotFather |
| `BSC_RPC_URL` | ❌ | `https://bsc-dataseed.binance.org/` | BSC RPC endpoint |
| `CONTRACT_ADDRESS` | ❌ | `0xa59a4f398be9ee072aa800e489ce74429a4746f5` | PandaPoints contract |
| `CACHE_TTL_SECONDS` | ❌ | `300` | On-chain data cache duration |

## Project structure

```
pp-telegram-bot/
├── bot.py                 # Bot logic (~155 lines)
├── abi.json               # PandaPoints contract ABI
├── ecosystem.config.js    # pm2 config
├── requirements.txt
├── .env.example
└── .gitignore
```

## Stack

- [python-telegram-bot](https://python-telegram-bot.org/) v21
- [web3.py](https://web3py.readthedocs.io/) v6
- BSC mainnet via public RPC
