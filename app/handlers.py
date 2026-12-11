import asyncio
import html
import logging
import os

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, Message

from . import service, texts

log = logging.getLogger("handlers")


def build_router(cfg, db, version):
    r = Router()
    r.message.filter(F.chat.type == "private")  # stay silent in groups

    tasks = set()
    bc = {}  # admin_id -> {'seg': str, 'await': bool, 'chat': int, 'mid': int}

    def lang_of(uid):
        u = db.get_user(uid)
        return (u["lang"] if u and u["lang"] else "ru")

    def menu_kb(uid):
        lang = lang_of(uid)
        b = texts.buttons(lang)
        rows = [[InlineKeyboardButton(text=b["about"], callback_data="about")]]
        if db.has_paid(uid):
            rows.append([InlineKeyboardButton(text=b["again"], callback_data="again")])
        else:
            rows.append([InlineKeyboardButton(text="%s %s" % (b["buy"], texts.money(cfg.price)), callback_data="buy")])
        if cfg.admin_contact:
            rows.append([InlineKeyboardButton(text=b["contact"], url="https://t.me/" + cfg.admin_contact)])
        rows.append([InlineKeyboardButton(text=b["lang"], callback_data="chooselang")])
        rows.append([InlineKeyboardButton(text=texts.sub_btn(lang, db.is_subscribed(uid)), callback_data="togglesub")])
        return InlineKeyboardMarkup(inline_keyboard=rows)

    def lang_kb():
        return InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang:ru"),
            InlineKeyboardButton(text="🇺🇿 O‘zbekcha", callback_data="lang:uz"),
        ]])

    @r.message(CommandStart())
    async def start(m: Message):
        u = m.from_user
        db.upsert_user(u.id, u.username or "", u.full_name or "")
        rec = db.get_user(u.id)
        if not rec["lang"]:
            await m.answer("Выберите язык / Tilni tanlang:", reply_markup=lang_kb())
            return
        await m.answer(texts.greet(rec["lang"], version), reply_markup=menu_kb(u.id))

    @r.message(Command("myid"))
    async def myid(m: Message):
        await m.answer("Ваш id: <code>%d</code>" % m.from_user.id)

    @r.message(Command("stats"))
    async def stats(m: Message):
        if m.from_user.id not in cfg.admin_ids:
            return
        s = db.stats()
        await m.answer("📊 v%s\nПользователей: %d\nОплачено: %d (%s сум)\nЧеков на проверке: %d\nБаза: %.2f МБ" % (
            version, s["users"], s["paid"], texts.money(s["revenue"]), s["review"], db.size_mb()))

    @r.message(Command("pending"))
    async def pending(m: Message):
        if m.from_user.id not in cfg.admin_ids:
            return
        rows = db.pending()
        if not rows:
            await m.answer("Нет чеков на проверке.")
            return
        for o in rows:
            await m.answer("Заказ #%d, покупатель id %d, сумма %s" % (o["id"], o["user_id"], texts.money(o["price"])),
                           reply_markup=service.admin_kb(o["id"]))

    @r.message(Command("backup"))
    async def backup(m: Message):
        if m.from_user.id not in cfg.admin_ids:
            return
        n = await service.send_backup(m.bot, db, cfg, [m.from_user.id])
        if not n:
            await m.answer("Не удалось отправить копию базы.")

    @r.message(Command("cancel"))
    async def cancel(m: Message):
        if bc.pop(m.from_user.id, None) is not None:
            await m.answer("Рассылка отменена.")

    @r.message(Command("broadcast"))
    async def broadcast_cmd(m: Message):
        if m.from_user.id not in cfg.admin_ids:
            return
        n_all, n_paid, n_unpaid = (len(db.recipients(x)) for x in ("all", "paid", "unpaid"))
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Все (%d)" % n_all, callback_data="bcseg:all")],
            [InlineKeyboardButton(text="Купили (%d)" % n_paid, callback_data="bcseg:paid")],
            [InlineKeyboardButton(text="Не купили (%d)" % n_unpaid, callback_data="bcseg:unpaid")],
        ])
        await m.answer("Кому отправить рассылку? Получают только те, кто нажал /start, не отписался и не заблокировал бота.", reply_markup=kb)

    def _bc_waiting(m: Message):
        st = bc.get(m.from_user.id) if m.from_user else None
        return bool(st and st.get("await") and not (m.text or "").startswith("/"))

    @r.message(_bc_waiting)
    async def broadcast_capture(m: Message):
        st = bc[m.from_user.id]
        st.update({"await": False, "chat": m.chat.id, "mid": m.message_id})
        ids = db.recipients(st["seg"])
        await m.bot.copy_message(m.chat.id, m.chat.id, m.message_id)  # preview
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="✅ Отправить %d чел." % len(ids), callback_data="bcgo"),
            InlineKeyboardButton(text="❌ Отмена", callback_data="bcno"),
        ]])
        await m.answer("Так увидят получатели (сообщение выше). Отправить?", reply_markup=kb)

    @r.message(F.photo | F.document)
    async def got_check(m: Message):
        u = m.from_user
        db.upsert_user(u.id, u.username or "", u.full_name or "")
        lang = lang_of(u.id)
        if m.photo:
            fid, kind = m.photo[-1].file_id, "photo"
        else:
            fid, kind = m.document.file_id, "document"
        res = await service.submit_check(m.bot, cfg, db, u, fid, kind)
        if res == "ok":
            await m.answer(texts.check_received(lang))
        elif res == "admin_unreachable":
            await m.answer(texts.admin_unreachable(lang, cfg.admin_contact))
        elif res == "already_review":
            await m.answer(texts.already_review(lang))
        else:
            await m.answer(texts.need_buy(lang), reply_markup=menu_kb(u.id))

    @r.message()
    async def other(m: Message):
        u = m.from_user
        db.upsert_user(u.id, u.username or "", u.full_name or "")
        rec = db.get_user(u.id)
        if not rec["lang"]:
            await m.answer("Выберите язык / Tilni tanlang:", reply_markup=lang_kb())
            return
        await m.answer(texts.greet(rec["lang"], version), reply_markup=menu_kb(u.id))

    @r.callback_query(F.data.startswith("lang:"))
    async def set_lang(c: CallbackQuery):
        lang = c.data.split(":")[1]
        db.upsert_user(c.from_user.id, c.from_user.username or "", c.from_user.full_name or "")
        db.set_lang(c.from_user.id, "uz" if lang == "uz" else "ru")
        await c.message.answer(texts.greet(lang_of(c.from_user.id), version), reply_markup=menu_kb(c.from_user.id))
        await c.answer()

    @r.callback_query(F.data == "togglesub")
    async def togglesub(c: CallbackQuery):
        uid = c.from_user.id
        new = not db.is_subscribed(uid)
        db.set_subscribed(uid, new)
        await c.message.answer(texts.sub_changed(lang_of(uid), new), reply_markup=menu_kb(uid))
        await c.answer()

    @r.callback_query(F.data.startswith("bcseg:"))
    async def bc_segment(c: CallbackQuery):
        if c.from_user.id not in cfg.admin_ids:
            await c.answer("Нет доступа", show_alert=True)
            return
        bc[c.from_user.id] = {"seg": c.data.split(":")[1], "await": True}
        await c.message.answer("Отправьте одним сообщением текст рассылки (можно с фото и подписью). Отмена: /cancel")
        await c.answer()

    @r.callback_query(F.data == "bcno")
    async def bc_no(c: CallbackQuery):
        bc.pop(c.from_user.id, None)
        await c.message.answer("Рассылка отменена.")
        await c.answer()

    @r.callback_query(F.data == "bcgo")
    async def bc_go(c: CallbackQuery):
        if c.from_user.id not in cfg.admin_ids:
            await c.answer("Нет доступа", show_alert=True)
            return
        st = bc.pop(c.from_user.id, None)  # pop = a double tap cannot send twice
        if not st or "mid" not in st:
            await c.answer("Рассылка уже отправлена или отменена", show_alert=True)
            return
        ids = db.recipients(st["seg"])
        await c.answer("Отправляю %d" % len(ids))
        bot = c.bot
        admin_chat = c.message.chat.id

        async def job():
            sent, blocked, failed = await service.broadcast(bot, db, ids, st["chat"], st["mid"])
            await bot.send_message(admin_chat, "📣 Рассылка завершена.\nДоставлено: %d\nЗаблокировали бота: %d\nОшибок: %d" % (sent, blocked, failed))

        task = asyncio.create_task(job())
        tasks.add(task)
        task.add_done_callback(tasks.discard)

    @r.callback_query(F.data == "chooselang")
    async def choose_lang(c: CallbackQuery):
        await c.message.answer("Выберите язык / Tilni tanlang:", reply_markup=lang_kb())
        await c.answer()

    @r.callback_query(F.data == "about")
    async def about(c: CallbackQuery):
        await c.message.answer(texts.about(lang_of(c.from_user.id), cfg.price), reply_markup=menu_kb(c.from_user.id))
        await c.answer()

    @r.callback_query(F.data == "buy")
    async def buy(c: CallbackQuery):
        uid = c.from_user.id
        db.upsert_user(uid, c.from_user.username or "", c.from_user.full_name or "")
        lang = lang_of(uid)
        if db.has_paid(uid):
            await c.message.answer(texts.already_paid(lang), reply_markup=menu_kb(uid))
            await c.answer()
            return
        o = db.open_order(uid)
        if o is None:
            db.create_order(uid, cfg.price)
        elif o["status"] == "review":
            await c.message.answer(texts.already_review(lang))
            await c.answer()
            return
        await c.message.answer(texts.pay(lang, cfg.price, cfg.card_number, html.escape(cfg.card_holder)))
        await c.answer()

    @r.callback_query(F.data == "again")
    async def again(c: CallbackQuery):
        uid = c.from_user.id
        if not db.has_paid(uid):
            await c.answer()
            return
        await service.deliver(c.bot, cfg, uid, lang_of(uid))
        await c.answer()

    @r.callback_query(F.data.regexp(r"^(ok|no):\d+$"))
    async def admin_decision(c: CallbackQuery):
        if c.from_user.id not in cfg.admin_ids:
            await c.answer("Нет доступа", show_alert=True)
            return
        act, oid = c.data.split(":")
        ok, msg = await service.decide(c.bot, cfg, db, int(oid), c.from_user.id, act == "ok")
        await c.answer(msg, show_alert=not ok)
        if ok:
            try:
                base = (c.message.caption or c.message.text or "")
                mark = "✅ Подтверждено" if act == "ok" else "❌ Отклонено"
                if c.message.caption is not None:
                    await c.message.edit_caption(caption=base + "\n\n" + mark)
                else:
                    await c.message.edit_text(base + "\n\n" + mark)
            except Exception as e:
                log.warning("edit admin msg failed: %s", e)

    return r
