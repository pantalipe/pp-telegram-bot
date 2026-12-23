import argparse
import json
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from time import time

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
from web3 import Web3
from jobs_telegram import install_jobs

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

load_dotenv(Path(__file__).with_name(".env"), override=False)
BSC_RPC_URL = os.getenv("BSC_RPC_URL", "https://bsc-dataseed.binance.org/")
CONTRACT_ADDRESS = Web3.to_checksum_address(
    os.getenv("CONTRACT_ADDRESS", "0xa59a4f398be9ee072aa800e489ce74429a4746f5")
)
CACHE_TTL = int(os.getenv("CACHE_TTL_SECONDS", "300"))

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)
# HTTPX logs full Bot API request URLs at INFO, including the token.
for noisy_logger in ("httpx", "httpcore", "telegram.request"):
    logging.getLogger(noisy_logger).setLevel(logging.WARNING)

# ---------------------------------------------------------------------------
# Web3 / contract (instantiated once at module level)
# ---------------------------------------------------------------------------

with open(os.path.join(os.path.dirname(__file__), "abi.json")) as _f:
    CONTRACT_ABI = json.load(_f)

web3 = Web3(Web3.HTTPProvider(BSC_RPC_URL, request_kwargs={"timeout": 8}))
contract = web3.eth.contract(address=CONTRACT_ADDRESS, abi=CONTRACT_ABI)

# Cache: [timestamp, price_in_bnb, pbrl_limit_buy, pbrl_price_buy]
_cache: list = [0.0, 0.0, 0.0, 0.0]


def _refresh_cache() -> None:
    """Fetch on-chain data and update _cache. No-op if TTL has not expired."""
    global _cache
    if _cache[0] and time() - _cache[0] <= CACHE_TTL:
        return
    try:
        tok_liq = contract.functions.tokenLiquidity().call()
        bnb_liq = contract.functions.bnbLiquidity().call()
        pbrl = contract.functions.stables("PBRL").call()
        base = 100_000_000_000_000
        fee = base * 5 // 100
        numerator = (base - fee) * tok_liq
        denominator = (base - fee) + bnb_liq
        obq = numerator // denominator
        obq -= obq // 100
        price_bnb = base / obq / 1_000_000_000
        _cache = [time(), price_bnb, pbrl[0] / 1_000_000_000, pbrl[2] / 1_000_000_000]
    except Exception as exc:
        logger.error("Cache refresh failed: %s", type(exc).__name__)


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------


def _quote_time() -> str:
    stamp = datetime.fromtimestamp(_cache[0], timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    if time() - _cache[0] > CACHE_TTL:
        return f"{stamp} (cached)"
    return stamp


async def on_error(_update: object, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    logger.error("Telegram handler failed: %s", type(ctx.error).__name__)


async def cmd_hello(update: Update, _ctx: ContextTypes.DEFAULT_TYPE) -> None:
    name = update.effective_user.first_name
    await update.message.reply_text(f"Hello {name}! Welcome to PandaPoints 🐼")


async def cmd_contract(update: Update, _ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "PandaPoints contract on BSC:\n"
        f"`{CONTRACT_ADDRESS}`",
        parse_mode="Markdown",
    )


async def cmd_site(update: Update, _ctx: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("🌐 pandapointscoin.com")


async def cmd_price_bnb(update: Update, _ctx: ContextTypes.DEFAULT_TYPE) -> None:
    _refresh_cache()
    if _cache[1] == 0.0:
        await update.message.reply_text("⚠️ Could not fetch price. Try again later.")
        return
    await update.message.reply_text(
        f"💰 PandaPoints price: *{_cache[1]:.10f} BNB*\nUpdated: {_quote_time()}",
        parse_mode="Markdown",
    )


async def cmd_price_pbrl(update: Update, _ctx: ContextTypes.DEFAULT_TYPE) -> None:
    _refresh_cache()
    if _cache[2] == 0.0:
        await update.message.reply_text("⚠️ Could not fetch price. Try again later.")
        return
    await update.message.reply_text(
        f"🇧🇷 PandaPoints price in PBRL:\n"
        f"  Buy limit: *{_cache[2]:.4f} PBRL*\n"
        f"  Buy price: *{_cache[3]:.4f} PBRL*\n"
        f"Updated: {_quote_time()}",
        parse_mode="Markdown",
    )


_ETH_ADDRESS_RE = re.compile(r"0x[a-fA-F0-9]{40}")


async def guard_eth_addresses(
    update: Update, ctx: ContextTypes.DEFAULT_TYPE
) -> None:
    """Delete messages containing Ethereum addresses from non-admin users."""
    msg = update.message
    if (not msg or not msg.text or not msg.from_user or msg.sender_chat
            or msg.chat.type not in {"group", "supergroup"}):
        return
    if not _ETH_ADDRESS_RE.search(msg.text):
        return
    admins = await ctx.bot.get_chat_administrators(msg.chat_id)
    admin_ids = {a.user.id for a in admins}
    if msg.from_user.id not in admin_ids:
        await msg.delete()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="PandaPoints Telegram bot")
    parser.add_argument("--check-config", action="store_true",
                        help="validate local startup configuration without network or polling")
    args = parser.parse_args(argv)
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        parser.exit(1, "Set TELEGRAM_BOT_TOKEN in the private .env or environment.\n")
    if not BSC_RPC_URL.startswith("https://") or CACHE_TTL <= 0:
        parser.exit(1, "Use an HTTPS BSC RPC URL and a positive cache TTL.\n")
    if args.check_config:
        print("Configuration OK (offline; no polling)")
        return 0
    app = ApplicationBuilder().token(token).build()
    install_jobs(app)
    app.add_handler(CommandHandler("hello", cmd_hello))
    app.add_handler(CommandHandler("contract", cmd_contract))
    app.add_handler(CommandHandler("site", cmd_site))
    app.add_handler(CommandHandler("price_bnb", cmd_price_bnb))
    app.add_handler(CommandHandler("price_pbrl", cmd_price_pbrl))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, guard_eth_addresses))
    logger.info("PandaPointsBot starting...")
    app.add_error_handler(on_error)
    app.run_polling()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
