import asyncio
import html
import logging
import os

from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter

from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup

from . import texts

log = logging.getLogger("service")
ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


def asset_report():
    """One diagnostic line for the logs: which files exist."""
    out = []
    for lang, items in texts.FILES.items():
        for fname, _shown, _cap in items:
            p = os.path.join(ASSETS, lang, fname)
            out.append("%s/%s=%s" % (lang, fname, "ok" if os.path.exists(p) else "MISSING"))
    return ", ".join(out)


async def notify_admins(bot, cfg, text, **kw):
    for aid in cfg.admin_ids:
        try:
            await bot.send_message(aid, text, **kw)
        except Exception as e:  # admin may not have pressed /start yet
            log.warning("admin %s not reachable: %s", aid, e)


async def deliver(bot, cfg, user_id, lang):
    """Send the three files. Returns list of missing/failed file names."""
    failed = []
    for fname, shown, caption in texts.FILES["uz" if lang == "uz" else "ru"]:
        path = os.path.join(ASSETS, "uz" if lang == "uz" else "ru", fname)
        if not os.path.exists(path):
            failed.append(fname)
            continue
        try:
            await bot.send_document(user_id, FSInputFile(path, filename=shown), caption=caption)
        except Exception as e:
            log.warning("send %s to %s failed: %s", fname, user_id, e)
            failed.append(fname)
    if failed:
        await notify_admins(bot, cfg, "⚠️ Не удалось отправить файлы покупателю id %s: %s. Отправьте вручную." % (user_id, ", ".join(failed)))
    return failed


def admin_kb(order_id):
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Подтвердить", callback_data="ok:%d" % order_id),
        InlineKeyboardButton(text="❌ Отклонить", callback_data="no:%d" % order_id),
    ]])


async def submit_check(bot, cfg, db, user, file_id, kind):
    """user: object with id, username, full_name. Returns 'no_order' | 'already_review' | 'ok'."""
    order = db.open_order(user.id)
    if order is None:
        return "no_order"
    if order["status"] == "review":
        return "already_review"
    if not db.set_review(order["id"], file_id, kind):
        return "already_review"
    u = db.get_user(user.id)
    lang = (u["lang"] if u and u["lang"] else "ru")
    caption = "🧾 Новый чек\nЗаказ #%d\nПокупатель: %s %s (id %d)\nЯзык: %s\nСумма: %s сум" % (
        order["id"], html.escape(user.full_name or ""),
        ("@" + user.username) if user.username else "", user.id, lang, texts.money(order["price"]))
    delivered = 0
    for aid in cfg.admin_ids:
        try:
            if kind == "photo":
                await bot.send_photo(aid, file_id, caption=caption, reply_markup=admin_kb(order["id"]))
            else:
                await bot.send_document(aid, file_id, caption=caption, reply_markup=admin_kb(order["id"]))
            delivered += 1
        except Exception as e:
            log.warning("admin %s not reachable: %s", aid, e)
    if delivered == 0:
        db.revert_review(order["id"])
        return "admin_unreachable"
    return "ok"


async def decide(bot, cfg, db, order_id, admin_id, approve):
    """Returns (ok: bool, message: str)."""
    order = db.get_order(order_id)
    if order is None:
        return False, "Заказ не найден"
    if not db.decide(order_id, approve, admin_id):
        st = db.get_order(order_id)["status"]
        return False, "Уже обработано (статус: %s)" % st
    u = db.get_user(order["user_id"])
    lang = (u["lang"] if u and u["lang"] else "ru")
    if approve:
        try:
            await bot.send_message(order["user_id"], texts.paid_ok(lang))
        except Exception as e:
            log.warning("buyer %s unreachable: %s", order["user_id"], e)
            return True, "Подтверждено, но покупатель недоступен (заблокировал бота?)"
        failed = await deliver(bot, cfg, order["user_id"], lang)
        try:
            await bot.send_message(order["user_id"], texts.paid_tip(lang))
            if failed:
                await bot.send_message(order["user_id"], texts.send_failed(lang))
        except Exception:
            pass
        return True, "Подтверждено, файлы отправлены" if not failed else "Подтверждено, часть файлов не ушла"
    try:
        await bot.send_message(order["user_id"], texts.rejected(lang))
    except Exception:
        pass
    return True, "Отклонено"


async def broadcast(bot, db, ids, from_chat, message_id, pause=0.05):
    """Copy the admin's message to every id. Returns (sent, blocked, failed)."""
    sent = blocked = failed = 0
    for uid in ids:
        for attempt in (1, 2):
            try:
                await bot.copy_message(uid, from_chat, message_id)
                sent += 1
                break
            except TelegramForbiddenError:
                db.mark_blocked(uid)
                blocked += 1
                break
            except TelegramRetryAfter as e:
                if attempt == 2:
                    failed += 1
                    break
                await asyncio.sleep(min(int(e.retry_after) + 1, 30))
            except Exception as e:
                log.warning("broadcast to %s failed: %s", uid, e)
                failed += 1
                break
        await asyncio.sleep(pause)
    return sent, blocked, failed


async def send_backup(bot, db, cfg, to_ids=None):
    path = os.path.join(cfg.data_dir, "backup_tmp.db")
    db.backup_to(path)
    ok = 0
    for aid in (to_ids or cfg.admin_ids[:1]):
        try:
            await bot.send_document(aid, FSInputFile(path, filename="bot_backup.db"), caption="💾 Резервная копия базы (покупатели и заказы)")
            ok += 1
        except Exception as e:
            log.warning("backup to %s failed: %s", aid, e)
    return ok
