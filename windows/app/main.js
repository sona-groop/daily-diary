// SPDX-License-Identifier: AGPL-3.0-or-later
// Keeper Keyring for Windows. Copyright (C) 2026 Carol and Josh (jhdrummer3).
// Shows the pages in www in a window that NVDA, JAWS and Narrator can read. It never uses the internet; shared notes are handed to the email program.
// Started with --remind (by the Windows Task Scheduler, once a day) it only shows and says the reminder.
"use strict";
const { app, BrowserWindow, Menu, dialog, ipcMain, screen, session, clipboard, shell } = require("electron");
const fs = require("fs"), path = require("path"), { execFile, spawn } = require("child_process");
const calendar = require("./calendar.js"), { writeFile } = calendar;
const TASK = "Daily Diary reminder" /* the old name, so an update keeps the same task */, FIRST_DAY = "2027-01-01";
const folder = path.join(app.getPath("appData"), "DailyDiary");
const files = { diary: path.join(folder, "diary.json"), settings: path.join(folder, "settings.json") };
const talking = calendar(path.join(app.getPath("appData"), "SonaGroop", "TalkingCalendar"), path.join(folder, "calendar-queue.json"));
const reminding = process.argv.includes("--remind") || process.argv.includes("--remind-now");
const read = f => { try { return fs.readFileSync(f, "utf8"); } catch (e) { if (e.code === "ENOENT") return null; throw e; } };
const settings = () => { try { return JSON.parse(read(files.settings)) || {}; } catch (e) { return {}; } };
app.setPath("userData", path.join(folder, reminding ? "reminder-window" : "window"));
let win = null;

function runCalendar() { try { return talking.run() ? "done" : "waiting"; } catch (e) { return "error"; } }

// ---- The daily reminder ----
function remind() {
  runCalendar();
  const t = new Date(), today = t.getFullYear() + "-" + String(t.getMonth() + 1).padStart(2, "0") + "-" + String(t.getDate()).padStart(2, "0");
  if (!process.argv.includes("--remind-now") && (today < FIRST_DAY || settings().last_written === today)) return app.quit();
  const area = screen.getPrimaryDisplay().bounds;
  const banner = new BrowserWindow({ x: area.x, y: area.y, width: area.width, height: 96, frame: false, resizable: false, movable: false,
    skipTaskbar: true, focusable: false, alwaysOnTop: true, show: false, backgroundColor: "#330d59", title: "Keeper Keyring reminder",
    webPreferences: { sandbox: true, contextIsolation: true, nodeIntegration: false, autoplayPolicy: "no-user-gesture-required" } });
  banner.setAlwaysOnTop(true, "screen-saver");
  banner.on("page-title-updated", (e, title) => { if (title === "done") app.quit(); });
  banner.loadFile(path.join(__dirname, "www", "reminder.html"));
  banner.once("ready-to-show", () => banner.showInactive());      // typing in another program goes on
  setTimeout(() => app.quit(), 40000);
}

// The Task Scheduler runs the reminder: also on battery, and later when the computer was off.
function schedule() {
  if (process.platform !== "win32") return;
  const s = settings(), xml = path.join(folder, "reminder-task.xml");
  const tell = err => { if (err && win) dialog.showMessageBox(win, { message: "The daily reminder could not be changed on this computer.", detail: String(err.message || err) }); };
  if (!s.reminder) return execFile("schtasks", ["/Delete", "/F", "/TN", TASK], { windowsHide: true }, () => {});
  const time = String(s.hour).padStart(2, "0") + ":" + String(s.minute).padStart(2, "0"), esc = v => v.replace(/&/g, "&amp;").replace(/</g, "&lt;");
  try {
    fs.writeFileSync(xml, "\ufeff" + `<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
<Triggers><CalendarTrigger><StartBoundary>2026-01-01T${time}:00</StartBoundary><Enabled>true</Enabled><ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay></CalendarTrigger></Triggers>
<Settings><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><StartWhenAvailable>true</StartWhenAvailable><ExecutionTimeLimit>PT5M</ExecutionTimeLimit></Settings>
<Actions><Exec><Command>${esc(process.execPath)}</Command><Arguments>--remind</Arguments></Exec></Actions>
</Task>`, "utf16le");
  } catch (e) { return tell(e); }
  execFile("schtasks", ["/Create", "/F", "/TN", TASK, "/XML", xml], { windowsHide: true }, err => {
    if (!err) return;
    execFile("schtasks", ["/Create", "/F", "/SC", "DAILY", "/TN", TASK, "/ST", time, "/TR", `"${process.execPath}" --remind`], { windowsHide: true }, tell);
  });
}

// ---- What the pages may ask for ----
const answers = {
  platform: () => "windows",
  load: () => read(files.diary),
  save: text => { writeFile(files.diary, text); return true; },
  loadSettings: () => read(files.settings),
  saveSettings: text => {
    const old = settings();
    writeFile(files.settings, text);
    const now = settings();
    if (["reminder", "hour", "minute"].some(k => old[k] !== now[k])) schedule();
    return true;
  },
  remindNow: () => { spawn(process.execPath, [...(app.isPackaged ? [] : [app.getAppPath()]), "--remind-now"], { detached: true, stdio: "ignore" }).unref(); return true; },
  calendarPeople: () => JSON.stringify(talking.people()),
  calendarPerson: chosen => talking.person(chosen),
  calendarRun: runCalendar,
  calendarChange: pair => { try { return talking.change(...JSON.parse(pair)) ? "done" : "waiting"; } catch (e) { return "error"; } },
  copyText: async text => { try { await clipboard.writeText(String(text)); return true; } catch (e) { return false; } },
  clipboard: async () => { try { return String(await clipboard.readText() || ""); } catch (e) { return ""; } },
  // A backup copy is the locked diary file itself. Coming back, the page checks it and only uses it when there is no diary yet.
  backup: name => {
    const to = dialog.showSaveDialogSync(win, { title: "Save a backup copy", defaultPath: path.join(app.getPath("documents"), path.basename(String(name))), filters: [{ name: "Keeper Keyring backup", extensions: ["json"] }] });
    if (!to) return "";
    if (path.resolve(to).toLowerCase() === path.resolve(files.diary).toLowerCase()) return "error";
    try { const text = read(files.diary); writeFile(to, text); return read(to) === text ? "done" : "error"; } catch (e) { return "error"; }
  },
  restore: () => {
    const from = dialog.showOpenDialogSync(win, { title: "Choose your backup copy", properties: ["openFile"], filters: [{ name: "Keeper Keyring backup", extensions: ["json"] }] });
    try { return from ? read(from[0]) || "?" : ""; } catch (e) { return "?"; }
  },
  openMail: link => {
    if (!/^mailto:/.test(link)) return false;
    shell.openExternal(link).catch(() => {});      // the page also says that the message is copied
    return true;
  },
  openCalendar: () => {
    const places = [process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, "Programs"), process.env.ProgramFiles, process.env["ProgramFiles(x86)"], app.getPath("desktop"), app.getPath("downloads"),
      process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, "DailyUpdater")].filter(Boolean);
    for (const p of places) for (const d of ["TalkingCalendar", "Talking Calendar", "TalkingCalendar-Windows", "talking-calendar", ""]) {
      const exe = path.join(p, d, "TalkingCalendar.exe");
      if (fs.existsSync(exe)) { spawn(exe, [], { cwd: path.dirname(exe), detached: true, stdio: "ignore" }).unref(); return true; }
    }
    return false;
  }
};
for (const [name, answer] of Object.entries(answers)) ipcMain.on(name, async (e, arg) => {
  // The clipboard may answer later (a Promise); everything else answers at once.
  try { const r = answer(arg); e.returnValue = r instanceof Promise ? await r : r; } catch (err) { e.returnValue = name === "save" ? false : null; dialog.showErrorBox("Keeper Keyring", String(err.message)); }
});

if (!reminding && !app.requestSingleInstanceLock()) app.quit();
else app.whenReady().then(() => {
  session.defaultSession.webRequest.onBeforeRequest((d, done) => done({ cancel: !/^(file|devtools):/.test(d.url) }));
  session.defaultSession.setPermissionRequestHandler((_w, _p, done) => done(false));
  if (reminding) return remind();
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    { label: "&File", submenu: [{ label: "E&xit", accelerator: "Ctrl+Q", click: () => win.close() }] },
    { role: "editMenu" },
    { label: "&View", submenu: [{ role: "zoomIn" }, { role: "zoomOut" }, { role: "resetZoom" }, { role: "togglefullscreen" }] }
  ]));
  win = new BrowserWindow({ width: 1000, height: 780, title: "Keeper Keyring", icon: path.join(__dirname, "icon.ico"),
    webPreferences: { preload: path.join(__dirname, "preload.js"), sandbox: true, contextIsolation: true, nodeIntegration: false, spellcheck: false } });
  win.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  win.webContents.on("will-navigate", e => e.preventDefault());
  let saved = false;
  win.on("close", e => {
    if (saved) return;
    e.preventDefault();
    const close = () => { saved = true; if (!win.isDestroyed()) win.close(); };
    // Finish saving first; five seconds at most.
    Promise.race([win.webContents.executeJavaScript("window.appPause()"), new Promise(r => setTimeout(r, 5000))]).then(close, close);
  });
  win.loadFile(path.join(__dirname, "www", "index.html"));
  if (read(files.diary)) schedule();      // the program may have moved
});
app.on("second-instance", () => { if (win) { if (win.isMinimized()) win.restore(); win.focus(); } });
app.on("window-all-closed", () => app.quit());
