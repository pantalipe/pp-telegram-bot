"""Opt-in to the Vagas digest without touching the bot's existing commands."""
import os
import re

import httpx
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import CallbackQueryHandler, CommandHandler

TOKEN = re.compile(r"jobs_([A-Za-z0-9_-]{32})", re.ASCII)


def install_jobs(app):
    url = os.getenv("JOBS_TELEGRAM_BRIDGE_URL", "")
    secret = os.getenv("JOBS_TELEGRAM_BRIDGE_SECRET", "")
    if not re.fullmatch(r"[a-fA-F0-9]{64}", secret):
        return False
    parsed = httpx.URL(url)
    if (parsed.scheme != "https" and not (
        parsed.scheme == "http" and parsed.host in ("127.0.0.1", "localhost", "::1")
    )) or parsed.userinfo or parsed.query or parsed.fragment or parsed.path != "/api/jobs/telegram":
        return False

    async def bridge(action, chat_id, token=None):
        body = {"action": action, "chatId": str(chat_id)}
        if token:
            body["token"] = token
        try:
            async with httpx.AsyncClient(timeout=5, follow_redirects=False, trust_env=False) as client:
                response = await client.post(url, headers={"Authorization": "Bearer " + secret}, json=body)
            if response.status_code == 409:
                return "linked"
            response.raise_for_status()
            return response.json().get("ok") is True
        except (httpx.HTTPError, ValueError):
            return None

    def private(update):
        return update.effective_chat and update.effective_chat.type == "private"

    async def start(update, context):
        if not private(update):
            return
        match = TOKEN.fullmatch(context.args[0]) if len(context.args) == 1 else None
        if not match:
            await update.effective_message.reply_text("Para receber vagas aqui, conecte o Telegram no painel do Vagas.")
            return
        result = await bridge("offer", update.effective_chat.id, match[1])
        if result is not True:
            await update.effective_message.reply_text(
                "Gere um novo link no painel do Vagas." if result is False else "Não consegui consultar o Vagas agora. Tente novamente."
            )
            return
        await update.effective_message.reply_text(
            "Quer receber seu resumo diário de vagas neste chat?",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Sim, quero receber", callback_data=match[0])]]),
        )

    async def confirm(update, _context):
        query = update.callback_query
        await query.answer()
        if not private(update) or update.effective_user.id != update.effective_chat.id:
            return
        match = TOKEN.fullmatch(query.data or "")
        if not match:
            return
        result = await bridge("confirm", update.effective_chat.id, match[1])
        if result is True:
            await query.edit_message_text("Pronto! Os próximos resumos chegam aqui quando houver vagas. Para parar, use /parar_vagas.")
        elif result == "linked":
            await query.edit_message_text("Este Telegram já tem um vínculo. Desative o anterior com /parar_vagas e gere outro link no painel.")
        elif result is False:
            await query.edit_message_text("Esse link venceu ou já foi usado. Gere outro no painel do Vagas.")
        else:
            await query.message.reply_text("Não consegui confirmar agora. Tente tocar no botão novamente.")

    async def stop(update, _context):
        if not private(update):
            return
        result = await bridge("stop", update.effective_chat.id)
        await update.effective_message.reply_text(
            "Os avisos de vagas no Telegram estão desligados." if result is True else "Não consegui desligar agora. Tente novamente ou desligue no painel do Vagas."
        )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("parar_vagas", stop))
    app.add_handler(CallbackQueryHandler(confirm, pattern=TOKEN))
    return True
