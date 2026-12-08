import asyncio
import os
import random
import re
import time as timelib
from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramRetryAfter
from aiogram.filters import Command, CommandObject
from aiogram.types import (
    BusinessConnection,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

BOT_TOKEN = os.environ["BOT_TOKEN"]
OWNER_ID = int(os.environ["OWNER_ID"])
BUSINESS_CONNECTION_ID = (os.environ.get("BUSINESS_CONNECTION_ID") or "").strip() or None
DEFAULT_INTERVAL = int(os.environ.get("INTERVAL", "1800"))  # 30 minute
TZ_NAME = os.environ.get("TZ_NAME", "Europe/Chisinau")
BOT_LANG = os.environ.get("BOT_LANG", "ro")
PORT = int(os.environ.get("PORT", "10000"))
NAMES_FILE = Path("names.txt")
MIN_INTERVAL = 60
MAX_NAMES = 200
LIST_HEADER = "# Lista de nume (nu șterge acest mesaj fixat, din el se reîncarcă lista)"


TEXTS = {
    "ro": {
        "not_connected": "Botul nu este încă conectat: Setări → Telegram Business → Chatboturi.",
        "disconnected": "Botul a fost deconectat de la cont.",
        "connected": "Cont conectat.\n\nCa să păstrați conexiunea după repornirea serverului, adăugați în Render → Environment variabila:\nBUSINESS_CONNECTION_ID = {id}",
        "no_right": "\n\n⚠️ Botul nu are dreptul „Modificarea numelui”. Activați-l în setările chatbotului.",
        "help": (
            "Comenzi:\n"
            "/menu — butoanele\n"
            "/list — arată lista de nume\n"
            "/setlist — setează lista nouă (1.Nume 2.Nume ...)\n"
            "/cancel — anulează editarea listei\n"
            "/status — starea curentă\n"
            "/next — schimbă numele acum\n"
            "/stop — pauză\n"
            "/start — continuă\n"
            "/random — ordine aleatorie pornit/oprit\n"
            "/interval 1800 — intervalul în secunde\n"
            "/set Prenume | Nume — setează numele manual (pune pe pauză)\n"
            "/conn [ID] — verifică/setează ID-ul conexiunii\n"
            "/lang ru|en|ro — limba interfeței"
        ),
        "status": (
            "Cont: {acc}\nSchimbare automată: {run}\nNume curent: {cur}\n"
            "Interval: {interval} sec.\nUrmătoarea schimbare: {nxt}\n"
            "Ordine: {order}\nNume disponibile acum: {active} din {total}"
        ),
        "acc_on": "conectat", "acc_off": "neconectat",
        "run_on": "activă", "run_off": "pe pauză",
        "order_rand": "aleatorie", "order_loop": "în cerc",
        "next_in": "peste ~{m} min",
        "next_ok": "Gata: {name}",
        "next_none": "Nu sunt nume disponibile acum. Trimite /setlist.",
        "next_fail": "Nu a reușit: {err}",
        "stop": "Pauză. Continuați cu /start",
        "start": "Schimbarea automată este pornită.",
        "random_on": "Ordine aleatorie: pornită",
        "random_off": "Ordine aleatorie: oprită",
        "interval_bad": "Indicați numărul de secunde, de exemplu: /interval 1800",
        "interval_min": "Minimum {n} sec.",
        "interval_ok": "Interval: {n} sec. Cronometrul a fost repornit.",
        "set_fmt": "Format: /set Prenume | Nume",
        "set_ok": "Gata, schimbarea automată este pe pauză (/start pentru a continua).",
        "set_fail": "Nu a reușit: {err}",
        "lang_ok": "Limba: română",
        "lang_bad": "Format: /lang ru, /lang en sau /lang ro",
        "btn_next": "🔄 Schimbă numele acum",
        "btn_pause": "⏸ Pauză automat",
        "btn_resume": "▶️ Pornește automat",
        "btn_list": "📋 Lista",
        "btn_edit": "✏️ Editează lista",
        "menu": "Meniu. Schimbare automată: {run}.",
        "list_title": "Lista de nume ({n}):\n\n{items}",
        "list_empty": "Lista este goală. Trimite /setlist și apoi lista numerotată.",
        "setlist_prompt": (
            "Trimite lista într-un singur mesaj, în formatul:\n\n"
            "1.Nume\n2.Nume\n3.Nume\n\n"
            "Pentru prenume și nume separate folosește |, de exemplu: 1.Ion | Popescu\n"
            "Anulare: /cancel"
        ),
        "setlist_ok": "Lista a fost salvată: {n} nume.",
        "setlist_bad": "Nu am găsit niciun nume. Trimite lista ca 1.Nume, 2.Nume ... sau /cancel.",
        "setlist_nopin": "\n\n⚠️ Nu am putut fixa lista în chat. După repornirea serverului lista revine la names.txt.",
        "cancel": "Anulat.",
    },
    "en": {
        "not_connected": "The bot is not connected yet: Settings → Telegram Business → Chatbots.",
        "disconnected": "The bot has been disconnected from the account.",
        "connected": "Account connected.\n\nTo keep the connection after a server restart, add this variable in Render → Environment:\nBUSINESS_CONNECTION_ID = {id}",
        "no_right": "\n\n⚠️ The bot lacks the “Change name” right. Enable it in the chatbot settings.",
        "help": (
            "Commands:\n"
            "/menu — buttons\n"
            "/list — show the name list\n"
            "/setlist — set a new list (1.Name 2.Name ...)\n"
            "/cancel — cancel list editing\n"
            "/status — current state\n"
            "/next — change the name now\n"
            "/stop — pause\n"
            "/start — resume\n"
            "/random — toggle random order\n"
            "/interval 1800 — interval in seconds\n"
            "/set First | Last — set a name manually (pauses auto-change)\n"
            "/conn [ID] — check/set the connection ID\n"
            "/lang ru|en|ro — interface language"
        ),
        "status": (
            "Account: {acc}\nAuto-change: {run}\nCurrent name: {cur}\n"
            "Interval: {interval} s\nNext change: {nxt}\n"
            "Order: {order}\nNames available now: {active} of {total}"
        ),
        "acc_on": "connected", "acc_off": "not connected",
        "run_on": "running", "run_off": "paused",
        "order_rand": "random", "order_loop": "in a loop",
        "next_in": "in ~{m} min",
        "next_ok": "Done: {name}",
        "next_none": "No names are available right now. Send /setlist.",
        "next_fail": "Failed: {err}",
        "stop": "Paused. Resume with /start",
        "start": "Auto-change is on.",
        "random_on": "Random order: on",
        "random_off": "Random order: off",
        "interval_bad": "Enter a number of seconds, e.g.: /interval 1800",
        "interval_min": "Minimum is {n} s.",
        "interval_ok": "Interval: {n} s. The timer was restarted.",
        "set_fmt": "Format: /set First | Last",
        "set_ok": "Done, auto-change is paused (/start to resume).",
        "set_fail": "Failed: {err}",
        "lang_ok": "Language: English",
        "lang_bad": "Format: /lang ru, /lang en or /lang ro",
        "btn_next": "🔄 Change name now",
        "btn_pause": "⏸ Pause auto-change",
        "btn_resume": "▶️ Start auto-change",
        "btn_list": "📋 List",
        "btn_edit": "✏️ Edit list",
        "menu": "Menu. Auto-change: {run}.",
        "list_title": "Name list ({n}):\n\n{items}",
        "list_empty": "The list is empty. Send /setlist and then the numbered list.",
        "setlist_prompt": (
            "Send the list in one message, in this format:\n\n"
            "1.Name\n2.Name\n3.Name\n\n"
            "For separate first and last names use |, e.g.: 1.John | Smith\n"
            "Cancel: /cancel"
        ),
        "setlist_ok": "List saved: {n} names.",
        "setlist_bad": "No names found. Send the list as 1.Name, 2.Name ... or /cancel.",
        "setlist_nopin": "\n\n⚠️ I could not pin the list in the chat. After a server restart the list falls back to names.txt.",
        "cancel": "Cancelled.",
    },
    "ru": {
        "not_connected": "Бот ещё не подключён: Настройки → Telegram для бизнеса → Чат-боты.",
        "disconnected": "Бот отключён от аккаунта.",
        "connected": "Аккаунт подключён.\n\nЧтобы подключение пережило перезапуск сервера, добавьте в Render → Environment переменную:\nBUSINESS_CONNECTION_ID = {id}",
        "no_right": "\n\n⚠️ У бота нет права «Изменять имя». Включите его в настройках чат-бота.",
        "help": (
            "Команды:\n"
            "/menu — кнопки\n"
            "/list — показать список имён\n"
            "/setlist — задать новый список (1.Имя 2.Имя ...)\n"
            "/cancel — отменить редактирование списка\n"
            "/status — текущее состояние\n"
            "/next — сменить имя сейчас\n"
            "/stop — пауза\n"
            "/start — продолжить\n"
            "/random — вкл/выкл случайный порядок\n"
            "/interval 1800 — интервал в секундах\n"
            "/set Имя | Фамилия — задать имя вручную (ставит паузу)\n"
            "/conn [ID] — проверить/задать ID подключения\n"
            "/lang ru|en|ro — язык интерфейса"
        ),
        "status": (
            "Аккаунт: {acc}\nАвтосмена: {run}\nТекущее имя: {cur}\n"
            "Интервал: {interval} сек.\nСледующая смена: {nxt}\n"
            "Порядок: {order}\nИмён сейчас доступно: {active} из {total}"
        ),
        "acc_on": "подключён", "acc_off": "не подключён",
        "run_on": "работает", "run_off": "на паузе",
        "order_rand": "случайный", "order_loop": "по кругу",
        "next_in": "через ~{m} мин.",
        "next_ok": "Готово: {name}",
        "next_none": "Сейчас нет доступных имён. Отправьте /setlist.",
        "next_fail": "Не вышло: {err}",
        "stop": "Пауза. Продолжить: /start",
        "start": "Автосмена включена.",
        "random_on": "Случайный порядок: включён",
        "random_off": "Случайный порядок: выключен",
        "interval_bad": "Укажите число секунд, например: /interval 1800",
        "interval_min": "Минимум {n} сек.",
        "interval_ok": "Интервал: {n} сек. Таймер перезапущен.",
        "set_fmt": "Формат: /set Имя | Фамилия",
        "set_ok": "Готово, автосмена на паузе (/start чтобы продолжить).",
        "set_fail": "Не вышло: {err}",
        "lang_ok": "Язык: русский",
        "lang_bad": "Формат: /lang ru, /lang en или /lang ro",
        "btn_next": "🔄 Сменить имя сейчас",
        "btn_pause": "⏸ Пауза автосмены",
        "btn_resume": "▶️ Включить автосмену",
        "btn_list": "📋 Список",
        "btn_edit": "✏️ Изменить список",
        "menu": "Меню. Автосмена: {run}.",
        "list_title": "Список имён ({n}):\n\n{items}",
        "list_empty": "Список пуст. Отправьте /setlist, а затем нумерованный список.",
        "setlist_prompt": (
            "Отправьте список одним сообщением в формате:\n\n"
            "1.Имя\n2.Имя\n3.Имя\n\n"
            "Для имени и фамилии отдельно используйте |, например: 1.Иван | Петров\n"
            "Отмена: /cancel"
        ),
        "setlist_ok": "Список сохранён: {n} имён.",
        "setlist_bad": "Имена не найдены. Отправьте список как 1.Имя, 2.Имя ... или /cancel.",
        "setlist_nopin": "\n\n⚠️ Не удалось закрепить список в чате. После перезапуска сервера список вернётся к names.txt.",
        "cancel": "Отменено.",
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
    "awaiting": False,   # așteaptă lista nouă de la proprietar
    "pin_id": None,      # mesajul fixat în care e salvată lista
    "next_at": None,
}

NUM_RE = re.compile(r"^\s*\d+\s*[.)]\s*")
WINDOW_RE = re.compile(r"^\[(\d{1,2}:\d{2})-(\d{1,2}:\d{2})\]\s*(.+)$")


def now_local() -> datetime:
    return datetime.now(ZoneInfo(TZ_NAME))


def parse_time(s: str) -> time:
    h, m = map(int, s.split(":"))
    return time(h, m)


def parse_entry(line: str):
    """'1.Ion | Popescu' sau '2.[08:00-18:00] Ana' -> dict sau None."""
    line = NUM_RE.sub("", line.strip(), count=1).strip()
    if not line or line.startswith("#"):
        return None
    raw = line
    start = end = None
    m = WINDOW_RE.match(line)
    if m:
        try:
            start, end = parse_time(m[1]), parse_time(m[2])
            line = m[3]
        except ValueError:
            start = end = None
    first, _, last = line.partition("|")
    first, last = first.strip(), last.strip()
    if not first:
        return None
    return {"first": first[:64], "last": last[:64], "start": start, "end": end, "raw": raw}


def parse_list(text: str) -> list:
    names = []
    for raw in text.splitlines():
        entry = parse_entry(raw)
        if entry:
            names.append(entry)
    return names[:MAX_NAMES]


def load_names_file() -> list:
    if not NAMES_FILE.exists():
        return []
    return parse_list(NAMES_FILE.read_text(encoding="utf-8"))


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


def list_text() -> str:
    if not state["names"]:
        return t("list_empty")
    items = "\n".join(f"{i}.{n['raw']}" for i, n in enumerate(state["names"], 1))
    return t("list_title", n=len(state["names"]), items=items)


def keyboard() -> InlineKeyboardMarkup:
    toggle = t("btn_pause") if state["running"] else t("btn_resume")
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t("btn_next"), callback_data="act:next")],
        [
            InlineKeyboardButton(text=t("btn_list"), callback_data="act:list"),
            InlineKeyboardButton(text=t("btn_edit"), callback_data="act:edit"),
        ],
        [InlineKeyboardButton(text=toggle, callback_data="act:toggle")],
    ])


def run_label() -> str:
    return t("run_on") if state["running"] else t("run_off")


# ---------- salvarea listei într-un mesaj fixat (supraviețuiește repornirilor) ----------

async def persist_list(bot: Bot) -> bool:
    text = LIST_HEADER + "\n" + "\n".join(f"{i}.{n['raw']}" for i, n in enumerate(state["names"], 1))
    try:
        msg = await bot.send_message(OWNER_ID, text, disable_notification=True)
        await bot.pin_chat_message(OWNER_ID, msg.message_id, disable_notification=True)
    except TelegramAPIError as e:
        print(f"Nu am putut fixa lista: {e}")
        return False
    old = state["pin_id"]
    state["pin_id"] = msg.message_id
    if old and old != msg.message_id:
        try:
            await bot.delete_message(OWNER_ID, old)
        except TelegramAPIError:
            pass
    return True


async def load_pinned_list(bot: Bot):
    try:
        chat = await bot.get_chat(OWNER_ID)
    except TelegramAPIError as e:
        print(f"Nu am putut citi chatul: {e}")
        return None
    pm = getattr(chat, "pinned_message", None)
    if pm is not None and pm.text and pm.text.startswith("# Lista"):
        state["pin_id"] = pm.message_id
        return parse_list(pm.text)
    return None


# ---------- schimbarea numelui ----------

async def apply_name(bot: Bot, first: str, last: str = "") -> str:
    """Returnează "" la succes sau textul erorii."""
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
            print(f"[{now_local():%H:%M:%S}] Nume: {first} {last}".strip())
            return ""
        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 1)
        except TelegramAPIError as e:
            msg = getattr(e, "message", None) or str(e)
            print(f"Eroare: {msg}")
            return msg


async def change_now(bot: Bot) -> str:
    """Schimbă numele acum și repornește cronometrul. Returnează textul pentru utilizator."""
    entry = pick_next()
    if not entry:
        return t("next_none")
    err = await apply_name(bot, entry["first"], entry["last"])
    wake.set()  # repornește cronometrul de 30 min
    if err:
        return t("next_fail", err=err)
    return t("next_ok", name=f"{entry['first']} {entry['last']}".strip())


async def worker(bot: Bot):
    while True:
        wake.clear()
        state["next_at"] = timelib.time() + state["interval"]
        try:
            await asyncio.wait_for(wake.wait(), timeout=state["interval"])
            continue  # trezit manual: doar repornește cronometrul
        except asyncio.TimeoutError:
            pass
        if state["running"]:
            entry = pick_next()
            if entry:
                await apply_name(bot, entry["first"], entry["last"])


# ---------- handlere ----------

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
    if rights is not None and not getattr(rights, "can_edit_name", False):
        text += t("no_right")
    await bot.send_message(OWNER_ID, text + "\n\n" + t("help"))


owner_only = F.from_user.id == OWNER_ID


@dp.message(Command("help"), owner_only)
async def cmd_help(m: Message):
    await m.answer(t("help"))


@dp.message(Command("menu"), owner_only)
async def cmd_menu(m: Message):
    await m.answer(t("menu", run=run_label()), reply_markup=keyboard())


@dp.message(Command("list"), owner_only)
async def cmd_list(m: Message):
    await m.answer(list_text())


async def apply_list(m: Message, bot: Bot, text: str):
    names = parse_list(text)
    if not names:
        await m.answer(t("setlist_bad"))
        return
    state["names"] = names
    state["index"] = -1
    state["awaiting"] = False
    ok = await persist_list(bot)
    await m.answer(t("setlist_ok", n=len(names)) + ("" if ok else t("setlist_nopin")),
                   reply_markup=keyboard())


@dp.message(Command("setlist"), owner_only)
async def cmd_setlist(m: Message, command: CommandObject, bot: Bot):
    if command.args and command.args.strip():
        await apply_list(m, bot, command.args)
    else:
        state["awaiting"] = True
        await m.answer(t("setlist_prompt"))


@dp.message(Command("cancel"), owner_only)
async def cmd_cancel(m: Message):
    state["awaiting"] = False
    await m.answer(t("cancel"))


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
    if state["running"] and state["next_at"]:
        mins = max(0, round((state["next_at"] - timelib.time()) / 60))
        nxt = t("next_in", m=mins)
    else:
        nxt = "—"
    await m.answer(t(
        "status",
        acc=t("acc_on") if state["conn_id"] else t("acc_off"),
        run=run_label(),
        cur=cur,
        interval=state["interval"],
        nxt=nxt,
        order=t("order_rand") if state["random"] else t("order_loop"),
        active=len(active_names()),
        total=len(state["names"]),
    ), reply_markup=keyboard())


@dp.message(Command("next"), owner_only)
async def cmd_next(m: Message, bot: Bot):
    await m.answer(await change_now(bot), reply_markup=keyboard())


@dp.message(Command("stop"), owner_only)
async def cmd_stop(m: Message):
    state["running"] = False
    await m.answer(t("stop"), reply_markup=keyboard())


@dp.message(Command("start"), owner_only)
async def cmd_start(m: Message):
    state["running"] = True
    await m.answer(t("start") + "\n\n" + t("help"), reply_markup=keyboard())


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
        wake.set()  # repornește cronometrul cu noul interval (fără schimbare imediată)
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


# Lista trimisă ca mesaj obișnuit, după /setlist sau după butonul „Editează lista”
@dp.message(owner_only, F.text, ~F.text.startswith("/"), lambda m: state["awaiting"])
async def on_list_text(m: Message, bot: Bot):
    await apply_list(m, bot, m.text)


# ---------- butoane ----------

@dp.callback_query(F.data.startswith("act:"), owner_only)
async def on_action(cb: CallbackQuery, bot: Bot):
    action = cb.data.split(":", 1)[1]
    await cb.answer()
    if action == "next":
        await bot.send_message(OWNER_ID, await change_now(bot), reply_markup=keyboard())
    elif action == "list":
        await bot.send_message(OWNER_ID, list_text())
    elif action == "edit":
        state["awaiting"] = True
        await bot.send_message(OWNER_ID, t("setlist_prompt"))
    elif action == "toggle":
        state["running"] = not state["running"]
        try:
            if cb.message:
                await cb.message.edit_reply_markup(reply_markup=keyboard())
        except TelegramBadRequest:
            pass
        await bot.send_message(OWNER_ID, t("start") if state["running"] else t("stop"))


async def start_web():
    """Mini-server: Render cere ca serviciul web să asculte pe un port."""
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
    pinned = await load_pinned_list(bot)
    if pinned is not None:
        state["names"] = pinned
        print(f"Nume încărcate din mesajul fixat: {len(pinned)}")
    else:
        state["names"] = load_names_file()
        print(f"Nume încărcate din names.txt: {len(state['names'])}")
    await start_web()
    asyncio.create_task(worker(bot))
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
