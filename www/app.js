// SPDX-License-Identifier: AGPL-3.0-or-later
// Keeper Keyring. Copyright (C) 2026 Carol and Josh (jhdrummer3).
// The pages for Windows and Android. "Native" is the part that belongs to each:
// windows/app/preload.js or MainActivity.java. Without it (tests), the browser's storage is used.
"use strict";
(function () {
  const C = DiaryCore, N = window.Native || {}, $ = id => document.getElementById(id);
  const platform = N.platform ? N.platform() : "web", phone = platform === "android";
  const stored = (name, get, put) => ({
    load: () => get ? get() || null : localStorage.getItem(name),
    save: text => put ? put(text) : (localStorage.setItem(name, text), true)
  });
  const diary = new C.Diary(stored("diary", N.load && (() => N.load()), N.save && (t => N.save(t))));
  const settingsStore = stored("settings", N.loadSettings && (() => N.loadSettings()), N.saveSettings && (t => N.saveSettings(t)));
  const settings = { welcome: true, reminder: true, hour: 20, minute: 0, size: 0, contrast: false, lock_minutes: 10, calendar_person: "", last_written: "" };
  try { const s = JSON.parse(settingsStore.load()) || {}; for (const k in settings) if (typeof s[k] === typeof settings[k]) settings[k] = s[k]; } catch (e) { /* the usual settings */ }

  let day = C.today(), leave = null, lastUsed = Date.now(), saveTimer = 0, busy = false;

  // ---- Small helpers ----
  function el(tag, props, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (k === "click") e.addEventListener("click", v);
      else if (k in e && k !== "list") e[k] = v;
      else e.setAttribute(k, v);
    }
    e.append(...kids.filter(x => x !== null && x !== undefined));
    return e;
  }
  const button = (text, click, props) => el("button", { type: "button", click, ...props }, text);
  const field = (text, input) => el("label", {}, text, input);
  const check = (text, checked) => { const box = el("input", { type: "checkbox", checked }); return { box, label: el("label", {}, box, text) }; };
  const pick = (choices, value) => { const s = el("select", {}, ...choices.map(([v, t]) => el("option", { value: v }, t))); s.value = value; return s; };
  const count = (n, word) => n + " " + word + (n === 1 ? "" : "s");

  let sayTimer = 0;
  function say(text) {
    clearTimeout(sayTimer);
    $("status").textContent = "";
    // A short wait, so the screen reader says the new place first and this after it.
    sayTimer = setTimeout(() => { $("status").textContent = text; }, 150);
  }
  // Shows a page. The keyboard goes to "focus", or else to the heading.
  function show(title, parts, focus) {
    if (leave) { const f = leave; leave = null; f(); }
    clearTimeout(sayTimer);
    $("status").textContent = "";       // the old message belongs to the old page
    const h = el("h1", { tabIndex: -1 }, title);
    $("main").replaceChildren(h, ...parts.filter(Boolean));
    document.title = title + " - Keeper Keyring";
    window.scrollTo(0, 0);
    (focus || h).focus();
  }
  function ask(title, words, yes, no, back) {
    const keep = button(no, back);
    show(title, [el("p", {}, words), el("div", { className: "row" }, keep, button(yes.text, yes.click))], keep);
    backTo = back;
  }
  let backTo = null;

  async function saveDiary() {
    try { await diary.save(); return true; }
    catch (e) { say("Your diary could not be saved. " + e.message + " Copy your words somewhere safe before you close it."); return false; }
  }
  function saveSettings() { settingsStore.save(JSON.stringify(settings)); }

  // ---- Password ----
  function secretField(text) {
    const input = el("input", { type: "password", autocomplete: "off", autocapitalize: "off", spellcheck: false });
    return { input, label: field(text, input) };
  }
  function passwordForm(buttonText, done) {
    const a = secretField("Password, 4 or more letters or numbers"), b = secretField("Type the password again"), see = check("Show the password", false);
    see.box.onchange = () => { a.input.type = b.input.type = see.box.checked ? "text" : "password"; };
    const form = el("form", {}, a.label, b.label, see.label, el("button", { type: "submit" }, buttonText));
    form.onsubmit = async e => {
      e.preventDefault();
      if (busy) return;
      const one = a.input.value;
      if (one.length < 4 || one !== b.input.value) {
        b.input.value = ""; a.input.focus();
        return say(one.length < 4 ? "That is too short. Use 4 or more letters or numbers." : "The two passwords are not the same. Type them again.");
      }
      await working(() => done(one));
    };
    return { form, first: a.input };
  }
  async function working(job) {
    busy = true; say("One moment.");
    await new Promise(r => setTimeout(r, 200));
    try { return await job(); }
    catch (e) { say("That did not work: " + e.message); }
    finally { busy = false; }
  }
  function createPage() {
    const f = passwordForm("Make my diary", async password => {
      const code = await diary.create(password);
      saveSettings();
      showCode(code);
    });
    show("Make your diary", [el("p", {}, "Your diary has a page for every day for four years, from January 1, 2027 to December 31, 2030. First choose a password to lock it. A longer one is safer."), f.form,
      N.restore ? button("I have a backup copy", () => { const r = N.restore(); if (r !== "wait") window.appRestore(r); }) : null]);
  }
  // A phone answers later, by calling these.
  window.appRestore = text => {
    if (!text || diary.exists()) return;
    try {
      if (!diary.restore(text)) return say("That file is not a Keeper Keyring backup copy.");
      lockedPage("Your backup copy is here. Type the password it had.");
    } catch (e) { say("The backup copy could not be brought in. " + e.message); }
  };
  window.appBackup = r => {
    if (r === "done") say("Backup copy saved. It is locked with your diary password.");
    else if (r === "error") say("The backup copy could not be saved.");
  };
  async function backup() {
    flush();
    if (!await saveDiary()) return;
    const r = N.backup("Keeper-Keyring-backup-" + C.today() + ".json");
    if (r !== "wait") window.appBackup(r);
  }
  const backupButton = () => N.backup ? button("Save a backup copy", backup) : null;
  function showCode(code) {
    backTo = null;
    show("Your recovery code", [
      el("p", {}, "This code opens your diary if you ever forget your password. Keep it in a safe place, away from other people. Without the password or this code, nobody can open the diary."),
      el("p", { className: "code" }, code),
      el("div", { className: "row" }, button("Copy the code", () => copy(code, true)), button("I have kept it", openDiary))
    ]);
    say("Your recovery code is ready.");
  }
  function copy(text, tell) {
    const area = el("textarea", { value: text });
    const was = document.activeElement;
    document.body.append(area); area.select();
    const ok = document.execCommand("copy");
    area.remove(); was.focus();
    if (tell) say(ok ? "Code copied." : "The code could not be copied. Please write it down.");
    return ok;
  }
  function lockedPage(message) {
    $("tabs").hidden = true; backTo = null;
    if (!diary.exists()) return createPage();
    const p = secretField("Password");
    const form = el("form", {}, p.label, el("div", { className: "row" }, el("button", { type: "submit" }, "Open my diary"), button("I forgot my password", forgotPage)));
    form.onsubmit = e => { e.preventDefault(); tryOpen(p.input, "password", "That password is not right. Try again.", openDiary); };
    show("Your diary is locked", [form], phone ? null : p.input);
    if (message) say(message);
  }
  function tryOpen(input, how, wrong, then) {
    if (busy) return;
    const secret = input.value; input.value = "";
    working(async () => {
      try { await diary.unlock(secret, how); }
      catch (e) {
        input.focus();
        return say(e.name === "wrong" ? wrong : "The diary file cannot be read. It has not been changed.");
      }
      then();
    });
  }
  function forgotPage() {
    const input = el("input", { type: "text", inputMode: "numeric", autocomplete: "off" });
    const form = el("form", {}, field("Your recovery code, 20 numbers", input), el("div", { className: "row" }, el("button", { type: "submit" }, "Open my diary"), button("Go back", () => lockedPage())));
    form.onsubmit = e => {
      e.preventDefault();
      tryOpen(input, "recovery", "That recovery code is not right.", () => {
        const f = passwordForm("Save the new password", async password => { await diary.changePassword(password); openDiary(); });
        show("Choose a new password", [f.form, button("Keep my old password", openDiary)]);
      });
    };
    show("I forgot my password", [form]);
    backTo = () => lockedPage();
  }

  function play(name, done) {
    let ended = false;
    const end = () => { if (!ended) { ended = true; if (done) done(); } };
    const a = new Audio("sounds/" + name + ".wav");
    a.onended = a.onerror = end;
    a.play().catch(end);
    setTimeout(end, 15000);     // longer than the longest sound
  }
  // The voice first and then the page, so they never talk together.
  function openDiary() {
    used(); backTo = null;
    day = diary.clamp(C.today());
    const ready = () => {
      if (!diary.data) return;
      $("tabs").hidden = false;
      openTab(0);
      const today = C.today();
      if (today < diary.firstDay) say("Your diary begins on " + C.longDate(diary.firstDay) + ".");
      else if (today > diary.lastDay) say("Your diary's last page was " + C.longDate(diary.lastDay) + ". To go on, choose Add four more years in Settings.");
    };
    if (N.calendarRun) N.calendarRun();
    if (!settings.welcome) return ready();
    if (leave) leave = null;
    $("main").replaceChildren(el("p", { className: "welcome", "aria-hidden": "true" }, "Welcome! I'm your Keeper of Secrets, ideas and anything else you need kept."));
    $("status").textContent = "";
    play("welcome", ready);
  }
  async function lock(message) {
    if (!diary.data) return;
    flush();
    try { await diary.saving; } catch (e) { return; }       // the message is already on the screen
    diary.lock();
    leave = null;
    lockedPage(message || "Your diary is locked.");
  }
  // Puts what is in the open page into the diary.
  function flush() { if (leave) { const f = leave; f(); } }

  // ---- The tabs ----
  const TABS = [["Diary", dayPage], ["Notes", () => listPage(NOTES)], ["Contacts", () => listPage(CONTACTS)], ["Birthdays", () => listPage(BIRTHDAYS)],
    ["Settings", settingsPage], ["Library", () => libraryPage()], ["Reading Log", () => listPage(BOOKS)], ["Shared Notes", sharedPage], ["Passwords", () => listPage(PASSWORDS)]];
  let tab = 0;
  function openTab(n) {
    tab = n;
    $("tabs").replaceChildren(...TABS.map(([name], i) => {
      const b = button(name, () => openTab(i));
      if (i === n) b.setAttribute("aria-current", "page");
      return b;
    }));
    backTo = n ? () => openTab(0) : null;
    TABS[n][1]();
  }

  // ---- A diary page ----
  function dayPage() {
    if (leave) { const f = leave; leave = null; f(); }
    const [words, who] = C.quoteFor(day), facts = diary.birthdaysOn(day), here = day;
    const quote = el("p", { className: "quote", id: "quote" }, "Famous quote of the day: \u201c" + words + "\u201d " + who);
    const area = el("textarea", { value: diary.page(day), "aria-describedby": "quote" });
    area.setAttribute("aria-label", "Diary page for " + C.longDate(day));
    const keep = () => {
      clearTimeout(saveTimer);
      if (!diary.data || !diary.setPage(here, area.value)) return;
      saveDiary();
      if (here === C.today()) {
        const written = diary.page(here) ? here : "";
        if (settings.last_written !== written) { settings.last_written = written; saveSettings(); }
      }
    };
    area.oninput = () => { clearTimeout(saveTimer); saveTimer = setTimeout(keep, 1000); };
    show(C.longDate(day), [quote, facts.length ? el("p", { className: "birthday" }, facts.join(" ")) : null, area,
      el("div", { className: "row" }, button("Previous day", () => turn(-1)), button("Next day", () => turn(1)), button("Today", goToday),
        button("Go to a date", datePage), button("Find", findPage), button("Lock", () => lock()), button("Help", helpPage))],
      phone ? null : area);
    area.setSelectionRange(area.value.length, area.value.length);
    leave = keep;
  }
  function openDay(d) { flush(); day = diary.clamp(d); openTab(0); say(diary.page(day) ? "You have written on this page." : "This page is empty."); }
  function turn(n) {
    const d = C.addDays(day, n);
    if (diary.clamp(d) !== d) say("This is the " + (n < 0 ? "first" : "last") + " page of your diary."); else openDay(d);
  }
  const range = () => "Your diary goes from " + C.longDate(diary.firstDay) + " to " + C.longDate(diary.lastDay) + ".";
  function goToday() { const t = C.today(); openDay(t); if (day !== t) say("Today is not in your diary. " + range()); }
  function datePage() {
    const input = el("input", { type: "date", min: diary.firstDay, max: diary.lastDay, value: day });
    const form = el("form", { noValidate: true }, field("Date", input), el("div", { className: "row" }, el("button", { type: "submit" }, "Go"), button("Go back", () => openTab(0))));
    form.onsubmit = e => {
      e.preventDefault();
      const want = input.value;
      if (!want) return say("Please choose a whole date.");
      openDay(want);
      if (day !== want) say(range() + " This is " + C.longDate(day) + ".");
    };
    show("Go to a date", [el("p", {}, range()), form], phone ? null : input);
    backTo = () => openTab(0);
  }

  // ---- The Library ----
  function findPage() { if (tab === 8 && diary.data.passwords.length) openTab(8); else openTab(5); const i = $("words"); i.focus(); }
  function libraryPage(shelf) {
    if (leave) { const f = leave; leave = null; f(); }
    const all = diary.find(), months = [...new Set(all.map(p => p.day.slice(0, 7)))];
    const monthName = m => C.MONTHS[m.slice(5) - 1] + " " + m.slice(0, 4);
    const shelves = pick([["", "All pages, " + count(all.length, "page")], ...months.map(m => [m, monthName(m) + ", " + count(all.filter(p => p.day.startsWith(m)).length, "page")])], shelf || "");
    if (shelves.selectedIndex < 0) shelves.selectedIndex = 0;
    const words = el("input", { type: "search", id: "words" }), list = el("ul", { className: "list" });
    const fill = tell => {
      const found = diary.find(words.value).filter(p => p.day.startsWith(shelves.value));
      list.replaceChildren(...found.map(p => el("li", {}, button(C.longDate(p.day) + ": " + p.text.replace(/\s+/g, " ").trim().slice(0, 90), () => readPage(p.day, shelves.value)))));
      if (tell) say(count(found.length, "page") + " found.");
    };
    shelves.onchange = () => fill(true);
    words.oninput = () => fill(false);
    words.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); fill(true); const b = list.querySelector("button"); if (b) b.focus(); } };
    fill(false);
    show("Library", [el("p", {}, all.length ? "You have written on " + count(all.length, "page") + ". Newest first." : "No pages here yet. When you write on a diary page, it comes here by itself."),
      field("Shelf", shelves), field("Find pages with these words", words), list]);
  }
  function readPage(d, shelf) {
    const [words, who] = C.quoteFor(d), back = () => libraryPage(shelf);
    show(C.longDate(d), [el("p", { className: "quote" }, "\u201c" + words + "\u201d " + who), el("div", { className: "page" }, diary.page(d)),
      el("div", { className: "row" }, button("Open this page to write", () => openDay(d)), button("Go back to the Library", back))]);
    backTo = () => { back(); backTo = () => openTab(0); };
  }

  // ---- Notes, contacts, birthdays and the reading log ----
  const text = (value, props) => el("input", { type: "text", value: value || "", ...props });
  const area = value => el("textarea", { value: value || "", className: "small" });
  const tidy = s => s.trim().replace(/\s+/g, " ");
  const byName = (a, b) => a.name.toLowerCase().localeCompare(b.name.toLowerCase());
  const NOTES = {
    tab: 1, key: "notes", one: "note", title: r => r.name, order: byName, need: "Write something first.",
    form(r) {
      const name = text(r.name), words = area(r.text);
      return { parts: [field("Name of the note", name), field("Note", words)],
        read: () => { const n = name.value.trim() || words.value.trim().split("\n")[0].slice(0, 40); return n ? { name: n, text: words.value } : null; } };
    }
  };
  const CONTACTS = {
    tab: 2, key: "contacts", one: "contact", title: r => r.name, order: byName, need: "Type a name first.",
    form(r) {
      const name = text(r.name), phoneNo = text(r.phone, { type: "tel" }), email = text(r.email, { type: "email" }), address = text(r.address), about = area(r.about);
      return { parts: [field("Name", name), field("Phone", phoneNo), field("Email", email), field("Address", address), field("Notes about this person", about)],
        read: () => name.value.trim() ? { name: name.value.trim(), about: about.value, phone: phoneNo.value.trim(), email: email.value.trim(), address: address.value.trim() } : null };
    }
  };
  const BIRTHDAYS = {
    tab: 3, key: "birthdays", one: "birthday", need: "Type a name first.",
    title: r => r.name + ", " + C.MONTHS[r.month - 1] + " " + r.day,
    order: (a, b) => a.month - b.month || a.day - b.day || byName(a, b),
    form(r, isNew) {
      const t = C.today().split("-").map(Number), name = text(r.name);
      const month = pick(C.MONTHS.map((m, i) => [i + 1, m]), r.month || t[1]), days = el("select", {});
      const fix = want => { const n = C.daysInMonth(+month.value); days.replaceChildren(...Array.from({ length: n }, (_, i) => el("option", { value: i + 1 }, i + 1))); days.value = Math.min(want, n); };
      fix(r.day || t[2]); month.onchange = () => fix(+days.value);
      const born = text(r.year ? r.year : "", { inputMode: "numeric", maxLength: 4 });
      const link = check("Remind me in Talking Calendar", isNew ? true : !!r.link), warn = pick([["both", "The day before and on the day"], ["day", "Only on the day"], ["before", "Only the day before"]], r.warn || "both");
      const read = () => {
        const y = /^\d{4}$/.test(born.value.trim()) ? +born.value : 0;
        return tidy(name.value) ? { name: tidy(name.value), month: +month.value, day: +days.value, year: y >= 1850 && y <= t[0] ? y : 0, link: link.box.checked, warn: warn.value } : null;
      };
      const parts = [field("Name", name), field("Month", month), field("Day", days), field("Year born, if you know it", born)];
      if (N.calendarChange) parts.push(link.label, field("When to remind me", warn));
      if (N.phoneCalendar) parts.push(button("Add it to my phone's calendar", () => {
        const b = read();
        if (!b) return say(BIRTHDAYS.need);
        flush();
        if (!N.phoneCalendar(JSON.stringify(C.calendarEntry(b, "")))) say("No calendar app was found on this phone.");
      }), el("p", {}, "Your phone's calendar opens with the birthday filled in, every year. Save it there. If it is your Google Calendar, and Talking Calendar merges your Google Calendar, Talking Calendar gets it too."));
      return { parts, read, yearWrong: () => born.value.trim() && !read().year };
    },
    changed(old, now) {
      if (!N.calendarChange) return "";
      const who = N.calendarPerson(settings.calendar_person), a = old && old.link ? C.calendarEntry(old, who) : null, b = now && now.link ? C.calendarEntry(now, who) : null;
      if (JSON.stringify(a) === JSON.stringify(b)) return "";
      const r = N.calendarChange(JSON.stringify([a, b]));
      if (r === "error") return " Talking Calendar could not be changed.";
      if (r === "waiting") return " Talking Calendar is open, so it changes after you close it.";
      return b ? " Talking Calendar will remind you." : "";
    }
  };
  const BOOKS = {
    tab: 6, key: "books", one: "book", need: "Type the title of the book first.",
    title: r => r.name + (r.author ? " by " + r.author : "") + ", " + (r.finished ? "finished " + C.shortDate(r.finished) : r.started ? "reading since " + C.shortDate(r.started) : "not started"),
    order(a, b) {
      const group = r => r.finished ? 2 : r.started ? 0 : 1, when = r => r.finished || r.started;
      return group(a) - group(b) || (when(b) > when(a) ? 1 : when(b) < when(a) ? -1 : byName(a, b));
    },
    form(r) {
      const name = text(r.name), author = text(r.author), about = area(r.about);
      const date = (question, word, value) => {
        const c = check(question, !!value), input = el("input", { type: "date", value: value || C.today(), max: "2060-12-31" }), label = field(word, input);
        label.hidden = !value; c.box.onchange = () => { label.hidden = !c.box.checked; };
        return { parts: [c.label, label], read: () => c.box.checked ? input.value || C.today() : "" };
      };
      const started = date("I have started this book", "Date I started", r.started), finished = date("I have finished this book", "Date I finished", r.finished);
      return { parts: [field("Title", name), field("Author", author), ...started.parts, ...finished.parts, field("What I thought of it", about)],
        read: () => tidy(name.value) ? { name: tidy(name.value), author: tidy(author.value), about: about.value, started: started.read(), finished: finished.read() } : null };
    },
    after(r) {
      if (r.started && r.finished && r.finished < r.started) return " Please check the dates: it is finished before it is started.";
      if (!r.finished) return "";
      const y = r.finished.slice(0, 4), n = diary.booksFinishedIn(y);
      return " That is " + count(n, "book") + " finished in " + y + ".";
    }
  };
  // Passwords are hidden until asked for, and never put in the status line.
  const COPIED_MS = 120000;
  let copied = null;
  function copySecret(secret) {
    if (!secret) return say("There is no password to copy.");
    const put = N.copySecret ? N.copySecret(secret) : N.copyText ? N.copyText(secret) : copy(secret);
    if (!put) return say("The password could not be copied.");
    copied = { secret, until: Date.now() + COPIED_MS };
    say("Password copied. You can paste it for two minutes.");
  }
  // Takes the password off the clipboard, unless something else was copied since. A phone only allows this while the app is open in front.
  function uncopy(now) {
    if (!copied || !N.clipboard || !(now || Date.now() >= copied.until)) return;
    const there = N.clipboard();
    if (there === copied.secret) N.copyText("");
    if (there) copied = null;
  }
  const PASSWORDS = {
    tab: 8, key: "passwords", one: "password", need: "Type what it is for first.",
    title: r => r.name + (r.user ? ", " + r.user : ""),
    order: (a, b) => byName(a, b) || a.user.toLowerCase().localeCompare(b.user.toLowerCase()),
    hay: r => [r.name, r.user, r.site, r.about].join(" ").toLowerCase(),
    form(r, isNew, page) {
      const plain = { autocapitalize: "off", autocomplete: "off", spellcheck: false };
      const name = text(r.name), user = text(r.user, plain), site = text(r.site, { inputMode: "url", ...plain }), about = area(r.about);
      const secret = secretField("Password"), see = check("Show the password", false);
      secret.input.value = r.password || "";
      see.box.onchange = () => { secret.input.type = see.box.checked ? "text" : "password"; };
      const older = () => C.olderPasswords(page.now(), secret.input.value);
      const make = () => {
        const had = secret.input.value;
        secret.input.value = C.strongPassword();
        say("A new strong password is in the password field. Save it here, and change it on the website too." + (had && page.now() ? " The earlier one will be in Older passwords." : ""));
      };
      const copyUser = () => {
        const u = user.value.trim();
        if (!u) return say("There is no user name to copy.");
        say((N.copyText ? N.copyText(u) : copy(u)) ? "User name copied." : "The user name could not be copied.");
      };
      return { parts: [field("What it is for", name), field("User name or email", user), secret.label, see.label,
        el("div", { className: "row" }, button("Copy password", () => copySecret(secret.input.value)), button("Copy user name", copyUser)),
        el("div", { className: "row" }, button("Make a strong password", make), button("Older passwords", () => older().length ? olderPage(page) : say("There are no older passwords for this one."))),
        field("Website", site), field("Notes", about)],
        read: () => tidy(name.value) ? { name: tidy(name.value), user: user.value.trim(), password: secret.input.value, site: site.value.trim(), about: about.value, old: older() } : null };
    }
  };
  function olderPage(page) {
    flush();        // what was just typed is kept first
    const r = page.now(), back = () => formPage(PASSWORDS, r);
    show("Older passwords for " + PASSWORDS.title(r), [...r.old.map((o, i) => {
      const shown = el("input", { type: "text", readOnly: true, value: o.password });
      return el("div", {}, field((i + 1) + ". Used until " + C.shortDate(o.until), shown), button("Copy password " + (i + 1), () => copySecret(o.password)));
    }), button("Go back", back)]);
    backTo = back;
  }
  function listPage(kind) {
    if (leave) { const f = leave; leave = null; f(); }
    const all = [...diary.data[kind.key]].sort(kind.order), name = TABS[kind.tab][0];
    const words = el("input", { type: "search", id: "words" }), list = el("ul", { className: "list" });
    const fill = () => {
      const want = words.value.toLowerCase().split(/\s+/).filter(Boolean), found = kind.hay ? all.filter(r => want.every(w => kind.hay(r).includes(w))) : all;
      list.replaceChildren(...found.map(r => el("li", {}, button(kind.title(r), () => formPage(kind, r)))));
      return found.length;
    };
    words.oninput = fill;
    words.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); say(count(fill(), kind.one) + " found."); const b = list.querySelector("button"); if (b) b.focus(); } };
    fill();
    show(name, [el("p", {}, all.length ? count(all.length, kind.one) + "." : "Nothing here yet."),
      el("div", { className: "row" }, button("New " + kind.one, () => formPage(kind, null)),
        kind === BIRTHDAYS && N.calendarChange ? button("Send all birthdays to Talking Calendar", sendAll) : null,
        kind === BIRTHDAYS && N.openCalendar ? button("Open Talking Calendar", () => { if (!N.openCalendar()) say("Talking Calendar was not found on this computer."); }) : null),
      kind === PASSWORDS && diary.short ? el("p", {}, "Your diary password is short. To keep these safe, choose Change my diary password, and use 12 or more letters and numbers.") : null,
      kind === PASSWORDS ? el("div", { className: "row" }, button("Change my diary password", () => changePassword(8)), backupButton()) : null,
      kind.hay && all.length ? field("Find", words) : null, list]);
    backTo = () => openTab(0);
  }
  function sendAll() {
    const who = N.calendarPerson(settings.calendar_person), linked = diary.data.birthdays.filter(b => b.link);
    let r = "done";
    for (const b of linked) r = N.calendarChange(JSON.stringify([null, C.calendarEntry(b, who)]));
    say(r === "error" ? "Talking Calendar could not be changed." : count(linked.length, "birthday") + (r === "done" ? " sent to Talking Calendar." : " will go in after you close Talking Calendar."));
  }
  function formPage(kind, rec) {
    let current = rec, extra = "";
    const f = kind.form(rec || {}, !rec, { now: () => current }), records = diary.data[kind.key];
    const same = (a, b) => Object.keys(b).every(k => a[k] === b[k]);
    // Keeps what is in the fields, also when you leave without pressing Save.
    const keep = () => {
      const now = diary.data && f.read();
      if (!now || (current && same(current, now))) return;
      const old = current ? { ...current } : null;
      if (current) Object.assign(current, now); else { current = now; records.push(now); }
      saveDiary();
      extra = kind.changed ? kind.changed(old, current) : "";
    };
    const back = () => { listPage(kind); };
    const save = () => {
      if (!f.read()) return say(kind.need);
      extra = ""; keep();
      const more = (kind.after ? kind.after(current) : "") + (f.yearWrong && f.yearWrong() ? " The year was not understood, so it was left out." : "") + extra;
      back();
      say("Saved " + kind.title(current) + "." + more);
    };
    const remove = () => {
      if (!current) { leave = null; back(); return say("Nothing was saved."); }
      const title = kind.title(current), old = current;
      ask("Delete " + title + "?", "This cannot be undone.", { text: "Delete it", click: () => {
        records.splice(records.indexOf(old), 1); saveDiary();
        if (kind.changed) kind.changed(old, null);
        back(); say("Deleted " + title + ".");
      } }, "Keep it", () => formPage(kind, old));
    };
    const first = f.parts[0].querySelector("input");
    show(rec ? kind.title(rec) : "New " + kind.one, [...f.parts, el("div", { className: "row" }, button("Save " + kind.one, save), button("Delete " + kind.one, remove),
      kind === NOTES ? button("Share this note", () => {
        const now = f.read();
        if (!now || !now.text.trim()) return say(kind.need);
        choosePerson("Share this note", "Share it", person => sendNew(person, now.name, now.text), () => formPage(kind, current));
      }) : null, button("Go back", back))], phone ? null : first);
    leave = keep; saveNow = save; backTo = back;
  }
  let saveNow = null;

  // ---- Shared notes: they travel by email, locked (shared.js) ----
  let shared = null;
  const sharedNotes = () => { if (!shared || shared.d !== diary.data.shared) shared = new SharedNotes.Shared(diary.data); return shared; };
  const toShared = () => openTab(7);
  // A page with a form. "done" gives false when something is still missing.
  function formOf(title, parts, yes, done, back) {
    const form = el("form", {}, ...parts, el("div", { className: "row" }, el("button", { type: "submit" }, yes), button("Go back", back)));
    form.onsubmit = async e => { e.preventDefault(); if (!busy) { busy = true; try { await done(); } catch (x) { if (diary.data) say(x.message); } finally { busy = false; } } };
    show(title, [form], phone ? null : form.querySelector("input, select, textarea"));
    backTo = back;
  }
  function withName(then) {
    if (sharedNotes().me) return then();
    const name = text("", { maxLength: 80 });
    formOf("Your name", [field("Your name, as the other person will see it", name)], "Go on", async () => {
      if (!name.value.trim()) return say("Type your name first.");
      await shared.start(name.value); saveDiary(); return then();
    }, toShared);
  }
  function choosePerson(title, yes, then, back) {
    if (!sharedNotes().people.length) return say("You are not connected with anybody yet. In Shared Notes, choose Connect with a person first.");
    if (shared.people.length === 1) return then(shared.people[0]);
    const who = pick(shared.people.map(p => [p.id, p.name + (p.email ? ", " + p.email : "")]), shared.people[0].id);
    formOf(title, [field("Person", who)], yes, () => then(shared.person(who.value)), back || toShared);
  }
  // Opens the email program. The locked words are copied too, in case it does not open.
  function mail(email, kind, locked, done) {
    const [subject, words] = SharedNotes.emailWords(kind, shared.me.name), body = words + "\n\n" + locked + "\n", to = email || "the other person";
    const copied = N.copyText ? N.copyText(body) : copy(body);
    let link = SharedNotes.mailto(email, subject, body);
    const paste = link.length > (platform === "windows" ? 1900 : 100000);
    if (paste) link = SharedNotes.mailto(email, subject, "");
    const opened = N.openMail ? N.openMail(link) : false;
    const byHand = copied ? "the locked message is copied, and you can paste it into an email to " + to + "." : "the locked message could not be copied.";
    say(done + " " + (!opened ? "No email program could be opened, but " + byHand
      : paste && copied ? "It is too long to put in the email by itself, so it is copied. Paste it into the email that opens, then send it to " + to + "."
      : "Your email program is opening. Send it from there. " + (copied ? "If it does not open, paste it into an email to " + to + ". It is copied." : "")));
  }
  function sharedPage() {
    if (leave) { const f = leave; leave = null; f(); }
    const s = sharedNotes(), list = [...s.notes].reverse(), fresh = list.filter(n => n.new).length;
    show("Shared Notes", [el("p", {}, list.length ? count(list.length, "note") + ", " + fresh + " new." : "No shared notes yet." + (s.people.length ? "" : " First choose Connect with a person. Help tells you how it works.")),
      el("div", { className: "row" }, button("New shared note", newShared), button("Bring in an email", bringIn), button("Connect with a person", connectPage), button("People", peoplePage), button("Help", helpPage)),
      el("ul", { className: "list" }, ...list.map(n => el("li", {}, button(s.title(n), () => sharedNote(n)))))]);
    backTo = () => openTab(0);
  }
  function sharedNote(note, message) {
    const s = sharedNotes();
    if (note.new) { note.new = false; saveDiary(); }
    const adding = area(note.draft);
    const keep = () => { if (diary.data && note.draft !== adding.value) { note.draft = adding.value; saveDiary(); } };
    const send = () => working(async () => {
      s.add(note, adding.value); note.draft = adding.value = "";
      const locked = await s.pack(note);
      note.sent = true;
      if (!await saveDiary() || !diary.data) return;
      sharedNote(note);
      mail(s.person(note.with).email, "note", locked, "The note is locked and ready.");
    });
    const parts = s.parts(note);
    show(note.name + ", with " + s.nameOf(note.with), [
      ...(parts.length ? parts.flatMap(p => [el("h2", {}, s.who(p)), el("div", { className: "page" }, p.text)]) : [el("p", {}, "This note is empty now.")]),
      field("Add to the note", adding),
      el("div", { className: "row" }, button("Send by email", send), button("Change my words", () => changeWords(note)),
        button("Delete note", () => ask("Delete " + note.name + "?", "It goes away from this diary. The other person keeps their copy.", { text: "Delete it", click: () => { s.delete(note); saveDiary(); toShared(); say("Deleted " + note.name + "."); } }, "Keep it", () => sharedNote(note))),
        button("Go back", toShared))]);
    leave = keep; saveNow = () => { keep(); say("Saved."); }; backTo = toShared;
    if (message) say(message);
  }
  function changeWords(note) {
    const s = sharedNotes(), mine = s.myParts(note), back = () => sharedNote(note);
    if (!mine.length) return say("You have not written in this note yet.");
    const which = pick(mine.map((p, i) => [i, p.text.replace(/\s+/g, " ").slice(0, 60)]), mine.length - 1), words = area(mine[mine.length - 1].text);
    which.onchange = () => { words.value = mine[which.value].text; };
    formOf("Change my words", [mine.length > 1 ? field("Which words", which) : null, field("My words. Empty takes them away", words)].filter(Boolean), "Save", () => {
      s.change(note, mine[which.value], words.value); saveDiary();
      sharedNote(note, "Saved. Choose Send by email, so that " + s.nameOf(note.with) + " gets the change.");
    }, back);
  }
  // A new note, also a copy of one from the Notes tab. "make" gives the name and the words.
  async function sendNew(person, name, words) {
    const s = sharedNotes(), note = s.newNote(person.id, name, words), locked = await s.pack(note);
    note.sent = true;
    if (!await saveDiary() || !diary.data) return;
    openTab(7); sharedNote(note);
    mail(person.email, "note", locked, "The note is locked and ready.");
  }
  function newShared() {
    choosePerson("New shared note", "Write it", person => {
      const name = text("", { maxLength: 80 }), words = area("");
      formOf("New shared note with " + person.name, [field("Name of the note", name), field("Note", words)], "Send by email", () => words.value.trim() ? sendNew(person, name.value, words.value) : say("Write something first."), toShared);
    });
  }
  function connectPage() {
    withName(() => {
      const email = text("", { type: "email" });
      formOf("Connect with a person", [field("Their email address", email)], "Make the email", () => {
        toShared(); mail(email.value.trim(), "hello", shared.hello(), "When they answer, copy their email and choose Bring in an email.");
      }, toShared);
    });
  }
  // What was copied, if it is an email from somebody else. If not, a place to paste it.
  async function bringIn() {
    sharedNotes();
    const copied = N.clipboard ? N.clipboard() : "";
    if (SharedNotes.hasMessage(copied)) try { if (await take(copied, true)) return; } catch (e) { return say(e.message); }
    const words = area("");
    formOf("Bring in an email", [field("Paste the whole email here", words)], "Bring it in", () => take(words.value, false), toShared);
  }
  // True when there was something in it from somebody else.
  async function take(words, quiet) {
    const s = sharedNotes(), all = await SharedNotes.findMessages(words), theirs = all.filter(m => !s.me || m.from !== s.me.id);
    if (!theirs.length) { if (!quiet) say("That is an email you made yourself. Copy the one the other person sent you."); return false; }
    const hello = theirs.find(m => m.t === "hello" && !s.person(m.from));
    if (hello) { meet(hello, theirs.filter(m => m.t === "note")); return true; }
    const notes = theirs.filter(m => m.t === "note");
    if (!notes.length) { toShared(); say("You are already connected with " + s.nameOf(theirs[0].from) + "."); return true; }
    if (!s.me) throw new Error("You are not connected with this person yet. Choose Connect with a person first.");
    await takeNotes(notes);
    return true;
  }
  async function takeNotes(messages) {
    let note = null, fresh = 0;
    for (const m of messages) { const r = await shared.bringIn(m); note = r.note; fresh += r.fresh; }
    saveDiary(); toShared();
    sharedNote(note, fresh ? count(fresh, "new part") + "." : "Nothing new. You already had all of it.");
  }
  function meet(m, notes) {
    ask("Connect with " + m.name + "?", m.name + " wants to share notes with you.", { text: "Connect", click: () => withName(() => {
      const email = text("", { type: "email" });
      formOf("Email address of " + m.name, [field("Their email address", email)], "Save", async () => {
        const p = await shared.connect(m, email.value);
        saveDiary(); toShared();
        if (m.re !== shared.me.id) return mail(p.email, "hello", shared.hello(p.id), p.name + " is added. Now send your answer, so that they can add you.");
        if (notes.length) return takeNotes(notes);
        say("You are connected with " + p.name + ". Now you can share notes.");
      }, toShared);
    }) }, "Not now", toShared);
  }
  function peoplePage() {
    choosePerson("People", "Open", async p => {
      const s = shared, email = text(p.email, { type: "email" }), number = await s.checkNumber(p);
      formOf(p.name, [el("p", {}, "Check number: " + number + ". If you call each other and it is the same for both of you, nobody changed the emails on the way."), field("Their email address", email),
        el("div", { className: "row" }, button("Send my connection email again", () => { p.email = email.value.trim(); saveDiary(); mail(p.email, "hello", s.hello(p.id), ""); }),
          button("Remove this person", () => ask("Remove " + p.name + "?", "All the notes you share with them go away from this diary. They keep their own copies.", { text: "Remove", click: () => { s.disconnect(p); saveDiary(); toShared(); say("Removed " + p.name + "."); } }, "Keep", toShared)))],
      "Save", () => { p.email = email.value.trim(); saveDiary(); toShared(); say("Saved " + p.name + "."); }, toShared);
    });
  }

  // ---- Settings ----
  function settingsPage() {
    const s = settings, changed = () => saveSettings();
    const bind = (c, key, then) => { c.box.onchange = () => { s[key] = c.box.checked; changed(); if (then) then(); }; return c.label; };
    const time = el("input", { type: "time", value: String(s.hour).padStart(2, "0") + ":" + String(s.minute).padStart(2, "0") });
    time.onchange = () => { if (!time.value) return; [s.hour, s.minute] = time.value.split(":").map(Number); changed(); };
    const size = pick([[0, "Normal"], [1, "Large"], [2, "Very large"]], s.size); size.onchange = () => { s.size = +size.value; changed(); look(); };
    const auto = pick([[0, "Never"], [5, "After 5 minutes"], [10, "After 10 minutes"], [30, "After 30 minutes"]], s.lock_minutes); auto.onchange = () => { s.lock_minutes = +auto.value; changed(); };
    let who = null;
    if (N.calendarPeople) {
      const people = JSON.parse(N.calendarPeople());
      who = pick(people.length ? people.map(p => [p, p]) : [["", "The first person who signs in"]], N.calendarPerson(s.calendar_person));
      who.onchange = () => {
        const was = N.calendarPerson(s.calendar_person); s.calendar_person = who.value; changed();
        for (const b of diary.data.birthdays) if (b.link) N.calendarChange(JSON.stringify([C.calendarEntry(b, was), C.calendarEntry(b, who.value)]));
      };
    }
    show("Settings", [
      bind(check("The voice welcomes me when I open my diary", s.welcome), "welcome"),
      bind(check("Daily reminder", s.reminder), "reminder"), field("Reminder time", time),
      field("Size of the words", size), bind(check("High contrast colors", s.contrast), "contrast", look),
      field("Lock by itself when not used", auto), who ? field("Whose Talking Calendar gets the birthdays", who) : null,
      el("div", { className: "row" }, N.remindNow ? button("Show me the reminder now", () => N.remindNow()) : null, button("Change my password", () => changePassword(4)), backupButton()),
      el("p", {}, range()),
      el("div", { className: "row" }, button("Add four more years", moreYears), button("Help", helpPage))]);
  }
  function changePassword(from) {
    const back = () => openTab(from);
    const f = passwordForm("Save the new password", async password => { await diary.changePassword(password); back(); say("Your new password is saved. Your recovery code stays the same."); });
    show("Change my password", [f.form, button("Go back", back)]);
    backTo = back;
  }
  function moreYears() {
    ask("Add four more years?", range(), { text: "Add them", click: () => { diary.data.years += 4; saveDiary(); openTab(4); say(range()); } }, "Not now", () => openTab(4));
  }
  function look() { document.body.className = "size" + settings.size + (settings.contrast ? " contrast" : ""); }

  function helpPage() {
    const p = (title, ...lines) => [el("h2", {}, title), ...lines.map(l => el("p", {}, l))];
    const from = tab;
    show("Keeper Keyring help", [
      ...p("Your diary", "There is one page for every day, from January 1, 2027 to December 31, 2030. At the top of every page are the date and a famous quote of the day. Everything is saved by itself as you write."),
      ...(phone ? [] : p("Keys", "Alt 1 to Alt 9: Diary, Notes, Contacts, Birthdays, Settings, Library, Reading Log, Shared Notes, Passwords.", "Alt Page Down and Alt Page Up: next day and previous day.", "Control T: today. Control G: go to a date. Control F: find words in your pages, or find a password in the Passwords tab.", "F2: hear the date and the quote. Control S: save now. Control L: lock. F1: this help. Escape: go back.")),
      ...p("Library", "Every page you write on goes into the Library by itself, on a shelf for its month."),
      ...p("Reading Log", "List the books you read, when you started and finished them, and what you thought."),
      ...p("Shared Notes", "Here you and another person can send notes back and forth, and add to each other's notes. They travel by email, and they are locked, so only the two of you can read them. Nothing else in your diary is ever shared.",
        "First connect, once for each person. Choose Connect with a person, and send the email that opens. The other person copies that email, chooses Bring in an email in their Keeper Keyring, and sends you an email back. Copy that one, and choose Bring in an email.",
        "To write to them, choose New shared note. To share a note you already have, open it in the Notes tab and choose Share this note. That sends a copy, and your own note stays as it is.",
        "When a note comes by email, copy the whole email, and choose Bring in an email. Type under Add to the note, and choose Send by email. If you both add at the same time, both parts are kept.",
        "Send by email opens your email program, and you send it from there. The locked note is also copied, so you can paste it into an email yourself.",
        "You can change or take away your own words, but not the other person's. They see the change when they bring in your next email.",
        "A diary on your phone and a diary on your computer count as two people. You can connect them with each other too."),
      ...p("Passwords", "Keep your passwords for everything here: what each one is for, your user name or email, the password, the website, and any notes. They are locked in the diary with everything else, and they are never sent anywhere.",
        "The password is hidden. Choose Show the password to see it, or to read it letter by letter with a screen reader.",
        "Copy password copies it, so you can paste it where you sign in. " + (phone ? "After two minutes it is taken off the clipboard, but a phone only allows that when you come back to Keeper Keyring." : "After two minutes, or when you close Keeper Keyring, it is taken off the clipboard again. If your computer remembers everything you copy, it may still keep it."),
        "Make a strong password puts a new one in the password field. Save it here, and change it on the website too.",
        "When you change a password, the earlier one is kept. Older passwords shows up to ten of them.",
        "Anyone who knows your diary password or your recovery code can read all of these, so choose a long diary password. Twelve or more letters and numbers is good. If yours is short, this tab tells you.",
        "Save a backup copy puts a locked copy of your whole diary where you choose. If the " + (phone ? "phone is lost or the app is removed" : "computer breaks") + ", your passwords are not lost. Make a new copy now and then. To use it on a new computer or phone, choose I have a backup copy on the first page, and type the password the diary had when you made the copy."),
      ...p("Birthdays", phone ? "Another app's files cannot be reached on a phone, so birthdays do not go into Talking Calendar by themselves. Use the button Add it to my phone's calendar. If Talking Calendar merges your Google Calendar, it gets them from there." : "Birthdays go into Talking Calendar, which reminds you the day before, on the day, or both. Names and dates sent there can be read without your diary password."),
      ...p("Daily reminder", phone ? "Once a day a notification comes across the top of your phone, and TalkBack can read it. Allow notifications when the phone asks." : "Once a day a message goes across the top of the screen, with a chime, and it is spoken.", "It starts on January 1, 2027, and does not come if you have already written that day."),
      ...p("Your password", "Your words are scrambled on this " + (phone ? "phone" : "computer") + ". Without the password or the recovery code, nobody can open the diary, not even the people who made it.", "This diary is separate from a diary on your other computers or phones."),
      el("p", {}, "Copyright 2026 Carol and Josh (jhdrummer3). Free software, AGPL 3.0 or later."),
      button("Go back", () => openTab(from))]);
    backTo = () => openTab(from);
  }

  // ---- Keys, time, and leaving ----
  function used() { lastUsed = Date.now(); }
  function checkLock() {
    if (N.calendarRun) N.calendarRun();
    uncopy();
    if (diary.data && settings.lock_minutes && Date.now() - lastUsed >= settings.lock_minutes * 60000)
      lock("Your diary was not used for " + settings.lock_minutes + " minutes, so it is locked. Everything is saved.");
  }
  document.addEventListener("pointerdown", e => {
    used();
    if (e.target === $("status")) $("status").textContent = "";      // touching the message takes it away, so it covers no buttons
  }, true);
  document.addEventListener("focusin", used, true);
  document.addEventListener("keydown", e => {
    used();
    if (!diary.data || $("tabs").hidden) return;
    const k = e.key, ctrl = e.ctrlKey && !e.altKey, alt = e.altKey && !e.ctrlKey;
    let act = null;
    if (alt && /^[1-9]$/.test(k)) act = () => openTab(k - 1);
    else if (alt && k === "PageDown" && tab === 0) act = () => turn(1);
    else if (alt && k === "PageUp" && tab === 0) act = () => turn(-1);
    else if (ctrl) act = { t: goToday, g: datePage, f: findPage, l: () => lock(), s: () => { if (leave && backTo && saveNow && tab !== 0) saveNow(); else { flush(); say("Saved."); } } }[k.toLowerCase()];
    else if (k === "F1") act = helpPage;
    else if (k === "F2" && tab === 0) act = () => { const [w, who] = C.quoteFor(day); say([C.longDate(day) + ".", ...diary.birthdaysOn(day), "Famous quote of the day: " + w + " " + who].join(" ")); };
    else if (k === "Escape" && backTo) act = backTo;
    if (act) { e.preventDefault(); act(); }
  });
  setInterval(checkLock, 15000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) checkLock(); });
  // Called when the window closes or the phone app goes away. The promise ends when all is saved.
  window.appPause = async () => { flush(); if (!phone) uncopy(true); try { await diary.saving; } catch (e) { /* already told */ } return true; };
  // The phone's Back button. True when there was somewhere to go back to.
  window.appBack = () => { if (backTo) { backTo(); return true; } return false; };

  look();
  lockedPage();
})();
