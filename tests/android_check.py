# Keeper Keyring. Copyright (C) 2026 Carol and Josh (jhdrummer3). AGPL-3.0-or-later.
"""Uses the phone app on an emulator that is already running, through the same view of the screen TalkBack has.
Usage: ADB=path/to/adb python3 tests/android_check.py SERIAL APK [FOLDER_FOR_PICTURES]"""
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ADB, SERIAL, APK = os.environ.get("ADB", "adb"), sys.argv[1], sys.argv[2]
PICS = sys.argv[3] if len(sys.argv) > 3 else None
PART = os.environ.get("PART", "")        # "diary" or "passwords": only that part
APP = "com.carolweeks.dailydiary"


def adb(*a, text=True):
    return subprocess.run([ADB, "-s", SERIAL, *a], capture_output=True, text=text, timeout=90).stdout


def nodes():
    for _ in range(5):
        adb("shell", "uiautomator dump /sdcard/w.xml")
        try:
            return [n.attrib for n in ET.fromstring(adb("exec-out", "cat", "/sdcard/w.xml")).iter("node")]
        except ET.ParseError:
            time.sleep(0.5)
    return []


def words(n):
    return " ".join(x for x in (n.get("text"), n.get("content-desc"), n.get("hint")) if x)


def find(pattern, kind="", tries=12):
    for _ in range(tries):
        ns = nodes()
        for n in ns:
            if re.search(pattern, words(n)) and kind in n["class"]:
                return n
        time.sleep(0.7)
    raise SystemExit("FAILED: did not find %r. On the screen: %s" % (pattern, " | ".join(w for w in map(words, ns) if w)))


def settled(n):
    """The same thing again, once it has stopped moving."""
    for _ in range(8):
        time.sleep(0.4)
        now = next((m for m in nodes() if words(m) == words(n) and m["class"] == n["class"]), None)
        if now and now["bounds"] == n["bounds"]:
            return now
        n = now or n
    return n


def tap(n):
    x1, y1, x2, y2 = map(int, re.findall(r"\d+", n["bounds"]))
    adb("shell", "input tap %d %d" % ((x1 + x2) // 2, (y1 + y2) // 2))
    time.sleep(0.8)


def press(pattern):
    for turn in range(8):
        n = next((n for n in nodes() if re.search(pattern, words(n)) and "Button" in n["class"]), None)
        x1, y1, x2, y2 = map(int, re.findall(r"-?\d+", n["bounds"])) if n else (0, 9999, 0, 9999)
        if n and y1 > 80 and y2 - y1 > 60 and x2 > x1:
            return tap(settled(n) if turn else n)       # it may still be moving after a swipe
        # Scrolled out of sight: back up for what is above, down for the rest. Far away both look the same (0,0), so first down and then up.
        up = n and y1 <= 80 and (y2 > y1 or turn > 4)
        adb("shell", "input swipe 1060 %d 1060 %d 300" % ((500, 1000) if up else (1000, 500)))
        time.sleep(0.5)
    raise SystemExit("FAILED: could not reach the button %r. On the screen: %s" % (pattern, " | ".join("%s %s" % (words(m), m["bounds"]) for m in nodes() if words(m))))


def typing(n, text):
    tap(n)
    adb("shell", "input text " + text.replace(" ", "%s"))
    time.sleep(0.5)


def ok(what, good=True):
    if not good:
        raise SystemExit("FAILED: " + what)
    print("ok:", what, flush=True)


def pic(name):
    if PICS:
        open(os.path.join(PICS, name + ".png"), "wb").write(adb("exec-out", "screencap", "-p", text=False))


def start():
    adb("shell", "am start -W -n %s/.MainActivity" % APP)
    time.sleep(1.5)


def boxes():
    return [n for n in nodes() if "EditText" in n["class"]]


# Typing comes from a pretend real keyboard, so none covers the screen; and nothing glides about.
adb("shell", "settings put secure show_ime_with_hard_keyboard 0")
for scale in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
    adb("shell", "settings put global %s 0" % scale)
adb("uninstall", APP)
adb("logcat", "-c")
ok("installs", "Success" in adb("install", "-r", APK))
start()
find("Make your diary")
pic("a1-make")
typing(boxes()[0], "rose")
typing(boxes()[1], "rose")
press("Make my diary")
# The phone asks to allow notifications.
find("^Allow$|Your recovery code")
for _ in range(10):      # a busy phone can miss a tap
    seen = nodes()
    if any("Your recovery code" in words(m) for m in seen):
        break
    n = next((m for m in seen if words(m) == "Allow"), None)
    if n:
        print("tapping Allow at", n["bounds"], flush=True)
        tap(n)
    time.sleep(0.7)
find("Your recovery code")
code = next(words(n) for n in nodes() if re.fullmatch(r"(\d{4} ){4}\d{4}", words(n)))
ok("makes a diary, with a recovery code")
ok("notifications are allowed", "android.permission.POST_NOTIFICATIONS: granted=true" in adb("shell", "dumpsys package " + APP))
press("I have kept it")
find("Friday, January 1, 2027")
find("Famous quote of the day")
ok("opens on the first page with its quote")
if PART != "passwords":
    typing(next(n for n in boxes()), "My first page")
    time.sleep(1.5)
    pic("a2-day")
    press("^Library$")
    find("January 1, 2027: My first page", "Button")
    pic("a3-library")
    ok("the page is in the Library")
    adb("shell", "input keyevent 4")
    find("My first page", "EditText")
    ok("the Back button goes back to the diary")
    press("^Birthdays$")
    press("New birthday")
    typing(boxes()[0], "Joe")
    press("^Add it to my phone")
    time.sleep(2)
    top = adb("shell", "dumpsys activity activities | grep -m1 -i topResumedActivity")
    none = any("No calendar app" in words(n) for n in nodes())
    ok("the calendar opens, or it says there is none (%s)" % ("none here" if none else top.split("/")[0].split()[-1]), none or "calendar" in top.lower())
    if not none:
        adb("shell", "input keyevent 4")
    start()
    press("^Settings$")
    press("Show me the reminder now")
    note = adb("shell", "dumpsys notification --noredact")
    ok("the reminder notification comes", "Don't forget to write in your Diary today!" in note)
    ok("the daily alarm is set", APP + ".RING" in adb("shell", "dumpsys alarm"))
    pic("a4-reminder")
    time.sleep(5)
    # Words typed just before the app goes away are kept, and nothing is readable without the password.
    press("^Diary$")
    typing(boxes()[0], " and more")
    adb("shell", "input keyevent 3")
    time.sleep(2)
    adb("shell", "am force-stop " + APP)
    start()
    find("Your diary is locked")
    ok("locked after closing", not any("first page" in words(n) for n in nodes()))
    typing(boxes()[0], "nope")
    press("Open my diary")
    find("not right")
    ok("a wrong password is refused")
    typing(boxes()[0], "rose")
    press("Open my diary")
    find("My first page and more|and more", "EditText")
    ok("the right password opens it, and the last words were saved")
    # Shared notes. The other person is made here; their email is typed in.
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    import shared_notes as sharing  # noqa: E402
    carol = sharing.Shared({})
    carol.start("Carol")


    def opened_mail():
        top = ""
        for _ in range(10):         # empty while one app goes and the other comes
            time.sleep(2)
            top = adb("shell", "dumpsys activity activities | grep -m1 -i topResumedActivity")
            if top.strip():
                break
        if APP not in top:
            print("the email app:", top.split("/")[0].split()[-1])
            for _ in range(5):          # a slow phone may still be opening the email app
                start()
                if APP in adb("shell", "dumpsys activity activities | grep -m1 -i topResumedActivity"):
                    break
            return True
        return any("No email program could be opened" in words(n) for n in nodes())


    press("^Shared Notes$")
    press("^Bring in an email$")
    n = find("", "EditText")
    tap(n)
    for part in carol.hello().replace("\n", " ").split(" "):
        adb("shell", "input text '%s%%s'" % part)
    press("^Bring it in$")
    find("Connect with Carol")
    press("^Connect$")
    typing(boxes()[0], "Josh")
    press("^Go on$")
    find("Email address of Carol")
    typing(boxes()[0], "carol@example.org")
    press("^Save$")
    ok("connects with a person, and the answer goes to the email app", opened_mail())
    press("^New shared note$")
    find("New shared note with Carol")
    typing(boxes()[0], "Food")
    typing(boxes()[1], "Josh wants milk")
    press("^Send by email$")
    ok("a new note goes to the email app", opened_mail())
    find("Josh wants milk")
    pic("a5-shared")
    adb("shell", "input swipe 1060 1200 1060 400")      # past the message at the bottom
    time.sleep(1)
    press("^Go back$")
    press("^Bring in an email$")
    n = find("", "EditText")
    ok("the phone's own copied email is not taken for an answer", "Paste the whole email here" in " ".join(map(words, nodes())))
    tap(n)
    adb("shell", "input keyevent 279")
    time.sleep(1)
    ok("the locked note was copied", any("KEEPER KEYRING START" in words(n) and "Josh wants" not in words(n) for n in boxes()))
if PART != "diary":
    start()
    press("^Passwords$")
    press("^New password$")
    typing(boxes()[0], "Bank")
    typing(boxes()[1], "carol")
    typing(boxes()[2], "first-pass")
    ok("the password is hidden (TalkBack is told it is a password)", [words(n) for n in nodes() if n["password"] == "true"] == ["first-pass"])
    pic("a6-password")
    press("^Copy password$")
    copied = time.time()
    find("Password copied")
    press("^Save password$")
    find("Saved Bank, carol")
    tap(boxes()[0])                 # the Find field
    adb("shell", "input keyevent 279")
    time.sleep(1)
    ok("the password can be pasted", any("first-pass" in words(n) for n in boxes() if n["password"] != "true"))
    press("^Diary$")
    press("^Passwords$")
    press("^Bank, carol$")
    press("^Make a strong password$")
    tap(find("^A new strong password"))
    ok("touching the message takes it away", not any("A new strong password" in words(n) for n in nodes()))
    press("^Older passwords$")
    find("Older passwords for Bank, carol")
    ok("the earlier password is kept", any("first-pass" in words(n) for n in nodes()))
    press("^Go back$")
    press("^Passwords$")
    time.sleep(max(0, copied + 140 - time.time()))
    tap(boxes()[0])
    adb("shell", "input keyevent 279")
    time.sleep(1)
    ok("taken off the clipboard after two minutes", not any("first-pass" in words(n) for n in boxes() if n["password"] != "true"))
    # A backup copy, and then the app as on a new phone
    press("^Save a backup copy$")
    press("(?i)^save$")
    find("Backup copy saved")
    adb("shell", "pm clear " + APP)
    start()
    press("^I have a backup copy$")
    tap(find("^Keeper-Keyring-backup-.*json"))
    find("Your backup copy is here")
    typing(boxes()[0], "rose")
    press("^Open my diary$")
    press("^Passwords$")
    find("^Bank, carol$", "Button")
    ok("a backup copy is saved, and brings the passwords back")
log = adb("logcat", "-d")
bad = [l for l in log.splitlines() if ("Process: " + APP in l) or ("chromium" in l and "Uncaught" in l)]
ok("no crashes " + " ".join(bad), not bad)
print("ANDROID TEST PASSED")
