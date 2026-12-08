import asyncio
import os
import random
import re
from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter
from aiogram.filters import Command, CommandObject
from aiogram.types import BusinessConnection, Message

BOT_TOKEN = os.environ["BOT_TOKEN"]
OWNER_ID = int(os.environ["OWNER_ID"])
BUSINESS_CONNECTION_ID = (os.environ.get("BUSINESS_CONNECTION_ID") or "").strip() or None
DEFAULT_INTERVAL = int(os.environ.get("INTERVAL", "300"))
TZ_NAME = os.environ.get("TZ_NAME", "Europe/Chisinau")
BOT_LANG = os.environ.get("BOT_LANG", "ro")
PORT = int(os.environ.get("PORT", "10000"))
NAMES_FILE = Path("names.txt")
MIN_INTERVAL = 60


TEXTS = {
    "ru": {
        "not_connected": "Бот ещё не подключён: Настройки → Telegram для бизнеса → Чат-боты.",
        "disconnected": "Бот отключён от аккаунта.",
        "connected": "Аккаунт подключён.\n\nЧтобы подключение пережило перезапуск сервера, добавьте в Render → Environment переменную:\nBUSINESS_CONNECTION_ID = {id}",
        "no_right": "\n\n⚠️ У бота нет права «Изменять имя». Включите его в настройках чат-бота.",
        "help": (
            "Команды:\n"
            "/status — текущее состояние\n"
            "/next — сменить имя сейчас\n"
            "/stop — пауза\n"
            "/start — продолжить\n"
            "/reload — перечитать names.txt\n"
            "/random — вкл/выкл случайный порядок\n"
            "/interval 600 — интервал в секундах\n"
            "/set Имя | Фамилия — задать имя вручную (ставит паузу)\n"
            "/conn [ID] — проверить/задать ID подключения\n"
            "/lang ru|en|ro — язык интерфейса"
        ),
        "status": (
            "Аккаунт: {acc}\nАвтосмена: {run}\nТекущее имя: {cur}\n"
            "Интервал: {interval} сек.\nПорядок: {order}\nИмён сейчас доступно: {active} из {total}"
        ),
        "acc_on": "подключён", "acc_off": "не подключён",
        "run_on": "работает", "run_off": "на паузе",
        "order_rand": "случайный", "order_loop": "по кругу",
        "next_ok": "Готово: {name}",
        "next_none": "Сейчас нет доступных имён.",
        "next_fail": "Не вышло: {err}",
        "stop": "Пауза. Продолжить: /start",
        "start": "Автосмена включена.",
        "reload": "Загружено имён: {n}",
        "random_on": "Случайный порядок: включён",
        "random_off": "Случайный порядок: выключен",
        "interval_bad": "Укажите число секунд, например: /interval 600",
        "interval_min": "Минимум {n} сек.",
        "interval_ok": "Интервал: {n} сек. (вступит в силу со следующего цикла)",
        "set_fmt": "Формат: /set Имя | Фамилия",
        "set_ok": "Готово, автосмена на паузе (/start чтобы продолжить).",
        "set_fail": "Не вышло: {err}",
        "lang_ok": "Язык: русский",
        "lang_bad": "Формат: /lang ru, /lang en или /lang ro",
    },
    "en": {
        "not_connected": "The bot is not connected yet: Settings → Telegram Business → Chatbots.",
        "disconnected": "The bot has been disconnected from the account.",
        "connected": "Account connected.\n\nTo keep the connection after a server restart, add this variable in Render → Environment:\nBUSINESS_CONNECTION_ID = {id}",
        "no_right": "\n\n⚠️ The bot lacks the “Change name” right. Enable it in the chatbot settings.",
        "help": (
            "Commands:\n"
            "/status — current state\n"
            "/next — change the name now\n"
            "/stop — pause\n"
            "/start — resume\n"
            "/reload — re-read names.txt\n"
            "/random — toggle random order\n"
            "/interval 600 — interval in seconds\n"
            "/set First | Last — set a name manually (pauses auto-change)\n"
            "/conn [ID] — check/set the connection ID\n"
            "/lang ru|en|ro — interface language"
        ),
        "status": (
            "Account: {acc}\nAuto-change: {run}\nCurrent name: {cur}\n"
            "Interval: {interval} s\nOrder: {order}\nNames available now: {active} of {total}"
        ),
        "acc_on": "connected", "acc_off": "not connected",
        "run_on": "running", "run_off": "paused",
        "order_rand": "random", "order_loop": "in a loop",
        "next_ok": "Done: {name}",
        "next_none": "No names are available right now.",
        "next_fail": "Failed: {err}",
        "stop": "Paused. Resume with /start",
        "start": "Auto-change is on.",
        "reload": "Names loaded: {n}",
        "random_on": "Random order: on",
        "random_off": "Random order: off",
        "interval_bad": "Enter a number of seconds, e.g.: /interval 600",
        "interval_min": "Minimum is {n} s.",
        "interval_ok": "Interval: {n} s (applies from the next cycle)",
        "set_fmt": "Format: /set First | Last",
        "set_ok": "Done, auto-change is paused (/start to resume).",
        "set_fail": "Failed: {err}",
        "lang_ok": "Language: English",
        "lang_bad": "Format: /lang ru, /lang en or /lang ro",
    },
    "ro": {
        "not_connected": "Botul nu este încă conectat: Setări → Telegram Business → Chatboturi.",
        "disconnected": "Botul a fost deconectat de la cont.",
        "connected": "Cont conectat.\n\nCa să păstrați conexiunea după repornirea serverului, adăugați în Render → Environment variabila:\nBUSINESS_CONNECTION_ID = {id}",
        "no_right": "\n\n⚠️ Botul nu are dreptul „Modificarea numelui”. Activați-l în setările chatbotului.",
        "help": (
            "Comenzi:\n"
            "/status — starea curentă\n"
            "/next — schimbă numele acum\n"
            "/stop — pauză\n"
            "/start — continuă\n"
            "/reload — recitește names.txt\n"
            "/random — ordine aleatorie pornit/oprit\n"
            "/interval 600 — intervalul în secunde\n"
            "/set Prenume | Nume — setează numele manual (pune pe pauză)\n"
            "/conn [ID] — verifică/setează ID-ul conexiunii\n"
            "/lang ru|en|ro — limba interfeței"
        ),
        "status": (
            "Cont: {acc}\nSchimbare automată: {run}\nNume curent: {cur}\n"
            "Interval: {interval} sec.\nOrdine: {order}\nNume disponibile acum: {active} din {total}"
        ),
        "acc_on": "conectat", "acc_off": "neconectat",
        "run_on": "activă", "run_off": "pe pauză",
        "order_rand": "aleatorie", "order_loop": "în cerc",
        "next_ok": "Gata: {name}",
        "next_none": "Nu sunt nume disponibile acum.",
        "next_fail": "Nu a reușit: {err}",
        "stop": "Pauză. Continuați cu /start",
        "start": "Schimbarea automată este pornită.",
        "reload": "Nume încărcate: {n}",
        "random_on": "Ordine aleatorie: pornită",
        "random_off": "Ordine aleatorie: oprită",
        "interval_bad": "Indicați numărul de secunde, de exemplu: /interval 600",
        "interval_min": "Minimum {n} sec.",
        "interval_ok": "Interval: {n} sec. (se aplică din ciclul următor)",
        "set_fmt": "Format: /set Prenume | Nume",
        "set_ok": "Gata, schimbarea automată este pe pauză (/start pentru a continua).",
        "set_fail": "Nu a reușit: {err}",
        "lang_ok": "Limba: română",
        "lang_bad": "Format: /lang ru, /lang en sau /lang ro",
    },
}


def t(key: str, **kw) -> str:
    lang = state["lang"] if state["lang"] in TEXTS else "ro"
    return TEXTS[lang][key].format(**kw)


dp = Dispatcher()
wake = asyncio.Event()

state = {
    "running": True,
    "interval": DEFAULT_INTERVAL,
    "random": False,
    "index": -1,
    "names": [],
    "current": None,
    "conn_id": BUSINESS_CONNECTION_ID,
    "lang": BOT_LANG if BOT_LANG in ("ru", "en", "ro") else "ro",
}

LINE_RE = re.compile(r"^\[(\d{1,2}:\d{2})-(\d{1,2}:\d{2})\]\s*(.+)$")


def now_local() -> datetime:
    return datetime.now(ZoneInfo(TZ_NAME))


def parse_time(s: str) -> time:
    h, m = map(int, s.split(":"))
    return time(h, m)


def load_names() -> list:
    names = []
    if not NAMES_FILE.exists():
        return names
    for raw in NAMES_FILE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        start = end = None
        m = LINE_RE.match(line)
        if m:
            start, end = parse_time(m[1]), parse_time(m[2])
            line = m[3]
        first, _, last = line.partition("|")
        first, last = first.strip(), last.strip()
        if first:
            names.append({"first": first[:64], "last": last[:64], "start": start, "end": end})
    return names


def is_active(entry: dict, now: time) -> bool:
    s, e = entry["start"], entry["end"]
    if s is None:
        return True
    if s <= e:
        return s <= now < e
    return now >= s or now < e


def active_names() -> list:
    now = now_local().time()
    return [n for n in state["names"] if is_active(n, now)]


def pick_next():
    active = active_names()
    if not active:
        return None
    if state["random"]:
        cur = state["current"]
        choices = [n for n in active if (n["first"], n["last"]) != cur] or active
        return random.choice(choices)
    state["index"] += 1
    return active[state["index"] % len(active)]


async def apply_name(bot: Bot, first: str, last: str = "") -> str:
    """Возвращает "" при успехе или текст ошибки."""
    if not state["conn_id"]:
        return t("not_connected")
    while True:
        try:
            await bot.set_business_account_name(
                business_connection_id=state["conn_id"],
                first_name=first,
                last_name=last or None,
            )
            state["current"] = (first, last)
            print(f"[{now_local():%H:%M:%S}] Имя: {first} {last}".strip())
            return ""
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 1)
        except TelegramAPIError as e:
            msg = getattr(e, "message", None) or str(e)
            print(f"Ошибка: {msg}")
            return msg


async def change_now(bot: Bot) -> str:
    """Меняет имя на следующее. Возвращает текст ответа для пользователя."""
    entry = pick_next()
    if not entry:
        return t("next_none")
    err = await apply_name(bot, entry["first"], entry["last"])
    if err:
        return t("next_fail", err=err)
    return t("next_ok", name=f"{entry['first']} {entry['last']}".strip())


async def worker(bot: Bot):
    while True:
        wake.clear()
        try:
            await asyncio.wait_for(wake.wait(), timeout=state["interval"])
        except asyncio.TimeoutError:
            pass
        if state["running"]:
            entry = pick_next()
            if entry:
                await apply_name(bot, entry["first"], entry["last"])


@dp.business_connection()
async def on_connection(conn: BusinessConnection, bot: Bot):
    if conn.user.id != OWNER_ID:
        return
    if not conn.is_enabled:
        state["conn_id"] = None
        await bot.send_message(OWNER_ID, t("disconnected"))
        return
    state["conn_id"] = conn.id
    rights = getattr(conn, "rights", None)
    text = t("connected", id=conn.id)
    # Avertisment doar dacă Telegram a trimis explicit drepturile și lipsește schimbarea numelui
    if rights is not None and not getattr(rights, "can_edit_name", False):
        text += t("no_right")
    await bot.send_message(OWNER_ID, text + "\n\n" + t("help"))


owner_only = F.from_user.id == OWNER_ID


@dp.message(Command("help"), owner_only)
async def cmd_help(m: Message):
    await m.answer(t("help"))


@dp.message(Command("lang"), owner_only)
async def cmd_lang(m: Message, command: CommandObject):
    arg = (command.args or "").strip().lower()
    if arg in TEXTS:
        state["lang"] = arg
        await m.answer(t("lang_ok"))
    else:
        await m.answer(t("lang_bad"))


@dp.message(Command("status"), owner_only)
async def cmd_status(m: Message):
    cur = " ".join(x for x in (state["current"] or ("—", "")) if x)
    await m.answer(t(
        "status",
        acc=t("acc_on") if state["conn_id"] else t("acc_off"),
        run=t("run_on") if state["running"] else t("run_off"),
        cur=cur,
        interval=state["interval"],
        order=t("order_rand") if state["random"] else t("order_loop"),
        active=len(active_names()),
        total=len(state["names"]),
    ))


@dp.message(Command("next"), owner_only)
async def cmd_next(m: Message, bot: Bot):
    await m.answer(await change_now(bot))


@dp.message(Command("stop"), owner_only)
async def cmd_stop(m: Message):
    state["running"] = False
    await m.answer(t("stop"))


@dp.message(Command("start"), owner_only)
async def cmd_start(m: Message):
    state["running"] = True
    await m.answer(t("start") + "\n\n" + t("help"))


@dp.message(Command("reload"), owner_only)
async def cmd_reload(m: Message):
    state["names"] = load_names()
    state["index"] = -1
    await m.answer(t("reload", n=len(state["names"])))


@dp.message(Command("random"), owner_only)
async def cmd_random(m: Message):
    state["random"] = not state["random"]
    await m.answer(t("random_on") if state["random"] else t("random_off"))


@dp.message(Command("interval"), owner_only)
async def cmd_interval(m: Message, command: CommandObject):
    arg = (command.args or "").strip()
    if not arg.isdigit():
        await m.answer(t("interval_bad"))
    elif int(arg) < MIN_INTERVAL:
        await m.answer(t("interval_min", n=MIN_INTERVAL))
    else:
        state["interval"] = int(arg)
        wake.set()  # reia ciclul imediat cu noul interval
        await m.answer(t("interval_ok", n=arg))


@dp.message(Command("set"), owner_only)
async def cmd_set(m: Message, command: CommandObject, bot: Bot):
    first, _, last = (command.args or "").partition("|")
    first, last = first.strip()[:64], last.strip()[:64]
    if not first:
        await m.answer(t("set_fmt"))
        return
    state["running"] = False
    err = await apply_name(bot, first, last)
    await m.answer(t("set_ok") if not err else t("set_fail", err=err))


@dp.message(Command("conn"), owner_only)
async def cmd_conn(m: Message, command: CommandObject, bot: Bot):
    arg = (command.args or "").strip()
    if arg:
        state["conn_id"] = arg
    cid = state["conn_id"]
    if not cid:
        await m.answer("Nu există niciun ID de conexiune.")
        return
    try:
        c = await bot.get_business_connection(cid)
        await m.answer(f"ID: {cid}\nValid: da\nActiv: {c.is_enabled}")
    except TelegramAPIError as e:
        msg = getattr(e, "message", None) or str(e)
        await m.answer(f"ID: {cid}\nInvalid: {msg}")


async def start_web():
    """Мини-сервер: Render требует, чтобы веб-сервис слушал порт."""
    async def health(_):
        return web.Response(text="ok")

    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT).start()


async def main():
    bot = Bot(BOT_TOKEN)
    state["names"] = load_names()
    print(f"Загружено имён: {len(state['names'])}")
    await start_web()
    asyncio.create_task(worker(bot))
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
