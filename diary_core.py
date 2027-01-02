# SPDX-License-Identifier: AGPL-3.0-or-later
# Keeper Keyring. Copyright (C) 2026 Carol and Josh (jhdrummer3).
"""The parts of Keeper Keyring that need no window.

The diary is one locked file. A random key locks the words (AES-256-GCM). That
key is itself locked twice: once with your password and once with your recovery
code. So the password can change, and a forgotten one can be replaced, but
nobody can read the file without one of the two.
"""
import base64
import calendar
import datetime
import hashlib
import json
import os
import random
import re
import secrets
import subprocess

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

VERSION = "1.4.0"
YEARS = 4
FIRST_DAY = datetime.date(2027, 1, 1)      # so four years end on December 31, 2030
HERE = os.path.dirname(os.path.abspath(__file__))
SHARE = os.environ.get("DAILY_DIARY_SHARE", HERE)
MONTHS = list(calendar.month_name)[1:]


def data_home():
    return os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")


def config_home():
    return os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")


def diary_path():
    return os.path.join(data_home(), "DailyDiary", "diary.json")


def settings_path():
    return os.path.join(config_home(), "daily-diary", "settings.json")


def write_file(path, text):
    """Write a private file so that a power cut never leaves half of it."""
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = path + ".new"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


# ---- Dates and quotes ----

def long_date(d):
    return "%s, %s %d, %d" % (d.strftime("%A"), MONTHS[d.month - 1], d.day, d.year)


def add_years(d, years):
    try:
        return d.replace(year=d.year + years)
    except ValueError:              # February 29
        return d.replace(year=d.year + years, day=28)


def days_in_month(month, year=2024):
    return calendar.monthrange(year, month)[1]


with open(os.path.join(SHARE, "data", "quotes.json"), encoding="utf-8") as _f:
    QUOTES = json.load(_f)
_order = list(range(len(QUOTES)))
random.Random(1461).shuffle(_order)


def quote_for(d):
    """(words, who). No quote comes twice within a year."""
    return tuple(QUOTES[_order[d.toordinal() % len(QUOTES)]])


# ---- The locked diary ----

class WrongPassword(Exception):
    pass


class DamagedDiary(Exception):
    pass


def _b64(b):
    return base64.b64encode(b).decode()


def _key_from(secret, salt):
    return hashlib.scrypt(secret.encode("utf-8"), salt=salt, n=2 ** 15, r=8, p=1, maxmem=2 ** 26, dklen=32)


def _seal(key, plain, label):
    nonce = secrets.token_bytes(12)
    return _b64(nonce + AESGCM(key).encrypt(nonce, plain, label))


def _open(key, sealed, label):
    raw = base64.b64decode(sealed)
    return AESGCM(key).decrypt(raw[:12], raw[12:], label)


def clean_code(code):
    return re.sub(r"\D", "", code)


def new_recovery_code():
    digits = "".join(secrets.choice("0123456789") for _ in range(20))
    return " ".join(digits[i:i + 4] for i in range(0, 20, 4))


# ---- Passwords for everything else ----

SAFE_LENGTH = 12        # a shorter diary password gets a friendly warning in the Passwords tab
OLDER = 10      # how many earlier passwords are kept for each one


def strong_password(length=16):
    """Letters, numbers and signs, without the ones that look or sound alike (l, I, 1, O, 0)."""
    kinds = ("abcdefghijkmnopqrstuvwxyz", "ABCDEFGHJKLMNPQRSTUVWXYZ", "23456789", "!@#*-")
    while True:
        p = "".join(secrets.choice("".join(kinds)) for _ in range(length))
        if all(any(c in kind for c in p) for kind in kinds):
            return p


def older_passwords(record, password, today=None):
    """The earlier passwords of this record, newest first, when it gets this password."""
    if not record:
        return []
    if not record["password"] or record["password"] == password:
        return record["old"]
    until = (today or datetime.date.today()).isoformat()
    return ([{"password": record["password"], "until": until}] + record["old"])[:OLDER]


class Diary:
    def __init__(self, path=None):
        self.path = path or diary_path()
        self.key = None
        self.locks = {}
        self.data = None
        self.short = False      # True when the diary password is short

    def exists(self):
        return os.path.exists(self.path)

    def _lock_with(self, name, secret):
        salt = secrets.token_bytes(16)
        self.locks[name] = {"salt": _b64(salt), "key": _seal(_key_from(secret, salt), self.key, name.encode())}

    def create(self, password):
        """Makes a new diary and gives its recovery code."""
        if self.exists():
            raise FileExistsError(self.path)
        code = new_recovery_code()
        self.short = len(password) < SAFE_LENGTH
        self.key = secrets.token_bytes(32)
        self.locks = {}
        self._lock_with("password", password)
        self._lock_with("recovery", clean_code(code))
        self.data = {"start": FIRST_DAY.isoformat(), "years": YEARS, "pages": {},
                     "notes": [], "contacts": [], "birthdays": [], "books": [], "passwords": []}
        self.save()
        return code

    def unlock(self, secret, name="password"):
        try:
            with open(self.path, encoding="utf-8") as f:
                box = json.load(f)
            lock = box["locks"][name]
            salt = base64.b64decode(lock["salt"])
            sealed_key, sealed_data, locks = lock["key"], box["diary"], box["locks"]
        except (ValueError, KeyError, TypeError) as e:
            raise DamagedDiary(str(e))
        if name == "recovery":
            secret = clean_code(secret)
        try:
            key = _open(_key_from(secret, salt), sealed_key, name.encode())
        except InvalidTag:
            raise WrongPassword()
        try:
            data = json.loads(_open(key, sealed_data, b"diary"))
        except (InvalidTag, ValueError) as e:
            raise DamagedDiary(str(e))
        data.setdefault("books", [])        # diaries from before 1.1.0
        data.setdefault("passwords", [])    # and before 1.4.0
        self.key, self.locks, self.data = key, locks, data
        self.short = name == "password" and len(secret) < SAFE_LENGTH

    def backup_to(self, path):
        """Saves a copy, which is locked just like the diary."""
        if os.path.realpath(path) == os.path.realpath(self.path):
            raise OSError("That is the diary itself. Choose another place or name.")
        self.save()
        with open(self.path, encoding="utf-8") as f:
            text = f.read()
        write_file(path, text)
        with open(path, encoding="utf-8") as f:
            if f.read() != text:
                raise OSError("The copy is not the same as the diary.")

    def restore_from(self, path):
        """Brings a backup copy in, only where there is no diary yet."""
        if self.exists():
            raise FileExistsError(self.path)
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
            box = json.loads(text)
            if box["app"] != "daily-diary" or not box["diary"] or not box["locks"]["password"]["key"]:
                raise ValueError("not a diary")
        except (ValueError, KeyError, TypeError) as e:
            raise DamagedDiary(str(e))
        write_file(self.path, text)

    def change_password(self, password):
        self._lock_with("password", password)
        self.save()
        self.short = len(password) < SAFE_LENGTH

    def save(self):
        words = json.dumps(self.data, ensure_ascii=False).encode("utf-8")
        write_file(self.path, json.dumps({"app": "daily-diary", "format": 1, "locks": self.locks,
                                          "diary": _seal(self.key, words, b"diary")}))

    def lock(self):
        self.key = None
        self.data = None

    # The pages
    @property
    def first_day(self):
        return datetime.date.fromisoformat(self.data["start"])

    @property
    def last_day(self):
        return add_years(self.first_day, self.data["years"]) - datetime.timedelta(days=1)

    def clamp(self, d):
        return max(self.first_day, min(self.last_day, d))

    def page(self, d):
        return self.data["pages"].get(d.isoformat(), "")

    def set_page(self, d, text):
        """True when the page changed."""
        if text == self.page(d):
            return False
        if text.strip():
            self.data["pages"][d.isoformat()] = text
        else:
            self.data["pages"].pop(d.isoformat(), None)
        return True

    def find(self, words=""):
        """Written pages with all these words, newest first."""
        want = words.lower().split()
        found = []
        for day in sorted(self.data["pages"], reverse=True):
            text = self.data["pages"][day]
            d = datetime.date.fromisoformat(day)
            hay = (text + " " + long_date(d)).lower()
            if all(w in hay for w in want):
                found.append((d, text))
        return found

    def books_finished_in(self, year):
        return sum(1 for b in self.data["books"] if b["finished"].startswith("%d-" % year))

    def birthdays_on(self, d):
        out = []
        for b in self.data["birthdays"]:
            day = min(b["day"], days_in_month(b["month"], d.year))
            if (b["month"], day) == (d.month, d.day):
                age = d.year - b["year"] if b.get("year") else 0
                out.append("Today is %s birthday%s." % (possessive(b["name"]), ", turning %d" % age if age > 0 else ""))
        return out


def possessive(name):
    return name + "'s"


# ---- Settings (nothing private is kept here) ----

DEFAULTS = {"welcome": True, "reminder": True, "hour": 20, "minute": 0, "size": 0,
            "lock_minutes": 10, "calendar_person": "", "last_written": ""}


def load_settings():
    s = dict(DEFAULTS)
    try:
        with open(settings_path(), encoding="utf-8") as f:
            saved = json.load(f)
        s.update({k: v for k, v in saved.items() if k in DEFAULTS and type(v) is type(DEFAULTS[k])})
    except (OSError, ValueError, AttributeError):
        pass
    return s


def save_settings(s):
    write_file(settings_path(), json.dumps(s, indent=1))


# ---- Birthdays in Talking Calendar ----
# Talking Calendar keeps reminders.txt for each person: id, date, time, repeat,
# minutes early, last rung, snoozed until, words, with tabs between them.
# While it is open it holds the list in memory and would write over changes, so
# they wait in a queue until it is closed.

TC_HEADER = ("# Talking Calendar reminders. id, date, time, repeat, minutes early, last rung, "
             "snoozed until, words (tab separated)\n")
WARN = {"both": [1440, 0], "day": [0], "before": [1440]}


def tc_folder():
    return os.path.join(data_home(), "SonaGroop", "TalkingCalendar")


def tc_queue_path():
    return os.path.join(data_home(), "DailyDiary", "calendar-queue.json")


def tc_people():
    try:
        with open(os.path.join(tc_folder(), "players.txt"), encoding="utf-8") as f:
            return [l.split("\t")[0].strip() for l in f if l.strip() and not l.startswith("#")]
    except OSError:
        return []


def tc_person(settings):
    """Whose Talking Calendar gets the birthdays. "" when nobody signed in yet."""
    people = tc_people()
    if settings.get("calendar_person") in people:
        return settings["calendar_person"]
    try:
        with open(os.path.join(tc_folder(), "last-player.txt"), encoding="utf-8") as f:
            last = f.read().strip()
        if last in people:
            return last
    except OSError:
        pass
    return people[0] if people else ""


def tc_is_open():
    try:
        with open(os.path.join(tc_folder(), "running.txt"), encoding="utf-8") as f:
            beat = int(float(f.read().strip()))
    except (OSError, ValueError):
        return False
    now = datetime.datetime.now()
    minutes = (now.date() - datetime.date(1970, 1, 1)).days * 1440 + now.hour * 60 + now.minute
    return 0 <= minutes - beat <= 2


def tc_reminders_path(person):
    if not person:      # Talking Calendar gives these to the first person who signs in
        return os.path.join(tc_folder(), "reminders.txt")
    safe = "".join("_" if c == " " else c for c in person if c == " " or c in "-_" or (c.isascii() and c.isalnum()))
    return os.path.join(tc_folder(), "players", safe or "player", "reminders.txt")


def tc_entry(birthday, person, today=None):
    """What Talking Calendar should hold for this birthday."""
    year = (today or datetime.date.today()).year
    while birthday["day"] > days_in_month(birthday["month"], year):
        year -= 1               # February 29 starts in a leap year
    words = " ".join(possessive(birthday["name"]).split()) + " birthday"
    if birthday.get("year"):
        words += ", born %d" % birthday["year"]
    return {"person": person, "date": "%d-%02d-%02d" % (year, birthday["month"], birthday["day"]),
            "words": words, "early": WARN[birthday.get("warn", "both")]}


def _load_queue():
    try:
        with open(tc_queue_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def tc_change(old, new):
    """Swap one birthday (old, or None) for another (new, or None).
    Returns True when done, False when it waits for Talking Calendar to close."""
    write_file(tc_queue_path(), json.dumps(_load_queue() + [[old, new]]))
    return tc_run_queue()


def tc_run_queue():
    queue = _load_queue()
    if not queue:
        return True
    if tc_is_open():
        return False
    for old, new in queue:
        if old:
            _tc_edit(old, None)
        if new:
            _tc_edit(new, new)      # first take away the same one, so it is never there twice
    os.remove(tc_queue_path())
    return True


def _tc_edit(gone, new):
    path = tc_reminders_path(gone["person"])
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
    except FileNotFoundError:
        if not new:
            return
        lines = [TC_HEADER]
    keep, best = [], 0
    for line in lines:
        f = line.rstrip("\r\n").split("\t")
        if line.startswith("#") or len(f) < 8:
            keep.append(line if line.endswith("\n") else line + "\n")
            continue
        if f[0].isdigit():
            best = max(best, int(f[0]))
        if f[3] == "yearly" and f[1][-5:] == gone["date"][-5:] and " ".join(f[7:]).strip() == gone["words"]:
            continue
        keep.append("\t".join(f) + "\n")
    if new:
        for early in new["early"]:
            best += 1
            keep.append("\t".join([str(best), new["date"], "allday", "yearly", str(early), "0", "0", new["words"]]) + "\n")
    if keep != lines:
        write_file(path, "".join(keep))


# ---- The daily reminder ----

def launcher():
    """A path to this program that stays right after updates."""
    for p in ("~/.local/share/daily-diary/app/bin/daily-diary", "~/.nix-profile/bin/daily-diary"):
        if os.path.exists(os.path.expanduser(p)):
            return os.path.expanduser(p)
    return os.environ.get("DAILY_DIARY_EXE") or os.path.join(HERE, "daily_diary.py")


def set_reminder(settings):
    """Sets the user's own daily timer to match the settings. True when it worked."""
    units = os.path.join(config_home(), "systemd", "user")
    service = os.path.join(units, "daily-diary-reminder.service")
    timer = os.path.join(units, "daily-diary-reminder.timer")
    want = {
        service: "[Unit]\nDescription=Keeper Keyring reminder across the screen\n\n"
                 "[Service]\nType=oneshot\nExecStart=\"%s\" --remind\n" % launcher().replace("%", "%%"),
        timer: "[Unit]\nDescription=Remind me every day to write in my diary\n\n"
               "[Timer]\nOnCalendar=*-*-* %02d:%02d:00\nAccuracySec=5s\nPersistent=true\n\n"
               "[Install]\nWantedBy=timers.target\n" % (settings["hour"], settings["minute"]),
    }

    def ctl(*args):
        return subprocess.run(["systemctl", "--user", *args], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=20).returncode == 0
    try:
        if not settings["reminder"]:
            if os.path.exists(timer):
                return ctl("disable", "--now", os.path.basename(timer))
            return True
        changed = False
        for path, text in want.items():
            old = None
            if os.path.exists(path):
                with open(path, encoding="utf-8") as f:
                    old = f.read()
            if old != text:
                write_file(path, text)
                changed = True
        name = os.path.basename(timer)
        if changed:
            return ctl("daemon-reload") and ctl("enable", name) and ctl("restart", name)
        return ctl("is-active", name) or ctl("enable", "--now", name)
    except (OSError, subprocess.SubprocessError):
        return False
