#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Keeper Keyring. Copyright (C) 2026 Carol and Josh (jhdrummer3).
"""Keeper Keyring: a locked diary for four years, for blind and sighted people.

  daily-diary            open the diary
  daily-diary --remind   the daily reminder, if today's page is empty (the timer runs this)
  daily-diary --remind-now   the reminder, whatever is written
  daily-diary --help     show this help
"""
import datetime
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import diary_core as core  # noqa: E402
import shared_notes as sharing  # noqa: E402

import gi  # noqa: E402
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, PangoCairo  # noqa: E402

APP_NAME = "Keeper Keyring"
WELCOME = "Welcome! I'm your Keeper of Secrets, ideas and anything else you need kept."
REMINDER = "Don't forget to write in your Diary today!"

HELP = """Keeper Keyring help

Your diary has one page for every day, for four years: January 1, 2027 to December 31, 2030. At the top of every page are the date and a famous quote of the day. Everything is saved by itself as you write.

The tabs
Alt 1: Diary
Alt 2: Notes
Alt 3: Contacts
Alt 4: Birthdays
Alt 5: Settings
Alt 6: Library
Alt 7: Reading Log
Alt 8: Shared Notes
Alt 9: Passwords

Keys in the diary
Alt Page Down: next day
Alt Page Up: previous day
Control T: today
Control G: go to a date
Control F: find words in the pages you have written. In the Passwords tab, find a password
F2: hear the date, the quote and any birthdays

Keys everywhere
Control S: save now
Control L: lock the diary
F1: this help
Control Q: close
Tab and Shift Tab move between the parts of a page.

The Library
Every page you write on goes into the Library by itself. There is a shelf for each month. Choose a shelf, or type words to find. Use the arrow keys in the list of pages, and Tab to read the whole page. Press Enter on a page to open it and write more. If you empty a page, it leaves the Library.

The Reading Log
List the books you read here: the title, the author, when you started, when you finished, and what you thought. Books you are reading now come first, then books you have not started, then finished books, newest first.

Shared Notes
Here you and another person can send notes back and forth, and add to each other's notes. The notes travel by email, and they are locked, so only the two of you can read them. Nothing else in your diary is ever shared.
First connect, once for each person. Choose Connect with a person, and send the email that opens. The other person copies that email, chooses Bring in an email in their Keeper Keyring, and sends you an email back. Copy that one, and choose Bring in an email. Now you are connected.
To write to them, choose New shared note. To share a note you already have, choose it in the Notes tab, then choose Share this note. That sends a copy, and your own note stays as it is.
When a note comes to you by email, copy the whole email, and choose Bring in an email. Read the note, type under Add to the note, and choose Send by email. Each part says who wrote it and when. If you both add at the same time, both parts are kept.
Send by email opens your email program with the locked note in it, and you send it from there. The locked note is also copied, so you can paste it into an email yourself if no email program opens.
You can change or take away your own words with Change my words, but not the other person's. They see the change when they bring in your next email.
A diary on your phone and a diary on your computer count as two people. You can connect them with each other too.
Under People, each person has a check number. If you call each other and the numbers are the same, nobody changed the emails on the way.

Passwords
Keep your passwords for everything here. For each one, write what it is for, your user name or email, the password, the website, and any notes. They are locked in the diary file with everything else, and they are never sent anywhere.
The password is hidden. Choose Show the password to see it, or to read it letter by letter with a screen reader. It hides again when you go to another one.
Copy password copies it, so you can paste it where you sign in. After two minutes, or when you close Keeper Keyring, it is taken off the clipboard again. If your computer has a program that remembers everything you copy, that program may still keep it.
Make a strong password puts a new one in the password field. Save it here, and change it on the website too.
When you change a password, the earlier one is kept. Older passwords shows up to ten of them.
To find one, type part of its name under Find, and press Enter.
Anyone who knows your diary password or your recovery code can read all of these, so choose a long diary password. Twelve or more letters and numbers is good. If yours is short, this tab tells you, and Change my diary password is right here.
Save a backup copy puts a locked copy of your whole diary where you choose, such as a USB stick. If the computer breaks, these passwords are not lost. Make a new copy now and then. To use it on a new computer, choose I have a backup copy on the first page, and type the password the diary had when you made the copy.

Your password
Your diary is locked with your password. The words are scrambled on this computer, so nobody can read them without it. If you forget the password, choose I forgot my password, and type your recovery code. Without the password or the code, nobody can open the diary, not even the people who made it. Keep the code in a safe place.
The diary also locks by itself when you have not used it for a while. You can change this in Settings.

The daily reminder
Once a day a message goes across the top of the screen, with a chime, and it is spoken. It starts on January 1, 2027. It does not come if you have already written that day. Click it to make it go away. You choose the time in Settings.

Birthdays
A birthday shows at the top of its diary page. It also goes into Talking Calendar, which reminds you the day before, on the day, or both. Talking Calendar has no diary password, so the names and dates of these birthdays can be read there. If Talking Calendar is open, close it, and the birthday goes in then.

Where it is kept
Your diary is the file diary.json in the folder .local/share/DailyDiary in your home folder. Copy that file to keep a backup. The copy is locked too.

Copyright 2026 Carol and Josh (jhdrummer3). Free software, AGPL 3.0 or later.
"""


# ---- Speech and sound ----

def screen_reader_say(text, done=None):
    """Asks the running screen reader (Linda or Orca) to say this.
    done(True or False) tells whether a screen reader took it."""
    def answered(bus, result):
        try:
            ok = bus.call_finish(result).unpack()[0]
        except GLib.Error:
            ok = False
        if done:
            done(bool(ok))
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        bus.call("org.gnome.Orca1.Service", "/org/gnome/Orca1/Service", "org.gnome.Orca1.Service",
                 "PresentMessage", GLib.Variant("(s)", (text,)), None,
                 Gio.DBusCallFlags.NO_AUTO_START, 3000, None, answered)
    except GLib.Error:
        if done:
            GLib.idle_add(lambda: done(False) and False)


def play(name, done=None):
    """Plays a sound; done() is called once, when it ends or cannot play."""
    path = os.path.join(core.SHARE, "sounds", name + ".wav")
    finished = []

    def finish(*_):
        if not finished:
            finished.append(True)
            if done:
                done()
        return False

    for player in ("paplay", "pw-play", "aplay"):
        if GLib.find_program_in_path(player):
            try:
                p = Gio.Subprocess.new([player, path], Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE)
                p.wait_async(None, finish)
                GLib.timeout_add(15000, finish)     # longer than the longest sound
                return
            except GLib.Error:
                continue
    GLib.idle_add(finish)


def name_it(widget, name, description=""):
    a = widget.get_accessible()
    a.set_name(name)
    if description:
        a.set_description(description)
    return widget


# ---- The reminder that goes across the screen ----

class Banner(Gtk.Window):
    """Big words that travel across the top of the screen, twice.
    It never takes the keyboard, so typing in another program goes on."""
    HEIGHT = 96
    SECONDS = 14

    def __init__(self):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.set_title("Keeper Keyring reminder")
        self.set_accept_focus(False)
        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        area = monitor.get_geometry()
        self.wide = area.width
        self.move(area.x, area.y)
        self.set_size_request(area.width, self.HEIGHT)
        self.moving = Gtk.Settings.get_default().get_property("gtk-enable-animations")
        self.start = None
        paper = Gtk.DrawingArea()
        paper.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        paper.connect("draw", self.draw)
        paper.connect("button-press-event", lambda *_: Gtk.main_quit())
        name_it(paper, REMINDER)
        self.add(paper)
        paper.add_tick_callback(self.tick)
        self.show_all()

    def tick(self, paper, clock):
        now = clock.get_frame_time() / 1e6
        if self.start is None:
            self.start = now
        self.part = (now - self.start) / self.SECONDS
        if self.part >= 2:
            Gtk.main_quit()
            return False
        paper.queue_draw()
        return True

    part = 0.0

    def draw(self, paper, cr):
        cr.set_source_rgb(0.2, 0.05, 0.35)
        cr.paint()
        cr.set_source_rgb(1, 0.85, 0.3)
        cr.rectangle(0, self.HEIGHT - 6, self.wide, 6)
        cr.fill()
        layout = paper.create_pango_layout(REMINDER)
        layout.set_font_description(Pango.FontDescription("Sans Bold 34"))
        w, h = layout.get_pixel_size()
        x = self.wide - (self.part % 1) * (self.wide + w) if self.moving else (self.wide - w) / 2
        cr.set_source_rgb(1, 1, 1)
        cr.move_to(x, (self.HEIGHT - 6 - h) / 2)
        PangoCairo.show_layout(cr, layout)
        return True


def remind(always=False):
    core.tc_run_queue()
    today = datetime.date.today()
    if not always and (today < core.FIRST_DAY or core.load_settings()["last_written"] == today.isoformat()):
        return 0

    def spoken(by_screen_reader):
        if not by_screen_reader and GLib.find_program_in_path("spd-say"):
            subprocess.Popen(["spd-say", "--application-name", APP_NAME, REMINDER],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    play("reminder", lambda: screen_reader_say(REMINDER, spoken))
    if not Gtk.init_check(None)[0]:
        GLib.timeout_add(6000, Gtk.main_quit)       # no screen: only the words
        Gtk.main()
        return 0
    banner = Banner()  # noqa: F841 (kept alive while it moves)
    Gtk.main()
    return 0


# ---- Small helpers for the window ----

def button(label, action):
    b = Gtk.Button.new_with_mnemonic(label)
    b.connect("clicked", lambda *_: action())
    return b


def row_of(*widgets):
    box = Gtk.Box(spacing=8)
    for w in widgets:
        box.pack_start(w, False, False, 0)
    return box


def combo(choices, active=0):
    c = Gtk.ComboBoxText()
    for text in choices:
        c.append_text(text)
    c.set_active(active)
    return c


def text_area(name):
    view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False,
                        left_margin=10, right_margin=10, top_margin=8, bottom_margin=8)
    name_it(view, name)
    scroll = Gtk.ScrolledWindow(vexpand=True, hexpand=True, shadow_type=Gtk.ShadowType.IN)
    scroll.add(view)
    return view, scroll


def get_text(view):
    b = view.get_buffer()
    return b.get_text(b.get_start_iter(), b.get_end_iter(), True)


def readable(label_class=None):
    """A line of words that Tab stops at, so a screen reader can read it."""
    label = Gtk.Label(xalign=0, wrap=True, selectable=True)
    if label_class:
        label.get_style_context().add_class(label_class)
    return label


def field(grid, line, label, widget):
    l = Gtk.Label.new_with_mnemonic(label)
    l.set_xalign(0)
    if isinstance(widget, Gtk.ScrolledWindow):
        l.set_valign(Gtk.Align.START)
        l.set_mnemonic_widget(widget.get_child())
    else:
        l.set_mnemonic_widget(widget)
        widget.set_hexpand(True)
    grid.attach(l, 0, line, 1, 1)
    grid.attach(widget, 1, line, 1, 1)


class DayPicker:
    """Month, day and (if wanted) year lists. The days follow the month."""

    def __init__(self, years=None):
        self.years = years
        self.month = combo(core.MONTHS)
        self.day = combo([str(i) for i in range(1, 32)])
        self.year = combo([str(y) for y in years]) if years else None
        self.month.connect("changed", self.fix_days)
        if self.year:
            self.year.connect("changed", self.fix_days)

    def fix_days(self, *_):
        year = self.years[max(0, self.year.get_active())] if self.year else 2024
        n = core.days_in_month(max(0, self.month.get_active()) + 1, year)
        have = len(self.day.get_model())
        chosen = self.day.get_active()
        if have != n:
            for i in range(have, n, -1):
                self.day.remove(i - 1)
            for i in range(have + 1, n + 1):
                self.day.append_text(str(i))
            self.day.set_active(min(chosen, n - 1))

    def set(self, month, day, year=None):
        if self.year:
            self.year.set_active(self.years.index(year))
        self.month.set_active(month - 1)
        self.day.set_active(day - 1)

    def get(self):
        return self.month.get_active() + 1, self.day.get_active() + 1


# ---- Notes, contacts and birthdays share this page ----

class RecordPage(Gtk.Box):
    """A list on the left and the chosen one on the right."""
    kind = one = key = ""

    def __init__(self, win):
        super().__init__(spacing=12, border_width=12)
        self.win = win
        self.current = None         # the record being shown, or None for a new one
        self.filling = False
        self.list = name_it(Gtk.ListBox(activate_on_single_click=False), self.kind)
        self.list.connect("row-selected", self.on_select)
        self.list.connect("row-activated", lambda *_: self.first.grab_focus())
        self.list.set_placeholder(self.placeholder())
        scroll = Gtk.ScrolledWindow(width_request=260, vexpand=True, shadow_type=Gtk.ShadowType.IN)
        scroll.add(self.list)
        self.pack_start(self.beside(scroll), False, False, 0)
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.grid = Gtk.Grid(row_spacing=8, column_spacing=10)
        self.build()
        right.pack_start(self.grid, True, True, 0)
        self.buttons = row_of(button("Ne_w " + self.one, self.new), button("_Save " + self.one, self.save),
                              button("_Delete " + self.one, self.delete))
        right.pack_start(self.buttons, False, False, 0)
        self.pack_start(right, True, True, 0)

    def placeholder(self):
        l = Gtk.Label(label="No %s yet" % self.key, margin=12)
        l.show()
        return l

    def beside(self, scroll):
        """What stands on the left: the list, and anything that belongs with it."""
        return scroll

    def wanted(self, r):
        """False for records that are not in the list now."""
        return True

    @property
    def records(self):
        return self.win.diary.data[self.key]

    def order(self, r):
        return r["name"].lower()

    def load(self):
        """After unlocking."""
        self.current = None
        self.fill_list()
        self.clear()

    def forget(self):
        self.filling = True
        for r in self.list.get_children():
            self.list.remove(r)
        self.filling = False
        self.current = None
        self.clear()

    def fill_list(self):
        self.filling = True
        for r in self.list.get_children():
            self.list.remove(r)
        for rec in sorted(filter(self.wanted, self.records), key=self.order):
            row = Gtk.ListBoxRow()
            row.add(Gtk.Label(label=self.title(rec), xalign=0, margin=8, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, max_width_chars=28))
            row.rec = rec
            name_it(row, self.title(rec))
            self.list.add(row)
            if rec is self.current:
                self.list.select_row(row)
        self.list.show_all()
        self.filling = False

    def title(self, r):
        return r["name"]

    def on_select(self, _list, row):
        if self.filling or row is None or row.rec is self.current:
            return
        changed = self.commit()
        self.current = row.rec
        self.show_record(row.rec)
        if changed:
            GLib.idle_add(self.fill_again)

    def fill_again(self):
        """Make the list again, and stay on the chosen one."""
        if self.win.diary.data is not None:
            self.fill_list()
            chosen = self.list.get_selected_row()
            if chosen:
                chosen.grab_focus()
        return False

    def new(self):
        self.commit()
        self.current = None
        self.fill_list()
        self.clear()
        self.first.grab_focus()
        self.win.say("New %s." % self.one)

    def commit(self):
        """Keeps what is in the fields. True when something changed."""
        rec = self.read()
        if rec is None or rec == self.current:
            return False
        old = dict(self.current) if self.current else None
        if self.current is None:
            self.records.append(rec)
            self.current = rec
        else:
            self.current.clear()
            self.current.update(rec)
        self.win.save()
        self.changed(old, self.current)
        return True

    def changed(self, old, new):
        pass

    def save(self):
        if self.read() is None:
            self.win.say(self.need)
            self.first.grab_focus()
            return
        extra = ""
        if self.commit():
            self.fill_list()
            extra = self.after_save()
        self.win.say("Saved %s.%s" % (self.title(self.current), extra))

    def after_save(self):
        return ""

    def delete(self):
        if self.current is None:
            self.clear()
            self.win.say("Nothing is chosen to delete.")
            return
        title = self.title(self.current)
        if not self.win.ask("Delete %s?" % title, "_Delete it", "_Keep it"):
            return
        old = self.current
        self.records[:] = [r for r in self.records if r is not old]
        self.current = None
        self.win.save()
        self.changed(old, None)
        self.fill_list()
        self.clear()
        self.first.grab_focus()
        self.win.say("Deleted %s." % title)


class NotesPage(RecordPage):
    kind, one, key, need = "Notes", "note", "notes", "Write something first."

    def build(self):
        self.first = Gtk.Entry()
        self.view, scroll = text_area("Note")
        field(self.grid, 0, "Na_me of the note", self.first)
        field(self.grid, 1, "No_te", scroll)
        self.grid.attach(row_of(button("S_hare this note", self.share)), 1, 2, 1, 1)

    def share(self):
        self.commit()
        self.fill_list()
        if self.current is None or not self.current["text"].strip():
            self.win.say("Choose or write a note first.")
            return
        self.win.shared.share(self.current["name"], self.current["text"])

    def clear(self):
        self.first.set_text("")
        self.view.get_buffer().set_text("")

    def show_record(self, r):
        self.first.set_text(r["name"])
        self.view.get_buffer().set_text(r["text"])

    def read(self):
        text = get_text(self.view)
        name = self.first.get_text().strip() or (text.strip().split("\n")[0][:40])
        return {"name": name, "text": text} if name else None


class ContactsPage(RecordPage):
    kind, one, key, need = "Contacts", "contact", "contacts", "Type a name first."
    keys = (("phone", "_Phone"), ("email", "_Email"), ("address", "Add_ress"))

    def build(self):
        self.first = Gtk.Entry()
        field(self.grid, 0, "Na_me", self.first)
        self.entries = {}
        for i, (key, label) in enumerate(self.keys):
            self.entries[key] = Gtk.Entry()
            field(self.grid, i + 1, label, self.entries[key])
        self.view, scroll = text_area("Notes about this person")
        field(self.grid, 4, "No_tes about this person", scroll)

    def clear(self):
        for e in (self.first, *self.entries.values()):
            e.set_text("")
        self.view.get_buffer().set_text("")

    def show_record(self, r):
        self.first.set_text(r["name"])
        for key, e in self.entries.items():
            e.set_text(r[key])
        self.view.get_buffer().set_text(r["about"])

    def read(self):
        r = {"name": self.first.get_text().strip(), "about": get_text(self.view)}
        r.update({k: e.get_text().strip() for k, e in self.entries.items()})
        return r if r["name"] else None


class BirthdaysPage(RecordPage):
    kind, one, key, need = "Birthdays", "birthday", "birthdays", "Type a name first."
    warns = ("both", "day", "before")

    def build(self):
        self.first = Gtk.Entry()
        self.when = DayPicker()
        self.born = Gtk.Entry(placeholder_text="You can leave this empty", max_length=4)
        self.link = Gtk.CheckButton.new_with_mnemonic("Remind me in Talkin_g Calendar")
        self.warn = combo(("The day before and on the day", "Only on the day", "Only the day before"))
        field(self.grid, 0, "Na_me", self.first)
        field(self.grid, 1, "M_onth", self.when.month)
        field(self.grid, 2, "Da_y", self.when.day)
        field(self.grid, 3, "Year _born, if you know it", self.born)
        self.grid.attach(self.link, 1, 4, 1, 1)
        field(self.grid, 5, "_Remind me", self.warn)
        self.link.connect("toggled", lambda c: self.warn.set_sensitive(c.get_active()))
        self.grid.attach(row_of(button("Open Talking _Calendar", self.open_calendar),
                                button("Send _all birthdays to Talking Calendar", self.send_all)), 0, 6, 2, 1)

    def title(self, r):
        return "%s, %s %d" % (r["name"], core.MONTHS[r["month"] - 1], r["day"])

    def order(self, r):
        return (r["month"], r["day"], r["name"].lower())

    def clear(self):
        today = datetime.date.today()
        self.first.set_text("")
        self.when.set(today.month, today.day)
        self.born.set_text("")
        self.link.set_active(True)
        self.warn.set_active(0)

    def show_record(self, r):
        self.first.set_text(r["name"])
        self.when.set(r["month"], r["day"])
        self.born.set_text(str(r["year"] or ""))
        self.link.set_active(r["link"])
        self.warn.set_active(self.warns.index(r["warn"]))

    def read(self):
        name = " ".join(self.first.get_text().split())
        if not name:
            return None
        month, day = self.when.get()
        born = self.born.get_text().strip()
        year = int(born) if born.isdecimal() and 1850 <= int(born) <= datetime.date.today().year else 0
        return {"name": name, "month": month, "day": day, "year": year,
                "link": self.link.get_active(), "warn": self.warns[self.warn.get_active()]}

    def changed(self, old, new):
        person = core.tc_person(self.win.settings)
        a = core.tc_entry(old, person) if old and old["link"] else None
        b = core.tc_entry(new, person) if new and new["link"] else None
        if a != b:
            try:
                core.tc_change(a, b)
            except OSError as e:
                self.win.message("The birthday is in your diary, but Talking Calendar could not be changed: %s" % e)
        self.win.show_day_facts()

    def after_save(self):
        extra = ""
        born = self.born.get_text().strip()
        if born and not self.current["year"]:
            extra = " The year was not understood, so it was left out."
            self.born.set_text("")
        if self.current["link"]:
            if os.path.exists(core.tc_queue_path()):
                extra += " Talking Calendar is open, so it gets the birthday after you close it."
            else:
                extra += " Talking Calendar will remind you."
        return extra

    def send_all(self):
        self.commit()
        self.fill_list()
        person = core.tc_person(self.win.settings)
        linked = [r for r in self.records if r["link"]]
        done = True
        for r in linked:
            done = core.tc_change(None, core.tc_entry(r, person))
        count = "%d birthday%s" % (len(linked), "" if len(linked) == 1 else "s")
        self.win.say(count + (" sent to Talking Calendar." if done else " will go in after you close Talking Calendar."))

    def open_calendar(self):
        home = os.path.expanduser("~")
        for p in (home + "/.local/share/talking-calendar/app/bin/talking-calendar",
                  home + "/.nix-profile/bin/talking-calendar", GLib.find_program_in_path("talking-calendar")):
            if p and os.path.exists(p):
                self.commit()
                subprocess.Popen([p], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.win.say("Opening Talking Calendar.")
                return
        self.win.message("Talking Calendar is not on this computer yet. Your birthdays are ready for it, "
                         "and it will find them when you open it the first time.")


class BooksPage(RecordPage):
    """The reading log: which books, and when they were read."""
    kind, one, key, need = "Reading Log", "book", "books", "Type the title of the book first."
    years = list(range(2000, 2061))

    def build(self):
        self.first = Gtk.Entry()
        self.author = Gtk.Entry()
        field(self.grid, 0, "_Title", self.first)
        field(self.grid, 1, "_Author", self.author)
        self.started = self.build_date(2, "I have sta_rted this book", "Started")
        self.finished = self.build_date(4, "I have _finished this book", "Finished")
        self.view, scroll = text_area("What I thought of it")
        field(self.grid, 6, "What I thou_ght of it", scroll)

    def build_date(self, line, question, word):
        check = Gtk.CheckButton.new_with_mnemonic(question)
        pick = DayPicker(self.years)
        row = Gtk.Box(spacing=8)
        for part, choices in (("month", pick.month), ("day", pick.day), ("year", pick.year)):
            label = Gtk.Label(label="%s %s" % (word, part))
            label.set_mnemonic_widget(choices)
            row.pack_start(label, False, False, 0)
            row.pack_start(choices, False, False, 0)
        row.set_sensitive(False)
        check.connect("toggled", lambda c: row.set_sensitive(c.get_active()))
        self.grid.attach(check, 1, line, 1, 1)
        self.grid.attach(row, 1, line + 1, 1, 1)
        return check, pick

    @staticmethod
    def date_words(day):
        d = datetime.date.fromisoformat(day)
        return "%s %d, %d" % (core.MONTHS[d.month - 1], d.day, d.year)

    def title(self, r):
        by = " by " + r["author"] if r["author"] else ""
        if r["finished"]:
            when = "finished " + self.date_words(r["finished"])
        elif r["started"]:
            when = "reading since " + self.date_words(r["started"])
        else:
            when = "not started"
        return "%s%s, %s" % (r["name"], by, when)

    def order(self, r):
        """Books being read, then not started, then finished ones, newest first."""
        day = r["finished"] or r["started"]
        group = 2 if r["finished"] else 0 if r["started"] else 1
        return (group, -datetime.date.fromisoformat(day).toordinal() if day else 0, r["name"].lower())

    def clear(self):
        self.first.set_text("")
        self.author.set_text("")
        self.view.get_buffer().set_text("")
        for part in (self.started, self.finished):
            self.set_date(part, "")

    def set_date(self, part, day):
        check, pick = part
        d = datetime.date.fromisoformat(day) if day else datetime.date.today()
        pick.set(d.month, d.day, max(self.years[0], min(self.years[-1], d.year)))
        check.set_active(bool(day))

    @staticmethod
    def get_date(part):
        check, pick = part
        month, day = pick.get()
        return datetime.date(pick.years[pick.year.get_active()], month, day).isoformat() if check.get_active() else ""

    def show_record(self, r):
        self.first.set_text(r["name"])
        self.author.set_text(r["author"])
        self.view.get_buffer().set_text(r["about"])
        self.set_date(self.started, r["started"])
        self.set_date(self.finished, r["finished"])

    def read(self):
        name = " ".join(self.first.get_text().split())
        return {"name": name, "author": " ".join(self.author.get_text().split()), "about": get_text(self.view),
                "started": self.get_date(self.started), "finished": self.get_date(self.finished)} if name else None

    def after_save(self):
        b = self.current
        if b["started"] and b["finished"] and b["finished"] < b["started"]:
            return " Please check the dates: it is finished before it is started."
        if b["finished"]:
            year = int(b["finished"][:4])
            n = self.win.diary.books_finished_in(year)
            return " That is %d book%s finished in %d." % (n, "" if n == 1 else "s", year)
        return ""


class PasswordsPage(RecordPage):
    """Passwords for everything. They are hidden until asked for, and never spoken or put in the status line."""
    kind, one, key, need = "Passwords", "password", "passwords", "Type what it is for first."
    COPIED_SECONDS = int(os.environ.get("DAILY_DIARY_COPIED_SECONDS") or 120)     # only the tests change this
    copied = None           # the password on the clipboard, and the timer that takes it off
    timer = 0

    def beside(self, scroll):
        self.words = Gtk.Entry()
        label = Gtk.Label.new_with_mnemonic("_Find")
        label.set_mnemonic_widget(self.words)
        self.words.connect("changed", lambda *_: self.win.diary.data is not None and self.fill_list())
        self.words.connect("activate", lambda *_: self.go_to_list())
        line = Gtk.Box(spacing=8)
        line.pack_start(label, False, False, 0)
        line.pack_start(self.words, True, True, 0)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.pack_start(line, False, False, 0)
        box.pack_start(scroll, True, True, 0)
        return box

    def placeholder(self):
        l = Gtk.Label(label="No passwords here", margin=12)
        l.show()
        return l

    def build(self):
        self.first, self.user, self.site = Gtk.Entry(), Gtk.Entry(), Gtk.Entry()
        self.secret = Gtk.Entry(visibility=False, input_purpose=Gtk.InputPurpose.PASSWORD)
        self.see = Gtk.CheckButton.new_with_mnemonic("S_how the password")
        self.see.connect("toggled", lambda c: self.secret.set_visibility(c.get_active()))
        field(self.grid, 0, "Wh_at it is for", self.first)
        field(self.grid, 1, "_User name or email", self.user)
        field(self.grid, 2, "_Password", self.secret)
        self.grid.attach(self.see, 1, 3, 1, 1)
        self.grid.attach(row_of(button("_Copy password", lambda: self.copy(self.secret.get_text())),
                                button("Copy use_r name", self.copy_user)), 1, 4, 1, 1)
        self.grid.attach(row_of(button("_Make a strong password", self.make),
                                button("_Older passwords", self.older)), 1, 5, 1, 1)
        field(self.grid, 6, "We_bsite", self.site)
        self.view, scroll = text_area("Notes about this password")
        field(self.grid, 7, "No_tes", scroll)
        self.grid.attach(row_of(button("Chan_ge my diary password", lambda: self.win.change_password()),
                                button("Sa_ve a backup copy", lambda: self.win.backup())), 1, 8, 1, 1)

    def title(self, r):
        return r["name"] + (", " + r["user"] if r["user"] else "")

    def order(self, r):
        return (r["name"].lower(), r["user"].lower())

    def wanted(self, r):
        hay = " ".join((r["name"], r["user"], r["site"], r["about"])).lower()
        return all(w in hay for w in self.words.get_text().lower().split())

    def clear(self):
        self.see.set_active(False)
        for e in (self.first, self.user, self.secret, self.site):
            e.set_text("")
        self.view.get_buffer().set_text("")

    def show_record(self, r):
        self.see.set_active(False)
        self.first.set_text(r["name"])
        self.user.set_text(r["user"])
        self.secret.set_text(r["password"])
        self.site.set_text(r["site"])
        self.view.get_buffer().set_text(r["about"])

    def read(self):
        name = " ".join(self.first.get_text().split())
        secret = self.secret.get_text()
        return {"name": name, "user": self.user.get_text().strip(), "password": secret, "site": self.site.get_text().strip(),
                "about": get_text(self.view), "old": core.older_passwords(self.current, secret)} if name else None

    def forget(self):
        self.words.set_text("")
        super().forget()

    def new(self):
        self.words.set_text("")
        super().new()

    def enter(self):
        """Where the keyboard goes when the tab opens."""
        n = len(self.records)
        (self.words if n else self.first).grab_focus()
        words = "%d password%s. Type to find one, then press Enter." % (n, "" if n == 1 else "s") if n else \
            "No passwords yet. Type what the first one is for."
        if self.win.diary.short:
            words += " Your diary password is short. To keep these safe, choose Change my diary password, and use %d or more letters and numbers." % core.SAFE_LENGTH
        return words

    def find(self):
        self.words.grab_focus()
        self.win.say("Type to find a password, then press Enter.")

    def go_to_list(self):
        rows = self.list.get_children()
        self.win.say("%d password%s found." % (len(rows), "" if len(rows) == 1 else "s"))
        if rows:
            self.list.select_row(rows[0])
            rows[0].grab_focus()

    def make(self):
        had = self.secret.get_text()
        self.secret.set_text(core.strong_password())
        self.win.say("A new strong password is in the password field. Save it here, and change it on the website too."
                     + (" The earlier one will be in Older passwords." if had and self.current else ""))

    def copy_user(self):
        user = self.user.get_text().strip()
        if user:
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(user, -1)
        self.win.say("User name copied." if user else "There is no user name to copy.")

    def copy(self, secret):
        if not secret:
            self.win.say("There is no password to copy.")
            return
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(secret, -1)
        if self.timer:
            GLib.source_remove(self.timer)
        self.copied = secret
        self.timer = GLib.timeout_add_seconds(self.COPIED_SECONDS, self.uncopy)
        self.win.say("Password copied. You can paste it for two minutes.")

    def uncopy(self):
        """Takes the password off the clipboard, unless something else was copied since."""
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        secret, self.copied = self.copied, None
        clip = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        if secret and clip.wait_for_text() == secret:
            clip.set_text("", -1)
        return False

    def older(self):
        old = core.older_passwords(self.current, self.secret.get_text())
        if not old:
            self.win.say("There are no older passwords for this one.")
            return
        d = self.win.dialog(title="Older passwords", modal=True)
        d.add_button("C_lose", Gtk.ResponseType.CLOSE)
        which = combo(["Used until " + BooksPage.date_words(o["until"]) + (", number %d" % (i + 1) if len(old) > 1 else "")
                       for i, o in enumerate(old)])
        shown = Gtk.Entry(text=old[0]["password"], editable=False, width_chars=30)
        which.connect("changed", lambda c: shown.set_text(old[c.get_active()]["password"]))
        grid = Gtk.Grid(row_spacing=8, column_spacing=10, border_width=16)
        field(grid, 0, "_Which one, newest first", which)
        field(grid, 1, "_Password", shown)
        grid.attach(button("_Copy password", lambda: self.copy(shown.get_text())), 1, 2, 1, 1)
        d.get_content_area().add(grid)
        d.show_all()
        which.grab_focus()
        d.run()
        d.destroy()


class LibraryPage(Gtk.Box):
    """Every page with writing on it comes here by itself, on a shelf for its month."""

    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8, border_width=12)
        self.win = win
        self.filling = False
        self.months = [None]
        self.shelf = combo(["All pages"])
        self.words = Gtk.Entry()
        grid = Gtk.Grid(row_spacing=8, column_spacing=10)
        field(grid, 0, "_Shelf", self.shelf)
        field(grid, 1, "_Find pages with these words", self.words)
        self.list = name_it(Gtk.ListBox(activate_on_single_click=False), "Pages, newest first")
        empty = Gtk.Label(label="No pages here yet. When you write on a diary page, it comes here by itself.", margin=12, wrap=True)
        empty.show()
        self.list.set_placeholder(empty)
        shelf_scroll = Gtk.ScrolledWindow(vexpand=True, shadow_type=Gtk.ShadowType.IN)
        shelf_scroll.add(self.list)
        self.view, page_scroll = text_area("The chosen page")
        self.view.set_editable(False)
        self.pack_start(grid, False, False, 0)
        self.pack_start(shelf_scroll, True, True, 0)
        self.pack_start(page_scroll, True, True, 0)
        self.pack_start(row_of(button("_Open this page to write", self.open_page)), False, False, 0)
        self.shelf.connect("changed", self.fill)
        self.words.connect("changed", self.fill)
        self.words.connect("activate", lambda *_: self.go_to_list())
        self.list.connect("row-selected", self.on_select)
        self.list.connect("row-activated", lambda *_: self.open_page())

    def load(self):
        """The shelves and pages as they are now."""
        chosen = self.months[max(0, self.shelf.get_active())]
        pages = self.win.diary.find()
        self.months = [None]
        for d, _text in pages:
            if (d.year, d.month) not in self.months:
                self.months.append((d.year, d.month))
        self.filling = True
        self.shelf.remove_all()
        for m in self.months:
            n = sum(1 for d, _t in pages if m in (None, (d.year, d.month)))
            name = "%s %d" % (core.MONTHS[m[1] - 1], m[0]) if m else "All pages"
            self.shelf.append_text("%s, %d page%s" % (name, n, "" if n == 1 else "s"))
        self.shelf.set_active(self.months.index(chosen) if chosen in self.months else 0)
        self.filling = False
        self.fill()

    def forget(self):
        self.filling = True
        self.empty_list()
        self.months = [None]
        self.shelf.remove_all()
        self.words.set_text("")
        self.view.get_buffer().set_text("")
        self.filling = False

    def empty_list(self):
        for r in self.list.get_children():
            self.list.remove(r)

    def fill(self, *_):
        if self.filling or self.win.diary.data is None:
            return
        month = self.months[max(0, self.shelf.get_active())]
        old = self.list.get_selected_row()
        day = old.day if old else None
        self.filling = True
        self.empty_list()
        keep = None
        for d, text in self.win.diary.find(self.words.get_text()):
            if month and month != (d.year, d.month):
                continue
            line = "%s: %s" % (core.long_date(d), " ".join(text.split())[:90])
            row = Gtk.ListBoxRow()
            row.add(Gtk.Label(label=line, xalign=0, margin=8, ellipsize=Pango.EllipsizeMode.END))
            row.day = d
            self.list.add(name_it(row, line))
            if d == day:
                keep = row
        self.list.show_all()
        rows = self.list.get_children()
        if rows:
            self.list.select_row(keep or rows[0])
        self.filling = False
        self.on_select()

    def on_select(self, *_):
        if self.filling:
            return
        row = self.list.get_selected_row()
        text = ""
        if row:
            words, who = core.quote_for(row.day)
            text = "%s\n\u201c%s\u201d  %s\n\n%s" % (core.long_date(row.day), words, who, self.win.diary.page(row.day))
        b = self.view.get_buffer()
        b.set_text(text)
        b.place_cursor(b.get_start_iter())

    def go_to_list(self):
        rows = self.list.get_children()
        self.win.say("%d page%s found." % (len(rows), "" if len(rows) == 1 else "s"))
        if rows:
            self.list.select_row(rows[0])
            rows[0].grab_focus()

    def enter(self):
        """Where the keyboard goes when the tab opens."""
        row = self.list.get_selected_row()
        (row or self.words).grab_focus()
        n = len(self.win.diary.data["pages"])
        return "%d page%s." % (n, "" if n == 1 else "s") if n else \
            "No pages here yet. When you write on a diary page, it comes here by itself."

    def open_page(self):
        row = self.list.get_selected_row()
        if row:
            self.win.open_day(row.day)
        else:
            self.win.say("No page is chosen.")


class SharedPage(Gtk.Box):
    """Notes that two people write together. They travel by email, locked (shared_notes.py)."""
    MAX_LINK = 30000        # a longer note is pasted into the email instead

    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8, border_width=12)
        self.win = win
        self.notes = None       # sharing.Shared, while the diary is open
        self.current = None
        self.filling = False
        self.new_button = button("Ne_w shared note", self.new)
        self.pack_start(row_of(self.new_button, button("_Bring in an email", self.bring_in),
                               button("_Connect with a person", self.connect_person), button("_People", self.show_people)), False, False, 0)
        self.list = name_it(Gtk.ListBox(activate_on_single_click=False), "Shared Notes")
        empty = Gtk.Label(label="No shared notes yet", margin=12)
        empty.show()
        self.list.set_placeholder(empty)
        self.list.connect("row-selected", self.on_select)
        self.list.connect("row-activated", lambda *_: self.view.grab_focus())
        left = Gtk.ScrolledWindow(width_request=260, vexpand=True, shadow_type=Gtk.ShadowType.IN)
        left.add(self.list)
        self.view, view_scroll = text_area("The note")
        self.view.set_editable(False)
        self.adding, add_scroll = text_area("Add to the note")
        grid = Gtk.Grid(row_spacing=8, column_spacing=10)
        field(grid, 0, "_Read the note", view_scroll)
        field(grid, 1, "_Add to the note", add_scroll)
        self.tools = row_of(button("_Send by email", self.send), button("Change _my words", self.change), button("Delete n_ote", self.delete))
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        right.pack_start(grid, True, True, 0)
        right.pack_start(self.tools, False, False, 0)
        body = Gtk.Box(spacing=12)
        body.pack_start(left, False, False, 0)
        body.pack_start(right, True, True, 0)
        self.pack_start(body, True, True, 0)

    # -- With the window: opening, locking and saving --

    def load(self):
        self.notes = sharing.Shared(self.win.diary.data)
        self.show_note(None)

    def forget(self):
        self.notes = None
        self.show_note(None)

    def commit(self):
        """Keeps words that were typed but not sent yet."""
        if self.current is not None and self.notes and self.current["draft"] != get_text(self.adding):
            self.current["draft"] = get_text(self.adding)
            self.win.save()
        return False

    def fill_list(self):
        self.filling = True
        for r in self.list.get_children():
            self.list.remove(r)
        for n in reversed(self.notes.notes if self.notes else []):
            title = self.notes.title(n)
            row = Gtk.ListBoxRow()
            row.add(Gtk.Label(label=title, xalign=0, margin=8, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, max_width_chars=28))
            row.note = n
            name_it(row, title)
            self.list.add(row)
            if n is self.current:
                self.list.select_row(row)
        self.list.show_all()
        self.filling = False

    def show_note(self, note):
        self.current = note
        b = self.view.get_buffer()
        b.set_text(self.notes.read(note) if note else "")
        b.place_cursor(b.get_start_iter())
        self.adding.get_buffer().set_text(note["draft"] if note else "")
        for w in (self.adding, self.tools):
            w.set_sensitive(note is not None)
        self.fill_list()

    def on_select(self, _list, row):
        if self.filling or row is None or row.note is self.current:
            return
        self.commit()
        self.current = row.note
        b = self.view.get_buffer()
        b.set_text(self.notes.read(row.note))
        b.place_cursor(b.get_start_iter())
        self.adding.get_buffer().set_text(row.note["draft"])
        for w in (self.adding, self.tools):
            w.set_sensitive(True)
        if row.note["new"]:         # it has been opened now
            row.note["new"] = False
            self.win.save()
            title = self.notes.title(row.note)
            row.get_child().set_text(title)
            name_it(row, title)

    def enter(self):
        row = self.list.get_selected_row() or self.list.get_row_at_index(0)
        (row or self.new_button).grab_focus()
        n = len(self.notes.notes)
        if not n:
            return "No shared notes yet." if self.notes.people else \
                "No shared notes yet. First choose Connect with a person. F1 tells you how it works."
        new = sum(1 for x in self.notes.notes if x["new"])
        return "%d note%s, %d new." % (n, "" if n == 1 else "s", new)

    # -- Asking --

    def form(self, title, yes, *fields):
        """A small window with (label, widget) lines. True when the person says yes."""
        d = self.win.dialog(title=title, modal=True, default_width=560)
        d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
        d.add_button(yes, Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        grid = Gtk.Grid(row_spacing=8, column_spacing=10, border_width=16)
        for i, (label, w) in enumerate(fields):
            field(grid, i, label, w)
            if isinstance(w, Gtk.Entry):
                w.set_activates_default(True)
        d.get_content_area().pack_start(grid, True, True, 0)
        d.show_all()
        answer = d.run()
        for _label, w in fields:
            grid.remove(w)          # so its words can still be read
        d.destroy()
        return answer == Gtk.ResponseType.OK and self.notes is not None

    def my_name(self):
        """True when the other person can be told who I am."""
        while not self.notes.me:
            name = Gtk.Entry(max_length=80)
            if not self.form("Your name", "_Go on", ("Your _name, as the other person will see it", name)):
                return False
            if name.get_text().strip():
                self.notes.start(name.get_text())
                self.win.save()
        return True

    def choose_person(self, title, yes):
        if not self.notes.people:
            self.win.message("You are not connected with anybody yet. Choose Connect with a person first.")
            return None
        if len(self.notes.people) == 1:
            return self.notes.people[0]
        who = combo([p["name"] + (", " + p["email"] if p["email"] else "") for p in self.notes.people])
        return self.notes.people[who.get_active()] if self.form(title, yes, ("_Person", who)) else None

    # -- Email --

    def mail(self, email, kind, locked, done):
        """Opens the email program. The locked words are copied too, in case it does not open."""
        clip = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        subject, words = sharing.email_words(kind, self.notes.me["name"])
        body = words + "\n\n" + locked + "\n"
        clip.set_text(body, -1)
        clip.store()
        link = sharing.mailto(email, subject, body)
        paste = len(link) > self.MAX_LINK
        if paste:
            link = sharing.mailto(email, subject, "")
        to = email or "the other person"
        try:
            Gtk.show_uri_on_window(self.win, link, Gdk.CURRENT_TIME)
        except GLib.Error:
            self.win.message("%s No email program could be opened. The locked message is copied. Paste it into an email to %s." % (done, to))
            return
        if paste:
            self.win.message("%s It is too long to put in the email by itself, so it is copied. Paste it into the email that opens, then send it to %s." % (done, to))
        else:
            self.win.say("%s Your email program is opening. Send it from there. If it does not open, paste it into an email to %s. It is copied." % (done, to))

    def connect_person(self):
        if not self.my_name():
            return
        email = Gtk.Entry(input_purpose=Gtk.InputPurpose.EMAIL)
        if self.form("Connect with a person", "_Make the email", ("Their _email address", email)):
            self.mail(email.get_text(), "hello", self.notes.hello(), "When they answer, copy their email and choose Bring in an email.")

    def bring_in(self):
        self.commit()
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).request_text(lambda _c, text: self.bring_in_text(text))

    def bring_in_text(self, text):
        """What was copied, if it is an email from somebody else. If not, a place to paste it."""
        if self.notes is None:
            return
        if not (sharing.has_message(text) and self.take(text, quiet=True)):
            view, scroll = text_area("Paste the whole email here")
            scroll.set_size_request(500, 220)
            if self.form("Bring in an email", "_Bring it in", ("_Paste the whole email here", scroll)):
                self.take(get_text(view))

    def take(self, text, quiet=False):
        """True when there was something in it from somebody else."""
        try:
            messages = sharing.find_messages(text)
            theirs = [m for m in messages if not self.notes.me or m["from"] != self.notes.me["id"]]
            if not theirs:
                if not quiet:
                    self.win.message("That is an email you made yourself. Copy the one the other person sent you.")
                return False
            for m in theirs:
                if m["t"] == "hello":
                    self.meet(m)
            if self.notes is None or not any(m["t"] == "note" for m in theirs):
                return True
            if not self.notes.me:
                raise sharing.Problem("You are not connected with this person yet. Choose Connect with a person first.")
            note, fresh = None, 0
            for m in theirs:
                if m["t"] == "note":
                    note, n = self.notes.bring_in(m)
                    fresh += n
            self.win.save()
            # Choosing it in the list is what opens it, so it is not new any more.
            note["new"] = False
            self.win.save()
            self.show_note(note)
            self.view.grab_focus()
            self.win.say("%s: %s" % (self.notes.title(note), "%d new part%s." % (fresh, "" if fresh == 1 else "s") if fresh
                                     else "nothing new. You already had all of it."))
        except sharing.Problem as e:
            self.win.message(str(e))
        return True

    def meet(self, m):
        known = self.notes.person(m["from"])
        if known:
            self.win.say("You are already connected with %s." % known["name"])
            return
        if not self.win.ask("%s wants to share notes with you. Connect with %s?" % (m["name"], m["name"]), "_Connect", "_Not now") \
                or self.notes is None or not self.my_name():
            return
        email = Gtk.Entry(input_purpose=Gtk.InputPurpose.EMAIL)
        if not self.form("Email address of %s" % m["name"], "_Save", ("Their _email address", email)):
            return
        p = self.notes.connect(m, email.get_text())
        self.win.save()
        if m.get("re") == self.notes.me["id"]:
            self.new_button.grab_focus()
            self.win.say("You are connected with %s. Now you can share notes." % p["name"])
        else:
            self.mail(p["email"], "hello", self.notes.hello(p["id"]), "%s is added. Now send your answer, so that they can add you." % p["name"])

    def show_people(self):
        p = self.choose_person("People", "_Open")
        if not p:
            return
        email = Gtk.Entry(text=p["email"])
        number = Gtk.Entry(text=self.notes.check_number(p), editable=False)
        what = combo(("Keep them", "Send my connection email again", "Remove them, and the notes you share"))
        if not self.form(p["name"], "_Save", ("Their _email address", email), ("Check _number, the same for both of you", number), ("_What to do", what)):
            return
        p["email"] = email.get_text().strip()
        self.win.save()
        if what.get_active() == 1:
            self.mail(p["email"], "hello", self.notes.hello(p["id"]), "")
        elif what.get_active() == 2:
            if self.win.ask("Remove %s and all the notes you share with them from this diary? They keep their own copies." % p["name"], "_Remove", "_Keep") and self.notes:
                self.commit()
                self.notes.disconnect(p)
                self.win.save()
                self.show_note(None)
                self.win.say("Removed %s." % p["name"])
        else:
            self.win.say("Saved %s." % p["name"])

    # -- Writing --

    def share(self, name, text):
        """From the Notes tab: sends a copy."""
        p = self.choose_person("Share this note", "_Share it")
        if p:
            self.finish_new(p, name, text)

    def finish_new(self, p, name, text):
        note = self.notes.new_note(p["id"], name, text)
        self.win.save()
        self.win.book.set_current_page(self.win.book.page_num(self))
        self.show_note(note)
        self.view.grab_focus()
        self.send()

    def new(self):
        self.commit()
        p = self.choose_person("New shared note", "_Write it")
        if not p:
            return
        name = Gtk.Entry(max_length=80)
        view, scroll = text_area("Note")
        scroll.set_size_request(500, 220)
        if not self.form("New shared note with %s" % p["name"], "_Send by email", ("Na_me of the note", name), ("No_te", scroll)):
            return
        if get_text(view).strip():
            self.finish_new(p, name.get_text(), get_text(view))
        else:
            self.win.say("Nothing was written, so nothing was sent.")

    def send(self):
        note = self.current
        them = self.notes.person(note["with"])
        self.notes.add(note, get_text(self.adding))
        note["draft"] = ""
        locked = self.notes.pack(note)
        note["sent"] = True
        self.win.save()
        self.show_note(note)
        self.mail(them["email"], "note", locked, "The note is locked and ready.")

    def change(self):
        self.commit()
        mine = self.notes.my_parts(self.current)
        if not mine:
            self.win.say("You have not written in this note yet.")
            return
        part = mine[-1]
        if len(mine) > 1:
            which = combo([" ".join(p["text"].split())[:60] for p in mine], len(mine) - 1)
            if not self.form("Change my words", "_Change", ("_Which words", which)):
                return
            part = mine[which.get_active()]
        view, scroll = text_area("My words")
        view.get_buffer().set_text(part["text"])
        scroll.set_size_request(500, 220)
        if self.form("Change my words", "_Save", ("My _words. Empty takes them away", scroll)):
            self.notes.change(self.current, part, get_text(view))
            self.win.save()
            self.show_note(self.current)
            self.win.say("Saved. Choose Send by email, so that %s gets the change." % self.notes.name_of(self.current["with"]))

    def delete(self):
        name = self.current["name"]
        if self.win.ask("Delete %s from this diary? The other person keeps their copy." % name, "_Delete it", "_Keep it") and self.notes:
            self.notes.delete(self.current)
            self.win.save()
            self.show_note(None)
            self.new_button.grab_focus()
            self.win.say("Deleted %s." % name)


# ---- The window ----

class DiaryWindow(Gtk.ApplicationWindow):
    LOCK_MINUTES = (0, 5, 10, 30)
    SIZES = (100, 135, 175)

    def __init__(self, app):
        super().__init__(application=app, title=APP_NAME, default_width=940, default_height=700)
        self.diary = core.Diary()
        self.settings = core.load_settings()
        self.day = datetime.date.today()
        self.save_later = 0
        self.last_used = GLib.get_monotonic_time()
        self.loading = False

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.stack = Gtk.Stack()
        self.status = Gtk.Label(xalign=0, margin=6, ellipsize=Pango.EllipsizeMode.END)
        outer.pack_start(self.stack, True, True, 0)
        outer.pack_end(self.status, False, False, 0)
        self.add(outer)
        self.css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.set_size()

        self.stack.add_named(self.build_create(), "create")
        self.stack.add_named(self.build_unlock(), "unlock")
        self.welcome = Gtk.Label(label=WELCOME, wrap=True, justify=Gtk.Justification.CENTER, max_width_chars=30, margin=24)
        self.welcome.get_style_context().add_class("welcome")
        self.stack.add_named(self.welcome, "welcome")
        self.stack.add_named(self.build_main(), "main")
        self.connect("key-press-event", self.on_key)
        self.connect("button-press-event", self.used)
        self.connect("delete-event", self.on_close)
        GLib.timeout_add_seconds(15, self.every_so_often)
        self.show_all()
        self.go_to_door()

    # -- Speaking, asking --

    def say(self, text):
        self.status.set_text(text)
        screen_reader_say(text)

    def dialog(self, kind=Gtk.Dialog, **options):
        d = kind(transient_for=self, **options)
        d.connect("key-press-event", self.used)
        d.connect("button-press-event", self.used)
        return d

    def message(self, text, title=APP_NAME):
        d = self.dialog(kind=Gtk.MessageDialog, modal=True, message_type=Gtk.MessageType.INFO,
                              buttons=Gtk.ButtonsType.OK, text=text, title=title)
        d.run()
        d.destroy()

    def ask(self, question, yes, no):
        d = self.dialog(kind=Gtk.MessageDialog, modal=True, message_type=Gtk.MessageType.QUESTION,
                              text=question, title=APP_NAME)
        d.add_button(no, Gtk.ResponseType.NO)
        d.add_button(yes, Gtk.ResponseType.YES)
        d.set_default_response(Gtk.ResponseType.NO)
        answer = d.run()
        d.destroy()
        return answer == Gtk.ResponseType.YES

    def set_size(self):
        size = self.SIZES[self.settings["size"] % 3]
        self.css.load_from_data(("""
window, dialog { font-size: %d%%; }
.date { font-size: 150%%; font-weight: bold; }
.quote { font-style: italic; font-size: 110%%; }
.birthday { font-weight: bold; }
.welcome { font-size: 200%%; font-weight: bold; }
""" % size).encode())

    # -- Making and unlocking --

    def door(self, heading, *widgets):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, border_width=24,
                      halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, width_request=560)
        head = Gtk.Label(label=heading, xalign=0)
        head.get_style_context().add_class("date")
        box.pack_start(head, False, False, 0)
        for w in widgets:
            box.pack_start(w, False, False, 0)
        return box

    def secret(self, enter):
        e = Gtk.Entry(visibility=False, input_purpose=Gtk.InputPurpose.PASSWORD)
        e.connect("activate", lambda *_: enter())
        return e

    def build_create(self):
        self.new1 = self.secret(lambda: self.new2.grab_focus())
        self.new2 = self.secret(self.create)
        grid = Gtk.Grid(row_spacing=8, column_spacing=10)
        field(grid, 0, "Choose a _password", self.new1)
        field(grid, 1, "Type it a_gain", self.new2)
        show = Gtk.CheckButton.new_with_mnemonic("_Show the password")
        show.connect("toggled", lambda c: [e.set_visibility(c.get_active()) for e in (self.new1, self.new2)])
        words = self.about = readable()
        words.set_text("Your diary will have a page for every day for four years, from January 1, 2027 to December 31, 2030. "
                       "First choose a password to lock it, with 4 or more letters or numbers. A longer one is safer.")
        name_it(self.new1, "Choose a password", "Welcome to Keeper Keyring. " + words.get_text())
        return self.door("Make your diary", words, grid, show, button("_Make my diary", self.create),
                         button("I have a _backup copy", self.restore))

    def new_password(self, one, two):
        """The password, or None after saying what is wrong."""
        a, b = one.get_text(), two.get_text()
        if len(a) >= 4 and a == b:
            one.set_text("")
            two.set_text("")
            return a
        two.set_text("")
        one.grab_focus()
        self.say("That is too short. Use 4 or more letters or numbers." if len(a) < 4
                 else "The two passwords are not the same. Type them again.")
        return None

    def create(self):
        password = self.new_password(self.new1, self.new2)
        if password is None:
            return
        code = self.diary.create(password)
        self.show_code(code)
        if not core.set_reminder(self.settings):
            self.message("Your diary is ready, but the daily reminder could not be turned on on this computer.")
        self.open_diary()

    def show_code(self, code):
        d = self.dialog(title="Your recovery code", modal=True)
        d.add_button("I have _kept it", Gtk.ResponseType.OK)
        box = d.get_content_area()
        box.set_spacing(10)
        box.set_border_width(16)
        words = readable()
        words.set_max_width_chars(60)
        words.set_text("This code opens your diary if you ever forget your password. Keep it in a safe place, "
                       "away from other people. Without the password or this code, nobody can open the diary.")
        entry = Gtk.Entry(text=code, editable=False, width_chars=30)
        name_it(entry, "Your recovery code", words.get_text())
        copy = button("_Copy the code", lambda: (Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(code, -1),
                                                 self.say("Code copied.")))
        for w in (words, entry, copy):
            box.pack_start(w, False, False, 0)
        d.show_all()
        words.select_region(0, 0)
        entry.grab_focus()
        d.run()
        d.destroy()

    def build_unlock(self):
        self.password = self.secret(self.unlock)
        grid = Gtk.Grid(row_spacing=8, column_spacing=10)
        field(grid, 0, "_Password", self.password)
        return self.door("Your diary is locked", grid,
                         row_of(button("_Open my diary", self.unlock), button("I _forgot my password", self.forgot)))

    def go_to_door(self):
        if self.diary.exists():
            self.stack.set_visible_child_name("unlock")
            self.password.grab_focus()
        else:
            self.stack.set_visible_child_name("create")
            self.about.select_region(0, 0)      # GTK highlights the first words by itself
            self.new1.grab_focus()

    def try_open(self, secret, how, wrong):
        try:
            self.diary.unlock(secret, how)
            return True
        except core.WrongPassword:
            self.say(wrong)
        except (core.DamagedDiary, OSError) as e:
            self.message("The diary file cannot be read. It has not been changed. The file is %s. (%s)" % (self.diary.path, e))
        return False

    def unlock(self):
        secret = self.password.get_text()
        self.password.set_text("")
        if self.try_open(secret, "password", "That password is not right. Try again."):
            self.open_diary()
        else:
            self.password.grab_focus()

    def forgot(self):
        d = self.dialog(title="I forgot my password", modal=True)
        d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("_Open my diary", Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        code = Gtk.Entry(activates_default=True, width_chars=30)
        grid = Gtk.Grid(row_spacing=8, column_spacing=10, border_width=16)
        field(grid, 0, "Type your _recovery code, 20 numbers", code)
        d.get_content_area().add(grid)
        d.show_all()
        answer, text = d.run(), code.get_text()
        d.destroy()
        if answer != Gtk.ResponseType.OK:
            return
        if self.try_open(text, "recovery", "That recovery code is not right."):
            if not self.password_dialog("Choose a new password"):
                self.say("Your password was not changed.")
            self.open_diary()

    def password_dialog(self, title):
        d = self.dialog(title=title, modal=True)
        d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("_Save the password", Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        one, two = Gtk.Entry(visibility=False), Gtk.Entry(visibility=False, activates_default=True)
        one.connect("activate", lambda *_: two.grab_focus())
        grid = Gtk.Grid(row_spacing=8, column_spacing=10, border_width=16)
        field(grid, 0, "New _password, 4 or more letters or numbers", one)
        field(grid, 1, "Type it a_gain", two)
        d.get_content_area().add(grid)
        d.show_all()
        done = False
        while not done and d.run() == Gtk.ResponseType.OK:
            password = self.new_password(one, two)
            if password:
                self.diary.change_password(password)
                done = True
        d.destroy()
        return done

    def open_diary(self):
        """After unlocking: the voice first, then the page, so they never talk together."""
        self.used()
        self.day = self.diary.clamp(datetime.date.today())
        for page in self.record_pages:
            page.load()
        self.fill_settings()
        self.book.set_current_page(0)
        self.show_day(speak=False)

        def ready():
            if self.diary.data is None:
                return
            self.stack.set_visible_child_name("main")
            self.writing.grab_focus()
            words = self.day_words()
            if datetime.date.today() < self.diary.first_day:
                words = "Your diary begins on %s. " % core.long_date(self.diary.first_day) + words
            if datetime.date.today() > self.diary.last_day:
                words = "Your diary's last page was %s. To go on, choose Add four more years in Settings. " % core.long_date(self.diary.last_day) + words
            self.say(words)

        core.tc_run_queue()
        if self.settings["welcome"]:
            self.stack.set_visible_child_name("welcome")
            self.status.set_text("")
            play("welcome", ready)
        else:
            ready()

    def lock(self, why="Your diary is locked."):
        if self.diary.data is None:
            return
        self.commit_all()
        self.diary.lock()
        self.loading = True
        self.writing.get_buffer().set_text("")
        self.loading = False
        for l in (self.date, self.quote, self.facts):
            l.set_text("")
        self.library.forget()
        for page in self.record_pages:
            page.forget()
        self.go_to_door()
        self.say(why)

    # -- The tabs --

    def build_main(self):
        self.book = Gtk.Notebook(scrollable=True)       # nine tabs in big letters are wider than some screens
        self.record_pages = (NotesPage(self), ContactsPage(self), BirthdaysPage(self), BooksPage(self), SharedPage(self),
                             PasswordsPage(self))
        self.library = LibraryPage(self)
        notes, contacts, birthdays, books, self.shared, self.passwords = self.record_pages
        # Each tab, and where the keyboard goes when Alt and its number open it.
        pages = (("Diary", self.build_day(), self.writing.grab_focus), ("Notes", notes, notes.first.grab_focus),
                 ("Contacts", contacts, contacts.first.grab_focus), ("Birthdays", birthdays, birthdays.first.grab_focus),
                 ("Settings", self.build_settings(), self.s_welcome.grab_focus),
                 ("Library", self.library, self.library.enter), ("Reading Log", books, books.first.grab_focus),
                 ("Shared Notes", self.shared, self.shared.enter), ("Passwords", self.passwords, self.passwords.enter))
        self.enter_tab = [enter for _name, _page, enter in pages]
        for name, page, _enter in pages:
            self.book.append_page(page, Gtk.Label(label=name))
            name_it(page, name)
        self.book.connect("switch-page", self.on_tab)
        return self.book

    def on_tab(self, _book, page, _number):
        self.commit_all()
        if page is self.library and self.diary.data is not None:
            self.library.load()

    def build_day(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, border_width=12)
        self.date, self.quote, self.facts = readable("date"), readable("quote"), readable("birthday")
        self.facts.set_no_show_all(True)
        self.writing, scroll = text_area("Diary page")
        self.writing.get_buffer().connect("changed", self.on_writing)
        for w in (self.date, self.quote, self.facts):
            box.pack_start(w, False, False, 0)
        box.pack_start(scroll, True, True, 0)
        box.pack_start(row_of(button("_Previous day", lambda: self.turn(-1)), button("_Next day", lambda: self.turn(1)),
                              button("_Today", self.today), button("_Go to a date", self.go_to_date),
                              button("_Find", self.find), button("_Lock", self.lock), button("_Help", self.help)), False, False, 0)
        return box

    def day_words(self):
        words, who = core.quote_for(self.day)
        parts = [core.long_date(self.day) + ".", *self.diary.birthdays_on(self.day), "Famous quote of the day: %s %s." % (words, who.rstrip("."))]
        return " ".join(parts)

    def show_day_facts(self):
        facts = " ".join(self.diary.birthdays_on(self.day))
        self.facts.set_text(facts)
        self.facts.set_visible(bool(facts))

    def show_day(self, speak=True):
        words, who = core.quote_for(self.day)
        self.date.set_text(core.long_date(self.day))
        self.quote.set_text("Famous quote of the day: \u201c%s\u201d  %s" % (words, who))
        self.show_day_facts()
        self.loading = True
        b = self.writing.get_buffer()
        b.set_text(self.diary.page(self.day))
        b.place_cursor(b.get_end_iter())
        self.loading = False
        name_it(self.writing, "Diary page for " + core.long_date(self.day))
        if speak:
            self.say(self.day_words() + (" You have written on this page." if self.diary.page(self.day) else " This page is empty."))

    def open_day(self, d):
        self.commit_day()
        self.day = self.diary.clamp(d)
        self.book.set_current_page(0)
        self.show_day()
        self.writing.grab_focus()

    def turn(self, days):
        d = self.day + datetime.timedelta(days=days)
        if self.diary.clamp(d) != d:
            self.say("This is the %s page of your diary." % ("first" if days < 0 else "last"))
        else:
            self.open_day(d)

    def today(self):
        today = datetime.date.today()
        self.open_day(today)
        if self.day != today:
            self.say("Today is not in your diary. It goes from %s to %s." % (core.long_date(self.diary.first_day), core.long_date(self.diary.last_day)))

    def go_to_date(self):
        first, last = self.diary.first_day, self.diary.last_day
        d = self.dialog(title="Go to a date", modal=True)
        d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("_Go", Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        pick = DayPicker(list(range(first.year, last.year + 1)))
        pick.set(self.day.month, self.day.day, self.day.year)
        grid = Gtk.Grid(row_spacing=8, column_spacing=10, border_width=16)
        field(grid, 0, "_Month", pick.month)
        field(grid, 1, "_Day", pick.day)
        field(grid, 2, "_Year", pick.year)
        d.get_content_area().add(grid)
        d.show_all()
        answer = d.run()
        month, day = pick.get()
        year = pick.years[pick.year.get_active()]
        d.destroy()
        if answer != Gtk.ResponseType.OK:
            return
        want = datetime.date(year, month, day)
        self.open_day(want)
        if self.day != want:
            self.say("Your diary goes from %s to %s. This is %s." % tuple(core.long_date(x) for x in (first, last, self.day)))

    def find(self):
        if self.book.get_nth_page(self.book.get_current_page()) is self.passwords:
            self.passwords.find()
            return
        self.book.set_current_page(self.book.page_num(self.library))
        self.library.words.grab_focus()
        self.say("Library. Type the words to find, then press Enter.")

    # -- Settings --

    def build_settings(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, border_width=16)
        self.s_welcome = Gtk.CheckButton.new_with_mnemonic("The _voice welcomes me when I open my diary")
        self.s_reminder = Gtk.CheckButton.new_with_mnemonic("Daily _reminder across the screen")
        self.s_hour = combo([datetime.time(h).strftime("%I %p").lstrip("0") for h in range(24)])
        self.s_minute = combo(["%02d" % m for m in range(0, 60, 5)])
        self.s_size = combo(("Normal", "Large", "Very large"))
        self.s_lock = combo(("Never", "After 5 minutes", "After 10 minutes", "After 30 minutes"))
        self.s_person = combo(())
        grid = Gtk.Grid(row_spacing=10, column_spacing=10)
        field(grid, 0, "Reminder _hour", self.s_hour)
        field(grid, 1, "Reminder m_inutes after the hour", self.s_minute)
        field(grid, 2, "Si_ze of the words", self.s_size)
        field(grid, 3, "_Lock by itself when not used", self.s_lock)
        field(grid, 4, "Whose _Talking Calendar gets the birthdays", self.s_person)
        self.s_range = readable()
        for w in (self.s_welcome, self.s_reminder, grid,
                  row_of(button("Show me the reminder _now", self.try_reminder), button("Change my _password", self.change_password),
                         button("Save a _backup copy", self.backup)),
                  self.s_range, row_of(button("_Add four more years", self.more_years), button("H_elp", self.help))):
            box.pack_start(w, False, False, 0)
        for w in (self.s_welcome, self.s_reminder):
            w.connect("toggled", self.on_setting)
        for w in (self.s_hour, self.s_minute, self.s_size, self.s_lock, self.s_person):
            w.connect("changed", self.on_setting)
        scroll = Gtk.ScrolledWindow()
        scroll.add(box)
        return scroll

    def fill_settings(self):
        s = self.settings
        self.loading = True
        self.s_welcome.set_active(s["welcome"])
        self.s_reminder.set_active(s["reminder"])
        self.s_hour.set_active(s["hour"])
        self.s_minute.set_active(s["minute"] // 5)
        self.s_size.set_active(s["size"])
        self.s_lock.set_active(self.LOCK_MINUTES.index(s["lock_minutes"]) if s["lock_minutes"] in self.LOCK_MINUTES else 2)
        self.people = core.tc_people()
        self.s_person.remove_all()
        for p in self.people or ["The first person who signs in"]:
            self.s_person.append_text(p)
        person = core.tc_person(s)
        self.s_person.set_active(self.people.index(person) if person else 0)
        self.s_range.set_text("Your diary goes from %s to %s." % (core.long_date(self.diary.first_day), core.long_date(self.diary.last_day)))
        self.loading = False

    def on_setting(self, *_):
        if self.loading:
            return
        s, old = self.settings, dict(self.settings)
        s["welcome"] = self.s_welcome.get_active()
        s["reminder"] = self.s_reminder.get_active()
        s["hour"] = self.s_hour.get_active()
        s["minute"] = self.s_minute.get_active() * 5
        s["size"] = self.s_size.get_active()
        s["lock_minutes"] = self.LOCK_MINUTES[self.s_lock.get_active()]
        if self.people:
            s["calendar_person"] = self.people[self.s_person.get_active()]
        core.save_settings(s)
        was, now = core.tc_person(old), core.tc_person(s)
        if was != now:          # the birthdays move to the other person
            for b in self.diary.data["birthdays"]:
                if b["link"]:
                    core.tc_change(core.tc_entry(b, was), core.tc_entry(b, now))
        if s["size"] != old["size"]:
            self.set_size()
        if any(s[k] != old[k] for k in ("reminder", "hour", "minute")) and not core.set_reminder(s):
            self.message("The daily reminder could not be changed on this computer.")

    def try_reminder(self):
        exe = os.environ.get("DAILY_DIARY_EXE")
        subprocess.Popen(([exe] if exe else [sys.executable, os.path.abspath(__file__)]) + ["--remind-now"])

    def change_password(self):
        if self.password_dialog("Change my password"):
            self.say("Your new password is saved. Your recovery code stays the same.")

    def backup(self):
        d = self.dialog(kind=Gtk.FileChooserDialog, title="Save a backup copy", modal=True, action=Gtk.FileChooserAction.SAVE)
        d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("_Save", Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        d.set_do_overwrite_confirmation(True)
        d.set_current_folder(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or os.path.expanduser("~"))
        d.set_current_name("Keeper-Keyring-backup-%s.json" % datetime.date.today().isoformat())
        answer, path = d.run(), d.get_filename()
        d.destroy()
        if answer != Gtk.ResponseType.OK or not path or self.diary.data is None:
            return
        self.commit_all()
        try:
            self.diary.backup_to(path)
        except OSError as e:
            self.message("The backup copy could not be saved: %s" % e)
            return
        self.say("Backup copy saved. It is locked with your diary password. Its name is %s." % os.path.basename(path))

    def restore(self):
        d = self.dialog(kind=Gtk.FileChooserDialog, title="Choose your backup copy", modal=True, action=Gtk.FileChooserAction.OPEN)
        d.set_current_folder(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS) or os.path.expanduser("~"))
        d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("_Open", Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        answer, path = d.run(), d.get_filename()
        d.destroy()
        if answer != Gtk.ResponseType.OK or not path:
            return
        try:
            self.diary.restore_from(path)
        except core.DamagedDiary:
            self.message("That file is not a Keeper Keyring backup copy.")
            return
        except OSError as e:
            self.message("The backup copy could not be brought in: %s" % e)
            return
        self.go_to_door()
        self.say("Your backup copy is here. Type the password it had.")

    def more_years(self):
        if self.ask("Add four more years of pages to your diary?", "_Add them", "_Not now"):
            self.diary.data["years"] += core.YEARS
            self.save()
            self.fill_settings()
            self.say(self.s_range.get_text())

    def help(self):
        d = self.dialog(title="Keeper Keyring help", modal=True, default_width=720, default_height=560)
        d.add_button("_Close", Gtk.ResponseType.CLOSE)
        view, scroll = text_area("Help")
        view.set_editable(False)
        view.get_buffer().set_text(HELP)
        view.get_buffer().place_cursor(view.get_buffer().get_start_iter())
        d.get_content_area().pack_start(scroll, True, True, 0)
        d.show_all()
        view.grab_focus()
        d.run()
        d.destroy()

    # -- Saving --

    def on_writing(self, *_):
        if self.loading or self.diary.data is None:
            return
        if self.save_later:
            GLib.source_remove(self.save_later)
        self.save_later = GLib.timeout_add(1500, self.commit_day)

    def commit_day(self):
        if self.save_later:
            GLib.source_remove(self.save_later)
            self.save_later = 0
        if self.diary.data is not None and self.diary.set_page(self.day, get_text(self.writing)):
            self.save()
            today = datetime.date.today()
            if self.day == today:
                written = today.isoformat() if self.diary.page(today) else ""
                if self.settings["last_written"] != written:
                    self.settings["last_written"] = written
                    core.save_settings(self.settings)
        return False

    def commit_all(self):
        if self.diary.data is None:
            return
        self.commit_day()
        for page in self.record_pages:
            if page.commit():
                page.fill_list()

    def save(self):
        try:
            self.diary.save()
        except OSError as e:
            self.message("Your diary could not be saved: %s. Your words are still in the window. "
                         "Copy them somewhere safe before you close it." % e)

    # -- Keys and time --

    def used(self, *_):
        self.last_used = GLib.get_monotonic_time()
        return False

    def every_so_often(self):
        core.tc_run_queue()
        minutes = self.settings["lock_minutes"]
        idle = (GLib.get_monotonic_time() - self.last_used) / 6e7
        if minutes and idle >= minutes and self.stack.get_visible_child_name() == "main":
            # Close open questions first (as if by Escape), then lock.
            for w in Gtk.Window.list_toplevels():
                if isinstance(w, Gtk.Dialog) and w.get_visible():
                    w.response(Gtk.ResponseType.DELETE_EVENT)
            GLib.idle_add(lambda: self.lock("Your diary was not used for %d minutes, so it is locked. Everything is saved." % minutes))
        return True

    def on_key(self, _w, e):
        self.used()
        ctrl = bool(e.state & Gdk.ModifierType.CONTROL_MASK)
        alt = bool(e.state & Gdk.ModifierType.MOD1_MASK)
        key = Gdk.keyval_name(Gdk.keyval_to_lower(e.keyval)) or ""
        if ctrl and key == "q":
            self.close()
            return True
        if key == "F1":
            self.help()
            return True
        if self.diary.data is None or self.stack.get_visible_child_name() != "main":
            return False
        if alt and len(key) == 1 and key in "123456789":
            page = int(key) - 1
            self.book.set_current_page(page)
            more = self.enter_tab[page]()
            name = self.book.get_tab_label_text(self.book.get_nth_page(page)) + "."
            self.say(name + " " + more if isinstance(more, str) else name)
            return True
        actions = {"s": self.save_now, "l": self.lock, "t": self.today, "g": self.go_to_date, "f": self.find}
        if ctrl and not alt and key in actions:
            actions[key]()
            return True
        if self.book.get_current_page() == 0:
            if alt and key in ("Page_Down", "Next", "KP_Page_Down", "KP_Next"):
                self.turn(1)
                return True
            if alt and key in ("Page_Up", "Prior", "KP_Page_Up", "KP_Prior"):
                self.turn(-1)
                return True
            if key == "F2":
                self.say(self.day_words())
                return True
        return False

    def save_now(self):
        self.commit_all()
        self.save()
        self.say("Saved.")

    def on_close(self, *_):
        self.commit_all()
        self.passwords.uncopy()
        return False


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.sona.DailyDiary")

    def do_activate(self):
        win = self.get_active_window()
        if win is None:
            win = DiaryWindow(self)
            if win.diary.exists():      # keep the timer right after an update
                core.set_reminder(win.settings)
        win.present()


def main():
    if "--help" in sys.argv or "-h" in sys.argv:
        print(__doc__)
        return 0
    if "--version" in sys.argv:
        print("Keeper Keyring", core.VERSION)
        return 0
    if "--remind" in sys.argv or "--remind-now" in sys.argv:
        return remind(always="--remind-now" in sys.argv)
    GLib.set_prgname("daily-diary")
    GLib.set_application_name(APP_NAME)
    return App().run([])


if __name__ == "__main__":
    sys.exit(main())
