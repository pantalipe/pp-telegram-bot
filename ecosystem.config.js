const path = require("node:path");

module.exports = {
  apps: [
    {
      name: "telegramBot",
      script: "bot.py",
      interpreter: path.join(__dirname, ".venv", "bin", "python"),
      cwd: __dirname,
      restart_delay: 5000,
      max_restarts: 10,
      autorestart: true,
      watch: false,
      log_date_format: "YYYY-MM-DD HH:mm:ss",
    },
  ],
};
