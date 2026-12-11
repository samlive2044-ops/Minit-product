def t(lang, ru, uz):
    return uz if lang == "uz" else ru


def money(n):
    return "{:,}".format(int(n)).replace(",", " ")


FILES = {
    "ru": [
        ("kalkulyator_ru.xlsx", "Uzum_bez_poter_kalkulyator.xlsx", "📊 Калькулятор в Excel"),
        ("cheklist_ru.pdf", "Cheklist_godyitsya_tovar.pdf", "✅ Чек-лист «Годится товар или нет»"),
        ("gayd_ru.pdf", "Gayd_Uzum_bez_poter.pdf", "📘 Гайд «Первый товар без потерь»"),
    ],
    "uz": [
        ("kalkulyator_uz.xlsx", "Zararsiz_Uzum_kalkulyator.xlsx", "📊 Excel kalkulyator"),
        ("cheklist_uz.pdf", "Cheklist_tovar_mos_keladimi.pdf", "✅ Cheklist: tovar mos keladimi"),
        ("qollanma_uz.pdf", "Qollanma_Zararsiz_Uzum.pdf", "📘 Qo‘llanma «Birinchi tovar zararsiz»"),
    ],
}


def greet(lang, version):
    return t(lang,
             "Привет! Это бот набора «Узум без потерь»: калькулятор, чек-лист и гайд, чтобы не потерять деньги на первом товаре из Китая для Uzum.\n\nv%s\nВыберите действие:" % version,
             "Salom! Bu «Zararsiz Uzum» to‘plami boti: Xitoydan Uzum’ga birinchi tovarda pul yo‘qotmaslik uchun kalkulyator, cheklist va qo‘llanma.\n\nv%s\nHarakatni tanlang:" % version)


def about(lang, price):
    return t(lang,
             "📦 В наборе:\n1. Калькулятор в Excel: вставляете цены, вес и габариты и сразу видите прибыль, маржу и вердикт «Брать / Осторожно / Не брать».\n2. Чек-лист «Годится товар или нет»: 18 пунктов до заказа.\n3. Гайд «Первый товар без потерь»: 7 шагов от товара до пробной партии.\n\nЦена: %s сум. Формат: Excel и PDF.\n\nНабор не гарантирует прибыль: он помогает не купить заведомо убыточный товар." % money(price),
             "📦 To‘plamda:\n1. Excel kalkulyator: narx, vazn va gabaritni kiritasiz va darhol foyda, marja va xulosani («Olish / Ehtiyot bo‘ling / Olmang») ko‘rasiz.\n2. Cheklist «Tovar mos keladimi yoki yo‘q»: buyurtmadan oldin 18 band.\n3. Qo‘llanma «Birinchi tovar zararsiz»: tovardan sinov partiyasigacha 7 qadam.\n\nNarxi: %s so‘m. Format: Excel va PDF.\n\nTo‘plam foydani kafolatlamaydi: u aniq zarar keltiradigan tovarni sotib olmaslikka yordam beradi." % money(price))


def pay(lang, price, card, holder):
    return t(lang,
             "💳 Оплата: %s сум\n\nПереведите сумму на карту:\n<code>%s</code>\nПолучатель: %s\n\nПосле перевода отправьте сюда скриншот чека (фото или файл). Владелец проверит платёж, и файлы придут в этот чат." % (money(price), card, holder),
             "💳 To‘lov: %s so‘m\n\nSummani quyidagi kartaga o‘tkazing:\n<code>%s</code>\nQabul qiluvchi: %s\n\nO‘tkazgandan keyin shu yerga chek skrinshotini (rasm yoki fayl) yuboring. Egasi to‘lovni tekshiradi va fayllar shu chatga keladi." % (money(price), card, holder))


def check_received(lang):
    return t(lang, "✅ Чек получен. Владелец проверит платёж, и файлы придут сюда.",
             "✅ Chek qabul qilindi. Egasi to‘lovni tekshiradi va fayllar shu yerga keladi.")


def need_buy(lang):
    return t(lang, "Сначала нажмите «Купить», затем отправьте чек.", "Avval «Sotib olish» tugmasini bosing, keyin chekni yuboring.")


def already_review(lang):
    return t(lang, "Ваш чек уже на проверке. Пожалуйста, подождите.", "Chekingiz allaqachon tekshiruvda. Iltimos, kuting.")


def paid_ok(lang):
    return t(lang, "✅ Оплата подтверждена. Спасибо! Ваши файлы:",
             "✅ To‘lov tasdiqlandi. Rahmat! Fayllaringiz:")


def paid_tip(lang):
    return t(lang, "Совет: откройте в калькуляторе лист «Настройки» и поставьте свои курсы юаня и доллара, ставку карго и налоги. Значения в файле даны как пример.",
             "Maslahat: kalkulyatorda «Sozlamalar» varag‘ini oching va yuan hamda dollar kursini, kargo tarifini va soliqlarni o‘zingiznikiga almashtiring. Fayldagi qiymatlar misol sifatida berilgan.")


def rejected(lang):
    return t(lang, "❌ Платёж не подтверждён. Если вы платили, отправьте чек ещё раз или напишите владельцу.",
             "❌ To‘lov tasdiqlanmadi. Agar to‘lagan bo‘lsangiz, chekni qayta yuboring yoki egasiga yozing.")


def already_paid(lang):
    return t(lang, "У вас уже есть оплаченный набор. Нажмите «Получить файлы снова».",
             "Sizda to‘lab olingan to‘plam bor. «Fayllarni qayta olish» tugmasini bosing.")


def send_failed(lang):
    return t(lang, "⚠️ Не удалось отправить часть файлов. Владелец уже получил уведомление и пришлёт их вручную.",
             "⚠️ Ba’zi fayllarni yuborib bo‘lmadi. Egasi xabardor qilindi va ularni qo‘lda yuboradi.")


def buttons(lang):
    return {
        "about": t(lang, "📦 Что внутри", "📦 Ichida nima bor"),
        "buy": t(lang, "💳 Купить", "💳 Sotib olish"),
        "again": t(lang, "🔁 Получить файлы снова", "🔁 Fayllarni qayta olish"),
        "lang": t(lang, "🌐 Язык", "🌐 Til"),
        "contact": t(lang, "💬 Связь с владельцем", "💬 Egasi bilan aloqa"),
    }


def admin_unreachable(lang, contact):
    c = ("@" + contact) if contact else ""
    return t(lang, "⚠️ Не удалось передать чек владельцу. Напишите ему напрямую %s и пришлите чек там." % c,
             "⚠️ Chekni egasiga yetkazib bo‘lmadi. Unga to‘g‘ridan-to‘g‘ri yozing %s va chekni o‘sha yerga yuboring." % c)


def sub_btn(lang, subscribed):
    if subscribed:
        return t(lang, "🔕 Отписаться от рассылок", "🔕 Xabarnomalardan chiqish")
    return t(lang, "🔔 Подписаться на рассылки", "🔔 Xabarnomalarga obuna bo‘lish")


def sub_changed(lang, subscribed):
    if subscribed:
        return t(lang, "🔔 Вы снова получаете новости и предложения.", "🔔 Siz yana yangiliklar va takliflarni olasiz.")
    return t(lang, "🔕 Вы отписались. Рассылки больше не придут. Купленные файлы остаются доступными.",
             "🔕 Siz obunani bekor qildingiz. Xabarnomalar kelmaydi. Sotib olingan fayllar sizda qoladi.")
