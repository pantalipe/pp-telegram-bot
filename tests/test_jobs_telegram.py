import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from jobs_telegram import install_jobs

URL = "http://127.0.0.1:3000/api/jobs/telegram"
ENV = {"JOBS_TELEGRAM_BRIDGE_URL": URL, "JOBS_TELEGRAM_BRIDGE_SECRET": "a" * 64}
CODE = "jobs_" + "a" * 32


class TelegramJobsTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.handlers = []
        self.app = SimpleNamespace(add_handler=self.handlers.append)
        self.reply = AsyncMock()
        self.query = SimpleNamespace(data=CODE, answer=AsyncMock(), edit_message_text=AsyncMock(),
                                     message=SimpleNamespace(reply_text=self.reply))
        self.update = SimpleNamespace(effective_chat=SimpleNamespace(id=42, type="private"),
                                      effective_user=SimpleNamespace(id=42), callback_query=self.query,
                                      effective_message=SimpleNamespace(reply_text=self.reply))

    def install(self):
        with patch.dict("os.environ", ENV, clear=True):
            self.assertTrue(install_jobs(self.app))
        self.assertEqual(len(self.handlers), 3)
        return self.handlers[0].callback, self.handlers[1].callback, self.handlers[2].callback

    def test_disabled_without_secret_or_with_unsafe_url(self):
        for env in ({}, {**ENV, "JOBS_TELEGRAM_BRIDGE_URL": "http://example.invalid/api/jobs/telegram"}):
            with patch.dict("os.environ", env, clear=True):
                self.assertFalse(install_jobs(self.app))
        self.assertEqual(self.handlers, [])

    async def test_private_offer_and_confirmation_are_distinct(self):
        start, stop, confirm = self.install()
        with patch("jobs_telegram.httpx.AsyncClient") as client:
            current = client.return_value.__aenter__.return_value
            current.post = AsyncMock(return_value=SimpleNamespace(status_code=200, raise_for_status=lambda: None, json=lambda: {"ok": True}))
            await start(self.update, SimpleNamespace(args=[CODE]))
            self.assertEqual(current.post.call_args.kwargs["json"], {"action": "offer", "chatId": "42", "token": "a"*32})
            self.assertEqual(self.reply.call_args.kwargs["reply_markup"].inline_keyboard[0][0].text, "Sim, quero receber")
            await confirm(self.update, None)
            self.assertEqual(current.post.call_args.kwargs["json"]["action"], "confirm")
            await stop(self.update, None)
            self.assertEqual(current.post.call_args.kwargs["json"], {"action": "stop", "chatId": "42"})
            self.assertEqual(current.post.call_args.kwargs["headers"]["Authorization"], "Bearer " + "a"*64)

    async def test_group_never_contacts_bridge(self):
        start, stop, confirm = self.install()
        self.update.effective_chat.type = "group"
        with patch("jobs_telegram.httpx.AsyncClient") as client:
            await start(self.update, SimpleNamespace(args=[CODE]))
            await confirm(self.update, None)
            await stop(self.update, None)
            client.assert_not_called()
            self.reply.assert_not_called()
