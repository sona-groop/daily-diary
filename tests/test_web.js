// Tests the Windows and Android core against the Linux one: node tests/test_web.js
// PYTHON names a python3 with the cryptography module.
"use strict";
const assert = require("assert"), fs = require("fs"), os = require("os"), path = require("path"), { execFileSync } = require("child_process");
const C = require("../www/diary.js"), S = require("../www/shared.js"), calendar = require("../windows/app/calendar.js");
const T = fs.mkdtempSync(path.join(os.tmpdir(), "ddweb-"));
const py = (...a) => JSON.parse(execFileSync(process.env.PYTHON || "python3", [path.join(__dirname, "web_pair.py"), ...a], { encoding: "utf8" }));
const store = f => ({ load: () => fs.existsSync(f) ? fs.readFileSync(f, "utf8") : null, save: t => fs.writeFileSync(f, t) });
const rejects = (p, name) => assert.rejects(p, e => e.name === name);
(async () => {
  // The scrypt test vector of RFC 7914 (N = 16384, r = 8, p = 1), first 32 bytes.
  const v = await C.scrypt(Buffer.from("pleaseletmein"), Buffer.from("SodiumChloride"), 16384);
  assert.equal(Buffer.from(v).toString("hex"), "7023bdcb3afd7348461c06cd81fd38ebfda8fbba904f8e3ea9b543f6545da1f2");

  // A diary made on Linux opens here, and the other way around.
  const f = path.join(T, "linux.json"), linux = py("make", f), d = new C.Diary(store(f));
  await rejects(d.unlock("wrong"), "wrong"); assert.equal(d.data, null);
  await d.unlock("Rosé garden"); assert.equal(d.page("2027-01-01"), "Snow \u2603 today");
  await d.unlock(linux.code.replace(/ /g, "-"), "recovery");
  await d.changePassword("tulip"); d.setPage("2027-01-02", "Caf\u00e9"); await d.save();
  const back = py("read", f, "tulip"); assert.equal(back.pages["2027-01-02"], "Caf\u00e9"); assert.deepEqual(back.books, []);
  linux.quotes.forEach((q, i) => assert.deepEqual(C.quoteFor(C.addDays("2027-01-01", i)), q));
  assert.equal(d.lastDay, linux.last); assert.equal(d.lastDay, "2030-12-31");
  assert.deepEqual(C.calendarEntry({ name: "Joe  Ray", month: 2, day: 29, year: 1960, warn: "both" }, "Carol", 2027), linux.entry);

  // Passwords, kept the same way as on Linux
  for (let i = 0; i < 200; i++) assert.match(C.strongPassword(), /^(?=.*[a-z])(?=.*[A-Z])(?=.*[2-9])(?=.*[!@#*-])[^lI1O0]{16}$/);
  const bank = { name: "Bank", user: "", password: "one", site: "", about: "", old: [] }; assert.deepEqual(C.olderPasswords(null, "x"), []); assert.equal(C.olderPasswords(bank, "one"), bank.old);
  for (let i = 0; i < 14; i++) { bank.old = C.olderPasswords(bank, "p" + i); bank.password = "p" + i; }
  assert.equal(bank.old.length, 10); assert.deepEqual(bank.old[0], { password: "p12", until: C.today() });
  d.data.passwords.push(bank); await d.save(); assert.deepEqual(py("read", f, "tulip").passwords, [bank]); assert.ok(!fs.readFileSync(f, "utf8").includes("Bank"));

  // A backup copy from Linux comes in here, but never over a diary
  const copy = fs.readFileSync(f, "utf8"), h = new C.Diary(store(path.join(T, "new.json")));
  assert.throws(() => d.restore(copy)); for (const bad of ["?", "[]", '{"app":"daily-diary"}']) assert.equal(h.restore(bad), false); assert.equal(h.exists(), false);
  assert.ok(h.restore(copy)); await h.unlock("tulip"); assert.equal(h.data.passwords[0].name, "Bank"); assert.equal(h.short, true); await h.changePassword("a long tulip garden"); assert.equal(h.short, false);

  // A new one here
  const g = path.join(T, "web.json"), e = new C.Diary(store(g)), code = await e.create("rose");
  assert.match(code, /^(\d{4} ){4}\d{4}$/); await assert.rejects(e.create("again"));
  assert.equal(e.clamp("2020-05-05"), "2027-01-01"); assert.equal(e.clamp("2040-05-05"), "2030-12-31");
  e.setPage("2027-01-01", "My secret"); e.setPage("2027-02-01", "Rain"); e.save(); e.setPage("2027-01-05", "last one"); await e.save();
  assert.ok(!fs.readFileSync(g, "utf8").includes("secret"));
  assert.equal(py("read", g, "rose").pages["2027-01-05"], "last one");
  assert.deepEqual(e.find("SECRET january").map(p => p.day), ["2027-01-01"]); assert.equal(e.find().length, 3);
  e.setPage("2027-01-01", " "); assert.equal(e.find().length, 2);
  e.data.birthdays = [{ name: "Ann", month: 2, day: 29, year: 2000 }];
  assert.deepEqual(e.birthdaysOn("2027-02-28"), ["Today is Ann's birthday, turning 27."]); assert.equal(e.birthdaysOn("2028-02-28").length, 0);
  fs.writeFileSync(g, "nonsense"); await rejects(new C.Diary(store(g)).unlock("rose"), "damaged");

  // Shared notes, back and forth with the Linux version
  const a = new S.Shared(e.data), side = path.join(T, "side.json"); await a.start("  Ann  "); assert.equal(a.me.name, "Ann");
  const first = py("shared", side, a.hello(), ""), [hi] = await S.findMessages("> " + first.hello.replace(/\n/g, "\r\n> ") + "\nregards");
  assert.equal(hi.re, a.me.id); const zoe = await a.connect(hi, "z@example.org"); assert.equal(zoe.name, "Zo\u00eb"); assert.equal(await a.checkNumber(zoe), first.number);
  const n1 = a.newNote(zoe.id, "", "Caf\u00e9\nat noon"); assert.equal(n1.name, "Caf\u00e9 at noon"); assert.match(a.title(n1), /with Zo\u00eb, not emailed yet$/);
  const two = py("shared", side, "", await a.pack(n1)); assert.equal(two.fresh, 1); assert.match(two.read, /^Ann, .* [AP]M:\nCaf\u00e9\nat noon/); n1.sent = true;
  a.add(n1, "And tea"); const r = await a.bringIn((await S.findMessages(two.note))[0]);
  assert.equal(r.note, n1); assert.equal(r.fresh, 1); assert.equal(n1.sent, false); assert.deepEqual(new Set(a.parts(n1).map(p => p.text)), new Set(["Caf\u00e9\nat noon", "And tea", "From Linux \u2603"]));
  assert.equal((await a.bringIn((await S.findMessages(two.note))[0])).fresh, 0); assert.equal(n1.parts.length, 3);
  const linuxPart = n1.parts.find(p => p.by === zoe.id); linuxPart.text = "Forged"; linuxPart.rev = 9;
  a.change(n1, n1.parts[0], "Caf\u00e9 at one"); const three = py("shared", side, "", await a.pack(n1)); assert.equal(three.fresh, 2); assert.ok(!three.read.includes("Forged") && three.read.includes("at one"));
  const eve = new S.Shared({}); await eve.start("Eve"); await rejects(eve.bringIn((await S.findMessages(two.note))[0]), "problem");
  for (const bad of ["", "hello", two.note.slice(0, 90), "[KEEPER KEYRING START]abcd[KEEPER KEYRING END]"]) await rejects(S.findMessages(bad), "problem");
  assert.equal(S.mailto("a@b.org", "A b", "x+/=\ny"), "mailto:a@b.org?subject=A%20b&body=x%2B%2F%3D%0D%0Ay");

  // Talking Calendar
  const tc = path.join(T, "tc"), mine = "7\t2026-12-30\t09:00\tonce\t0\t0\t0\tDentist"; fs.mkdirSync(path.join(tc, "players", "Mary_Ann"), { recursive: true });
  fs.writeFileSync(path.join(tc, "players.txt"), "# x\nMary Ann\t\nBob\tabc\n"); fs.writeFileSync(path.join(tc, "last-player.txt"), "Mary Ann");
  const file = path.join(tc, "players", "Mary_Ann", "reminders.txt"); fs.writeFileSync(file, "# head\n" + mine + "\n");
  const cal = calendar(tc, path.join(T, "queue.json")), who = cal.person(""); assert.equal(who, "Mary Ann"); assert.equal(cal.person("Bob"), "Bob");
  const joe = C.calendarEntry({ name: "Joe", month: 3, day: 5, year: 0, warn: "both" }, who, 2027), rows = () => fs.readFileSync(file, "utf8").trim().split("\n").slice(1);
  assert.ok(cal.change(null, joe)); assert.ok(cal.change(null, joe));
  assert.deepEqual(rows().slice(1).map(r => r.split("\t").slice(1).join("|")), ["2027-03-05|allday|yearly|1440|0|0|Joe's birthday", "2027-03-05|allday|yearly|0|0|0|Joe's birthday"]);
  const n = new Date(); fs.writeFileSync(path.join(tc, "running.txt"), String(Math.floor((Date.now() - n.getTimezoneOffset() * 60000) / 60000)));
  assert.equal(cal.change(joe, null), false); assert.equal(rows().length, 3);
  fs.unlinkSync(path.join(tc, "running.txt")); assert.ok(cal.run()); assert.deepEqual(rows(), [mine]);
  fs.rmSync(T, { recursive: true }); console.log("WEB CORE TESTS PASSED");
})().catch(e => { console.error(e); process.exit(1); });
