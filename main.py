import asyncio
import logging
import os
import sys
import time

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from app.config import ConfigError, load_config
from app.db import DB
from app.handlers import build_router
from app.service import asset_report, notify_admins, send_backup

VERSION = "1.1"


async def backup_loop(bot, db, cfg, log):
    await asyncio.sleep(120)
    while True:
        try:
            await send_backup(bot, db, cfg)
        except Exception as e:
            log.warning("daily backup failed: %s", e)
        await asyncio.sleep(24 * 3600)


async def run():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    log = logging.getLogger("main")
    try:
        cfg = load_config()
    except ConfigError as e:
        log.error("ОШИБКА НАСТРОЕК: %s", e)
        sys.exit(1)
    log.info("VERSION %s", VERSION)
    db = DB(os.path.join(cfg.data_dir, "bot.db"))
    log.info("db=%s size=%.2f MB; assets: %s", db.path, db.size_mb(), asset_report())
    bot = Bot(cfg.token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.include_router(build_router(cfg, db, VERSION))

    last = {"t": 0.0}

    @dp.errors()
    async def on_error(event):
        log.error("handler error: %r", event.exception)
        if time.time() - last["t"] > 600:  # at most one alert per 10 minutes
            last["t"] = time.time()
            await notify_admins(bot, cfg, "⚠️ Ошибка в боте: %s" % str(event.exception)[:300])
        return True

    await bot.delete_webhook(drop_pending_updates=False)
    me = await bot.get_me()
    log.info("bot @%s started", me.username)
    backup_task = asyncio.create_task(backup_loop(bot, db, cfg, log))
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        backup_task.cancel()


if __name__ == "__main__":
    asyncio.run(run())
