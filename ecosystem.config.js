module.exports = {
  apps: [
    {
      name: "telegramBot",
      script: "bot.py",
      interpreter: "python",
      cwd: "/root/pp-telegram-bot",
      env_file: "/root/pp-telegram-bot/.env",
      restart_delay: 5000,
      max_restarts: 10,
      autorestart: true,
      watch: false,
      log_date_format: "YYYY-MM-DD HH:mm:ss",
    },
  ],
};
