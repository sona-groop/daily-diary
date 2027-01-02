// Runs the real Windows program (windows/app + www) on a hidden screen and uses it.
// Started by tests/windows_check.sh with private folders. Sound is muted.
"use strict";
const { app, BrowserWindow, screen, shell, clipboard } = require("electron"), fs = require("fs"), path = require("path"), assert = require("assert");
app.commandLine.appendSwitch("mute-audio");
const remind = process.argv.includes("--remind") || process.argv.includes("--remind-now");
// A pretend date before the diary begins, so the tests do not depend on the real one.
const december = `(() => { const D = Date, off = new D(2026, 11, 26, 20, 30) - new D(); globalThis.Date = class extends D { constructor(...a) { if (a.length) super(...a); else super(D.now() + off); } static now() { return D.now() + off; } }; })()`;
if (process.env.DD_QUIET) (0, eval)(december);
require(path.join(process.env.DD_APP, "main.js"));
const data = path.join(app.getPath("appData")), pics = process.env.DD_PICS, wait = ms => new Promise(r => setTimeout(r, ms));
const errors = [], links = [];
shell.openExternal = async link => { links.push(link); };      // no real email program
const friend = async () => { const { execFileSync } = require("child_process"), a = execFileSync("python3", [path.join(__dirname, "pretend_friend.py"), path.join(data, "friend.json"), links.pop()], { encoding: "utf8" }); await clipboard.writeText(a); };
app.on("web-contents-created", (_e, c) => c.on("console-message", e => { if (["error", "warning"].includes(e.level)) errors.push(e.message); }));
(async () => {
  await app.whenReady(); await wait(1500);
  const win = BrowserWindow.getAllWindows()[0], js = code => win.webContents.executeJavaScript(code);
  const pic = async n => fs.writeFileSync(path.join(pics, n + ".png"), (await win.webContents.capturePage()).toPNG());
  if (remind) {
    if (process.env.DD_QUIET) throw new Error("the reminder came too early");
    const b = win.getBounds(), left = await js("document.getElementById('words').getBoundingClientRect().left");
    await pic("banner"); await wait(1500);
    assert.ok(await js("document.getElementById('words').getBoundingClientRect().left") < left - 50, "it moves");
    assert.ok(Math.abs(b.width - screen.getPrimaryDisplay().bounds.width) < 6); assert.equal(b.y, 0);
    assert.equal(win.isFocusable(), false); assert.ok(win.isAlwaysOnTop()); assert.deepEqual(errors, []);
    console.log("REMINDER TEST PASSED"); return app.exit(0);
  }
  const key = async (k, ...modifiers) => { win.webContents.sendInputEvent({ type: "keyDown", keyCode: k, modifiers }); if ((k.length === 1 || k === "Return") && !modifiers.length) win.webContents.sendInputEvent({ type: "char", keyCode: k === "Return" ? "\u000d" : k }); win.webContents.sendInputEvent({ type: "keyUp", keyCode: k, modifiers }); await wait(120); };
  const type = async t => { await win.webContents.insertText(t); await wait(80); };
  const title = () => js("document.title"), body = () => js("document.body.innerText"), status = async () => { await wait(250); return js("document.getElementById('status').textContent"); };
  const focus = () => js("(e => e.tagName + ' ' + (e.getAttribute('aria-label') || (e.labels && e.labels[0] ? e.labels[0].textContent : '') || e.textContent).slice(0, 60))(document.activeElement)");
  const press = async t => { assert.ok(await js(`(b => b && (b.focus(), b.click(), true))([...document.querySelectorAll("button")].find(b => b.textContent.startsWith(${JSON.stringify(t)})))`), "button " + t); await wait(200); };
  const until = async (f, what) => { for (let i = 0; i < 60; i++) { if (await f()) return; await wait(150); } throw new Error("never: " + what + "; now " + await title() + " / " + await status()); };
  // Every control has a name, and nothing goes past the side of the window.
  const checkPage = async where => {
    const bad = await js(`[...document.querySelectorAll("button,input,select,textarea")].filter(e => e.offsetParent && !(e.getAttribute("aria-label") || (e.labels && e.labels.length) || e.textContent.trim())).map(e => e.outerHTML)`);
    assert.deepEqual(bad, [], where); assert.ok(await js("document.documentElement.scrollWidth <= innerWidth + 1"), where + " fits"); assert.equal(await js("document.querySelectorAll('h1').length"), 1, where);
  };
  win.focus();
  assert.match(await title(), /^Make your diary/); await checkPage("make"); await pic("w1-make");
  await js("document.querySelector('input').focus()");
  await type("abc"); await key("Tab"); await type("abc"); await key("Return"); assert.match(await status(), /too short/);
  await js("document.querySelector('input').value = ''"); await type("rose"); await key("Tab"); await type("rose"); await key("Return");
  await until(async () => /^Your recovery code/.test(await title()), "code"); await pic("w2-code");
  const code = await js("document.querySelector('.code').textContent"); assert.match(code, /^(\d{4} ){4}\d{4}$/);
  // From here on it is March 10, 2027.
  const march = `(() => { const D = Date, off = new D(2027, 2, 10, 20, 30) - new D(); window.Date = class extends D { constructor(...a) { if (a.length) super(...a); else super(D.now() + off); } static now() { return D.now() + off; } }; })()`;
  await js(december); await press("I have kept it"); await until(async () => /^Friday, January 1, 2027/.test(await title()), "first page"); assert.match(await status(), /Your diary begins on Friday, January 1, 2027/);
  await key("PageUp", "alt"); assert.match(await status(), /first page/);
  await js(march); await key("T", "control"); assert.match(await title(), /^Wednesday, March 10, 2027/);
  assert.match(await focus(), /^TEXTAREA Diary page for Wednesday, March 10, 2027/); assert.match(await body(), /Famous quote of the day: “.+” \w/);
  assert.ok(await js("document.querySelector('textarea').offsetWidth > 700"), "wide writing box"); await type("Today I made cookies."); await wait(1500); await checkPage("day"); await pic("w3-day");
  assert.equal(JSON.parse(fs.readFileSync(data + "/DailyDiary/settings.json")).last_written, "2027-03-10");
  await key("PageDown", "alt"); assert.match(await title(), /^Thursday, March 11/); await type("Second page");
  await key("6", "alt"); assert.match(await body(), /written on 2 pages/); assert.equal(await status(), ""); await checkPage("library"); await pic("w4-library");
  await key("F", "control"); await type("cookies"); await key("Return"); assert.match(await status(), /1 page found/); assert.match(await focus(), /BUTTON Wednesday, March 10, 2027: Today I made/);
  await key("Return"); await wait(200); assert.match(await body(), /Today I made cookies/); await press("Open this page"); assert.match(await focus(), /TEXTAREA/);
  await key("2", "alt"); await press("New note"); assert.match(await focus(), /^INPUT Name of the note/); await type("Shopping"); await key("Tab"); await type("Milk"); await checkPage("note"); await key("S", "control"); assert.match(await status(), /Saved Shopping/);
  await press("New note"); await type("Left without saving"); await key("3", "alt"); await key("2", "alt"); assert.match(await body(), /2 notes\./);
  await press("Left without"); await press("Delete note"); assert.match(await focus(), /BUTTON Keep it/); await press("Delete it"); assert.match(await status(), /Deleted Left/);
  await key("3", "alt"); await press("New contact"); await type("Mary Smith"); await checkPage("contact"); await press("Save contact"); assert.match(await status(), /Saved Mary Smith/);
  // Birthdays, into Talking Calendar
  const tc = data + "/SonaGroop/TalkingCalendar", list = tc + "/players/Carol/reminders.txt"; fs.mkdirSync(tc, { recursive: true }); fs.writeFileSync(tc + "/players.txt", "Carol\t\n");
  await key("4", "alt"); await press("New birthday"); await type("Joe"); await js("[...document.querySelectorAll('label')].find(l => /Year born/.test(l.textContent)).querySelector('input').focus()"); await type("1960"); await checkPage("birthday"); await pic("w5-birthday");
  await press("Save birthday"); assert.match(await status(), /Saved Joe, March 10\. Talking Calendar will remind you/);
  assert.equal(fs.readFileSync(list, "utf8").match(/\t2027-03-10\tallday\tyearly\t(1440|0)\t0\t0\tJoe's birthday, born 1960\n/g).length, 2);
  await key("1", "alt"); assert.match(await body(), /Today is Joe's birthday, turning 67/);
  await key("4", "alt"); await press("Joe"); await press("Delete birthday"); await press("Delete it"); assert.ok(!/Joe/.test(fs.readFileSync(list, "utf8")));
  await key("7", "alt"); await press("New book"); await type("Heidi"); await js("document.querySelectorAll('input[type=checkbox]')[1].click()"); await checkPage("book"); await pic("w6-book"); await press("Save book"); assert.match(await status(), /Heidi, finished March 10, 2027\. That is 1 book finished in 2027/);
  // Shared notes, with a pretend Carol
  const long = "Josh wants milk", at = async (t, what) => until(async () => (await title()).startsWith(t), what || t);
  await key("8", "alt"); assert.match(await body(), /First choose Connect/); await checkPage("shared"); await press("Connect with"); await type("Josh"); await key("Return"); await at("Connect with a person");
  await checkPage("connect"); await type("carol@example.org"); await key("Return"); await until(() => links.length, "connection email"); assert.match(await status(), /email program is opening/); await friend();
  await press("Bring in"); await at("Connect with Carol?"); await press("Connect"); await at("Email address of Carol"); await js("document.querySelector('input').focus()"); await type("carol@example.org"); await key("Return"); await until(async () => /connected with Carol/.test(await status()), "connected");
  await press("New shared note"); await at("New shared note with Carol"); await type("Food"); await key("Tab"); await type(long); await checkPage("new shared"); await press("Send by email"); await until(() => links.length, "note email"); await at("Food, with Carol");
  // Long notes do not fit in a Windows link, so they are pasted: the copied text is what Carol gets.
  const viaClipboard = async () => { const l = links.pop(); links.push(l.includes("KEEPER") ? l : "mailto:carol@example.org?body=" + encodeURIComponent(await clipboard.readText())); await friend(); };
  await viaClipboard(); await press("Go back"); await press("Bring in"); await until(async () => /1 new part/.test(await status()), "answer"); assert.match(await body(), /Carol says eggs/); await checkPage("shared note"); await pic("w9-shared");
  await js("document.querySelector('textarea').focus()"); await type("And tea. ".repeat(120)); await press("Send by email"); await until(() => links.length, "third email"); assert.match(await status(), /too long .* Paste it/); await viaClipboard();
  assert.equal(JSON.parse(fs.readFileSync(path.join(data, "friend.json"))).shared.notes[0].parts.length, 4);
  await press("Change my words"); await checkPage("change"); await press("Go back"); await press("Go back"); await press("People"); await at("Carol"); assert.match(await body(), /Check number: \d{4} \d{4} \d{4}\./); await checkPage("person");
  await key("2", "alt"); await press("Shopping"); await press("Share this note"); await at("Shopping, with Carol"); await until(() => links.length, "a note from Notes"); links.pop();
  await clipboard.writeText("nothing"); await key("8", "alt"); await press("Bring in"); await at("Bring in an email"); await checkPage("paste"); await type("hello"); await press("Bring it in"); assert.match(await status(), /no whole Keeper Keyring message/);
  fs.unlinkSync(path.join(data, "friend.json"));
  // Passwords
  const find = label => js(`[...document.querySelectorAll('label')].find(l => l.textContent.startsWith(${JSON.stringify(label)})).querySelector('input,textarea').focus()`);
  await key("9", "alt"); await press("New password"); assert.match(await focus(), /^INPUT What it is for/); await type("Bank"); await key("Tab"); await type("carol"); await key("Tab"); await type("first-pass"); await checkPage("password"); await pic("w10-password");
  assert.equal(await js("document.activeElement.type"), "password"); await press("Copy password"); assert.match(await status(), /Password copied/); assert.equal(await clipboard.readText(), "first-pass");
  await press("Save password"); assert.match(await status(), /Saved Bank, carol/);
  await press("Bank"); await press("Older passwords"); assert.match(await status(), /no older passwords/); await press("Make a strong password"); await press("Older passwords"); await at("Older passwords for Bank, carol"); await checkPage("older");
  assert.equal(await js("document.querySelector('main input').value"), "first-pass"); await press("Go back"); assert.match(await js("document.querySelector('input[type=password]').value"), /^.{16}$/);
  await key("9", "alt"); await press("New password"); await type("Netflix"); await find("Password"); await type("movie-night"); await key("9", "alt"); assert.match(await body(), /2 passwords\./);
  await key("F", "control"); assert.match(await focus(), /^INPUT Find/); await type("netf"); await key("Return"); assert.match(await status(), /1 password found/); assert.match(await focus(), /^BUTTON Netflix/); await checkPage("passwords"); await pic("w11-passwords");
  await key("Return"); await wait(200); assert.equal(await js("document.querySelector('input[type=password]').value"), "movie-night"); await press("Copy password"); assert.equal(await clipboard.readText(), "movie-night");
  await js("(() => { const D = Date; window.RealDate = D; window.Date = class extends D { static now() { return D.now() + 121000; } }; document.dispatchEvent(new Event('visibilitychange')); window.Date = D; })()"); assert.equal(await clipboard.readText(), "", "taken off the clipboard");
  // A backup copy, and a file chosen by a pretend person
  const { dialog } = require("electron"), copy = path.join(data, "copy.json"); dialog.showSaveDialogSync = () => copy; dialog.showOpenDialogSync = () => [copy];
  await key("9", "alt"); assert.match(await body(), /Your diary password is short/); await press("Save a backup copy"); await until(async () => /Backup copy saved/.test(await status()), "backup");
  assert.equal(fs.readFileSync(copy, "utf8"), fs.readFileSync(data + "/DailyDiary/diary.json", "utf8")); assert.equal(await js("Native.restore()"), fs.readFileSync(copy, "utf8"));
  await js("appRestore(Native.restore())"); assert.match(await title(), /^Passwords/, "never over a diary");
  await press("Change my diary password"); await at("Change my password"); await checkPage("change password"); await press("Go back"); await at("Passwords");
  await press("Netflix"); await press("Copy password");
  await key("5", "alt"); await checkPage("settings"); await pic("w7-settings");
  await js("(s => { s.value = 2; s.onchange(); })([...document.querySelectorAll('select')][0])"); await checkPage("settings, very large"); await key("1", "alt"); await checkPage("day, very large"); await pic("w8-large");
  await key("F1"); assert.match(await title(), /help/); await checkPage("help"); await key("Escape"); assert.match(await title(), /March 10/);
  await key("G", "control"); await js("(i => { i.value = '2027-12-25'; })(document.querySelector('input'))"); await press("Go"); assert.match(await title(), /^Saturday, December 25, 2027/); await checkPage("date");
  // Locking, the wrong password, the recovery code
  await key("L", "control"); await until(async () => /locked/.test(await title()), "locked"); assert.ok(!/cookies|Heidi/.test(await body()));
  await type("nope"); await key("Return"); await until(async () => /not right/.test(await status()), "refused");
  await press("I forgot"); await js("document.querySelector('input').focus()"); await type(code); await key("Return"); await until(async () => /new password/.test(await title()), "recovered");
  await js("document.querySelector('input').focus()"); await type("tulip"); await key("Tab"); await type("tulip"); await key("Return"); await until(async () => /March 10/.test(await title()), "opened again");
  await key("End", "control"); await type(" Last words");
  // By itself after ten minutes
  await js("(() => { const D = Date; window.Date = class extends D { constructor(...a) { if (a.length) super(...a); else super(D.now() + 11 * 60000); } static now() { return D.now() + 11 * 60000; } }; document.dispatchEvent(new Event('visibilitychange')); })()");
  await until(async () => /locked/.test(await title()), "locked by itself"); assert.match(await status(), /not used for 10 minutes/);
  await type("tulip"); await key("Return"); await until(async () => /March 10/.test(await title()), "tulip works"); assert.match(await js("document.querySelector('textarea').value"), /Last words/);
  await key("End", "control"); await type(" Closing words"); 
  assert.deepEqual(errors, []);
  const all = fs.readFileSync(data + "/DailyDiary/diary.json", "utf8"); assert.ok(!/cookies|Heidi|Milk|milk|carol@|movie-night|Netflix/.test(all));
  app.on("quit", () => console.log("WINDOW TEST PASSED"));
  win.on("closed", async () => { if (await clipboard.readText() === "movie-night") console.log("FAILED: the password stayed on the clipboard"); });
  win.close();
})().catch(e => { console.log("FAILED", e); app.exit(1); });
