// SPDX-License-Identifier: AGPL-3.0-or-later
const { contextBridge, ipcRenderer } = require("electron");
const names = ["platform", "load", "save", "loadSettings", "saveSettings", "remindNow", "calendarPeople", "calendarPerson", "calendarRun", "calendarChange", "openCalendar", "copyText", "clipboard", "openMail", "backup", "restore"];
contextBridge.exposeInMainWorld("Native", Object.fromEntries(names.map(n => [n, arg => ipcRenderer.sendSync(n, arg)])));
