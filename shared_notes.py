# SPDX-License-Identifier: AGPL-3.0-or-later
# Keeper Keyring. Copyright (C) 2026 Carol and Josh (jhdrummer3).
"""Shared notes that travel by email, locked. No window and no internet here.

Each diary has a key pair (ECDH, P-256). Two people swap the open halves by
email once. From then on both can work out the same key, and nobody who only
sees the emails can. A note is always sent whole, and what comes in is joined
with what is here, so emails may cross, get lost or come twice.
www/shared.js does the same for Windows and Android.
"""
import base64
import datetime
import hashlib
import json
import re
import secrets
import urllib.parse

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from diary_core import _b64, _open, _seal

START, END = "[KEEPER KEYRING START]", "[KEEPER KEYRING END]"
MAX_TEXT = 4000000


class Problem(Exception):
    """The message is for the person."""


def tidy(name):
    return " ".join(name.split())[:80]


def after(parts):
    """The time now, but always later than what is there, also when somebody's clock is wrong."""
    t = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    if parts:
        t = max(t, datetime.datetime.strptime(max(p["when"] for p in parts), "%Y-%m-%dT%H:%M:%SZ") + datetime.timedelta(seconds=1))
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def pub_id(pub):
    return hashlib.sha256(base64.b64decode(pub)).hexdigest()[:20]


def _wrap(message):
    raw = _b64(json.dumps(message, ensure_ascii=False).encode("utf-8"))
    return "\n".join([START, *(raw[i:i + 64] for i in range(0, len(raw), 64)), END])


def find_messages(text):
    """The Keeper Keyring messages in an email, also when it was quoted or wrapped."""
    if len(text) > MAX_TEXT:
        raise Problem("That is too long to be a Keeper Keyring email.")
    found = re.findall(re.escape(START) + r"(.*?)" + re.escape(END), text, re.S)
    if not found:
        raise Problem("There is no whole Keeper Keyring message there. Copy the whole email and try again.")
    out = []
    for body in found:
        try:
            m = json.loads(base64.b64decode(re.sub(r"[^A-Za-z0-9+/=]", "", body), validate=True))
            assert m["v"] == 1 and m["t"] in ("hello", "note") and isinstance(m["from"], str)
            if m["t"] == "hello":
                assert len(base64.b64decode(m["pub"], validate=True)) == 65 and pub_id(m["pub"]) == m["from"]
                assert isinstance(m["name"], str) and tidy(m["name"])
                m["name"] = tidy(m["name"])
            else:
                assert isinstance(m["box"], str)
        except (ValueError, KeyError, TypeError, AssertionError):
            raise Problem("That message is damaged. Ask for it to be sent again.")
        out.append(m)
    return out


def has_message(text):
    return START in (text or "") and END in text


class Shared:
    def __init__(self, data):
        self.d = data.setdefault("shared", {"me": None, "people": [], "notes": []})

    @property
    def me(self):
        return self.d["me"]

    @property
    def people(self):
        return self.d["people"]

    @property
    def notes(self):
        return self.d["notes"]

    def start(self, name):
        key = ec.generate_private_key(ec.SECP256R1())
        pub = _b64(key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint))
        secret = _b64(key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        self.d["me"] = {"id": pub_id(pub), "name": tidy(name), "pub": pub, "secret": secret}

    def person(self, pid):
        return next((p for p in self.people if p["id"] == pid), None)

    def name_of(self, pid):
        p = self.person(pid)
        return "You" if pid == self.me["id"] else p["name"] if p else "Somebody"

    # -- Connecting --
    def hello(self, answer_to=""):
        me = self.me
        return _wrap({"v": 1, "t": "hello", "from": me["id"], "name": me["name"], "pub": me["pub"], "re": answer_to})

    def connect(self, m, email):
        try:
            self._key(m["pub"])
        except ValueError:
            raise Problem("That message is damaged. Ask for it to be sent again.")
        p = {"id": m["from"], "name": m["name"], "email": email.strip(), "pub": m["pub"]}
        self.people.append(p)
        return p

    def disconnect(self, p):
        self.d["people"] = [q for q in self.people if q["id"] != p["id"]]
        self.d["notes"] = [n for n in self.notes if n["with"] != p["id"]]

    def check_number(self, p):
        """The same 12 numbers on both sides, unless somebody changed the emails on the way."""
        both = "".join(sorted([self.me["pub"], p["pub"]]))
        n = int.from_bytes(hashlib.sha256(both.encode()).digest()[:8], "big") % 10 ** 12
        return " ".join(("%012d" % n)[i:i + 4] for i in (0, 4, 8))

    def _key(self, pub):
        mine = serialization.load_der_private_key(base64.b64decode(self.me["secret"]), None)
        theirs = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), base64.b64decode(pub))
        return HKDF(hashes.SHA256(), 32, b"", b"keeper-keyring shared notes 1").derive(mine.exchange(ec.ECDH(), theirs))

    # -- Notes --
    def new_note(self, pid, name, text):
        n = {"id": secrets.token_hex(12), "with": pid, "name": tidy(name) or tidy(text)[:40], "parts": [],
             "draft": "", "sent": False, "new": False}
        self.notes.append(n)
        self.add(n, text)
        return n

    def add(self, note, text):
        if not text.strip():
            return False
        note["parts"].append({"id": secrets.token_hex(12), "by": self.me["id"], "when": after(note["parts"]), "rev": 1, "text": text.strip()})
        note["sent"] = False
        return True

    def my_parts(self, note):
        return [p for p in self.parts(note) if p["by"] == self.me["id"]]

    @staticmethod
    def parts(note):
        return sorted((p for p in note["parts"] if p["text"]), key=lambda p: (p["when"], p["id"]))

    def change(self, note, part, text):
        """Only your own words. Empty takes them away."""
        if part["text"] != text.strip():
            part["text"] = text.strip()
            part["rev"] += 1
            note["sent"] = False

    def delete(self, note):
        self.d["notes"] = [n for n in self.notes if n is not note]

    def title(self, n):
        return "%s, with %s%s%s" % (n["name"], self.name_of(n["with"]), ", new" if n["new"] else "", "" if n["sent"] else ", not emailed yet")

    def read(self, note):
        out = []
        for p in self.parts(note):
            t = datetime.datetime.strptime(p["when"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc).astimezone()
            when = "%s %d, %d, %d:%02d %s" % (t.strftime("%B"), t.day, t.year, t.hour % 12 or 12, t.minute, "AM" if t.hour < 12 else "PM")
            out.append("%s, %s:\n%s" % (self.name_of(p["by"]), when, p["text"]))
        return "\n\n".join(out)

    def pack(self, note):
        them = self.person(note["with"])
        words = json.dumps({"id": note["id"], "name": note["name"], "parts": note["parts"]}, ensure_ascii=False).encode("utf-8")
        label = "keeper-note:%s:%s" % (self.me["id"], them["id"])
        return _wrap({"v": 1, "t": "note", "from": self.me["id"], "box": _seal(self._key(them["pub"]), words, label.encode())})

    def bring_in(self, m):
        """Joins a note that came by email with the one here. Returns (note, how many parts are new or changed)."""
        them = self.person(m["from"])
        if not them:
            raise Problem("This note is from somebody you are not connected with yet, or it was not meant for this diary. Connect first.")
        try:
            label = "keeper-note:%s:%s" % (them["id"], self.me["id"])
            got = json.loads(_open(self._key(them["pub"]), m["box"], label.encode()))
        except (InvalidTag, ValueError):
            raise Problem("This note cannot be opened. It is damaged, or it was not meant for this diary.")
        try:
            assert isinstance(got["id"], str) and got["id"] and isinstance(got["name"], str) and tidy(got["name"])
            for p in got["parts"]:
                assert p["by"] in (them["id"], self.me["id"]) and isinstance(p["id"], str) and isinstance(p["text"], str)
                assert type(p["rev"]) is int and p["rev"] > 0
                assert re.fullmatch(r"20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ", p["when"])
                datetime.datetime.strptime(p["when"], "%Y-%m-%dT%H:%M:%SZ")
        except (AssertionError, KeyError, TypeError, ValueError):
            raise Problem("This note is damaged. Ask for it to be sent again.")
        note = next((n for n in self.notes if n["id"] == got["id"]), None)
        if note and note["with"] != them["id"]:
            raise Problem("This note is damaged. Ask for it to be sent again.")
        if not note:
            note = {"id": got["id"], "with": them["id"], "name": tidy(got["name"]), "parts": [], "draft": "", "sent": True, "new": True}
            self.notes.append(note)
        here = {p["id"]: p for p in note["parts"]}
        fresh = 0
        for p in got["parts"]:
            p = {k: p[k] for k in ("id", "by", "when", "rev", "text")}
            old = here.get(p["id"])
            if not old:
                note["parts"].append(p)
                here[p["id"]] = p
                fresh += bool(p["text"])
            # Only the one who wrote the words can change them.
            elif old["by"] == p["by"] == them["id"] and p["rev"] > old["rev"]:
                old.update(p)
                fresh += 1
        theirs = {p["id"]: p["rev"] for p in got["parts"]}
        if all(theirs.get(p["id"], 0) >= p["rev"] for p in note["parts"]):
            note["sent"] = True         # they have everything that is here
        note["new"] = note["new"] or fresh > 0
        return note, fresh


# -- The email --
def email_words(kind, name):
    """(subject, the words before the locked message). The subject never tells what the note is about."""
    how = ("copy this whole email, open Keeper Keyring, go to Shared Notes and choose Bring in an email.")
    if kind == "hello":
        return ("Share notes with me in Keeper Keyring",
                "%s would like to share notes with you in Keeper Keyring. To connect, %s" % (name, how))
    return "A Keeper Keyring note for you", "%s sent you a locked note. To read it, %s" % (name, how)


def mailto(email, subject, body):
    return "mailto:%s?subject=%s&body=%s" % (urllib.parse.quote(email.strip(), safe="@"), urllib.parse.quote(subject, safe=""),
                                             urllib.parse.quote(body.replace("\n", "\r\n"), safe=""))
