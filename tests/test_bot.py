import contextlib
import io
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import bot

ADDRESS = "0x" + "a" * 40
TOKEN = "123456789:offline-placeholder-not-a-real-token"


class BotTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        state = patch.object(bot, "_cache", [0.0, 0.0, 0.0, 0.0])
        state.start()
        self.addCleanup(state.stop)

    async def test_info_commands(self):
        user = SimpleNamespace(first_name="Panda")
        for func, expected in [(bot.cmd_hello, "Panda"), (bot.cmd_contract, bot.CONTRACT_ADDRESS),
                               (bot.cmd_site, "pandapointscoin.com")]:
            msg = SimpleNamespace(reply_text=AsyncMock())
            await func(SimpleNamespace(message=msg, effective_user=user), None)
            self.assertIn(expected, msg.reply_text.await_args.args[0])

    async def test_prices_and_timestamp_with_mock_chain(self):
        mock = MagicMock()
        mock.functions.tokenLiquidity.return_value.call.return_value = 10**18
        mock.functions.bnbLiquidity.return_value.call.return_value = 10**15
        mock.functions.stables.return_value.call.return_value = [2*10**9, 0, 3*10**9]
        msg = SimpleNamespace(reply_text=AsyncMock())
        with patch.object(bot, "contract", mock), patch.object(bot, "time", return_value=1700000000):
            await bot.cmd_price_bnb(SimpleNamespace(message=msg), None)
            await bot.cmd_price_pbrl(SimpleNamespace(message=msg), None)
        self.assertIn("BNB", msg.reply_text.await_args_list[0].args[0])
        self.assertIn("UTC", msg.reply_text.await_args_list[0].args[0])
        self.assertIn("2.0000 PBRL", msg.reply_text.await_args_list[1].args[0])
        self.assertIn("3.0000 PBRL", msg.reply_text.await_args_list[1].args[0])
        mock.functions.tokenLiquidity.assert_called_once()

    async def test_rpc_failure_without_cache(self):
        mock = MagicMock()
        mock.functions.tokenLiquidity.side_effect = RuntimeError("not-for-logs")
        msg = SimpleNamespace(reply_text=AsyncMock())
        with patch.object(bot, "contract", mock), self.assertLogs("bot", level="ERROR") as logs:
            await bot.cmd_price_bnb(SimpleNamespace(message=msg), None)
        self.assertIn("Could not fetch price", msg.reply_text.await_args.args[0])
        self.assertNotIn("not-for-logs", str(logs.output))

    async def test_stale_price_never_presented_as_fresh(self):
        mock = MagicMock()
        mock.functions.tokenLiquidity.side_effect = TimeoutError()
        msg = SimpleNamespace(reply_text=AsyncMock())
        with patch.object(bot, "contract", mock), patch.object(bot, "_cache", [1700000000, 0.5, 1, 2]), patch.object(bot, "time", return_value=1700009999):
            await bot.cmd_price_bnb(SimpleNamespace(message=msg), None)
        self.assertIn("cached", msg.reply_text.await_args.args[0])
        self.assertIn("UTC", msg.reply_text.await_args.args[0])

    async def test_only_regular_members_with_addresses_are_moderated(self):
        for chat, text, admin, sender_chat, expected in [
            ("supergroup", ADDRESS, False, None, 1),
            ("group", ADDRESS, True, None, 0),
            ("private", ADDRESS, False, None, 0),
            ("group", "ordinary message", False, None, 0),
            ("group", ADDRESS, False, object(), 0),
        ]:
            with self.subTest(chat=chat, text=text, admin=admin, sender_chat=sender_chat):
                msg = SimpleNamespace(text=text, chat_id=1, chat=SimpleNamespace(type=chat),
                                      from_user=SimpleNamespace(id=7), sender_chat=sender_chat, delete=AsyncMock())
                ctx = SimpleNamespace(bot=SimpleNamespace(get_chat_administrators=AsyncMock(
                    return_value=[SimpleNamespace(user=SimpleNamespace(id=7 if admin else 8))])))
                await bot.guard_eth_addresses(SimpleNamespace(message=msg), ctx)
                self.assertEqual(msg.delete.await_count, expected)

    async def test_handler_error_log_does_not_include_exception_details(self):
        with self.assertLogs("bot", level="ERROR") as logs:
            await bot.on_error(None, SimpleNamespace(error=RuntimeError("not-for-logs")))
        self.assertIn("RuntimeError", str(logs.output))
        self.assertNotIn("not-for-logs", str(logs.output))

    def test_check_config_works_without_polling(self):
        with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": TOKEN}), patch.object(bot, "ApplicationBuilder") as builder:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(bot.main(["--check-config"]), 0)
        builder.assert_not_called()

    def test_missing_token_stops_before_polling(self):
        with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": ""}), patch.object(bot, "ApplicationBuilder") as builder:
            with self.assertRaises(SystemExit):
                bot.main([])
        builder.assert_not_called()

    def test_all_commands_and_error_handler_are_registered(self):
        with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": TOKEN}), patch.object(bot, "ApplicationBuilder") as builder:
            app = builder.return_value.token.return_value.build.return_value
            self.assertEqual(bot.main([]), 0)
        commands = set().union(*(getattr(call.args[0], "commands", set()) for call in app.add_handler.call_args_list))
        self.assertEqual(commands, {"hello", "contract", "site", "price_bnb", "price_pbrl"})
        app.add_error_handler.assert_called_once_with(bot.on_error)
        app.run_polling.assert_called_once()
