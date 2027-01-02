// SPDX-License-Identifier: AGPL-3.0-or-later
// Keeper Keyring. Copyright (C) 2026 Carol and Josh (jhdrummer3).
// The locked diary for Windows and Android: the same file format as diary_core.py
// (AES-256-GCM; the key is locked by scrypt from the password and the recovery code).
"use strict";
var DiaryCore = (function () {
  const QUOTE_LIST = typeof QUOTES !== "undefined" ? QUOTES : require("./quotes.js");
  const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
  const FIRST_DAY = "2027-01-01", YEARS = 4;
  const enc = new TextEncoder(), dec = new TextDecoder();

  // ---- Days are kept as "2027-01-01" ----
  const pad = n => String(n).padStart(2, "0");
  const utc = day => { const [y, m, d] = day.split("-").map(Number); return new Date(Date.UTC(y, m - 1, d)); };
  const fromUtc = t => t.getUTCFullYear() + "-" + pad(t.getUTCMonth() + 1) + "-" + pad(t.getUTCDate());
  const today = () => { const t = new Date(); return t.getFullYear() + "-" + pad(t.getMonth() + 1) + "-" + pad(t.getDate()); };
  const addDays = (day, n) => { const t = utc(day); t.setUTCDate(t.getUTCDate() + n); return fromUtc(t); };
  const daysInMonth = (month, year) => new Date(Date.UTC(year || 2024, month, 0)).getUTCDate();
  const longDate = day => { const t = utc(day); return DAYS[t.getUTCDay()] + ", " + shortDate(day); };
  const shortDate = day => { const t = utc(day); return MONTHS[t.getUTCMonth()] + " " + t.getUTCDate() + ", " + t.getUTCFullYear(); };
  const quoteFor = day => QUOTE_LIST[(utc(day).getTime() / 864e5 + 719163) % QUOTE_LIST.length];

  // ---- Locking ----
  const b64 = bytes => { let s = ""; for (let i = 0; i < bytes.length; i += 8192) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 8192)); return btoa(s); };
  const unb64 = text => Uint8Array.from(atob(text), c => c.charCodeAt(0));
  const random = n => crypto.getRandomValues(new Uint8Array(n));

  async function pbkdf2(secret, salt, bytes) {
    // An empty key is refused by some browsers; HMAC gives one zero byte the same result.
    const key = await crypto.subtle.importKey("raw", secret.length ? secret : new Uint8Array(1), "PBKDF2", false, ["deriveBits"]);
    return new Uint8Array(await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt, iterations: 1 }, key, bytes * 8));
  }

  // scrypt (RFC 7914) with r = 8, p = 1.
  async function scrypt(secret, salt, N) {
    const R = 8, W = 32 * R;
    const B = new Uint32Array((await pbkdf2(secret, salt, 128 * R)).buffer);     // phones and PCs are little-endian
    const V = new Uint32Array(N * W), Y = new Uint32Array(W), x = new Uint32Array(16), z = new Uint32Array(16);
    function blockMix() {
      x.set(B.subarray(W - 16));
      for (let i = 0; i < 2 * R; i++) {
        for (let j = 0; j < 16; j++) z[j] = x[j] ^= B[i * 16 + j];
        let a = x[0], b = x[1], c = x[2], d = x[3], e = x[4], f = x[5], g = x[6], h = x[7],
          k = x[8], l = x[9], m = x[10], n = x[11], o = x[12], p = x[13], q = x[14], s = x[15], u;
        for (let j = 0; j < 4; j++) {
          u = a + o | 0; e ^= u << 7 | u >>> 25; u = e + a | 0; k ^= u << 9 | u >>> 23; u = k + e | 0; o ^= u << 13 | u >>> 19; u = o + k | 0; a ^= u << 18 | u >>> 14;
          u = f + b | 0; l ^= u << 7 | u >>> 25; u = l + f | 0; p ^= u << 9 | u >>> 23; u = p + l | 0; b ^= u << 13 | u >>> 19; u = b + p | 0; f ^= u << 18 | u >>> 14;
          u = m + g | 0; q ^= u << 7 | u >>> 25; u = q + m | 0; c ^= u << 9 | u >>> 23; u = c + q | 0; g ^= u << 13 | u >>> 19; u = g + c | 0; m ^= u << 18 | u >>> 14;
          u = s + n | 0; d ^= u << 7 | u >>> 25; u = d + s | 0; h ^= u << 9 | u >>> 23; u = h + d | 0; n ^= u << 13 | u >>> 19; u = n + h | 0; s ^= u << 18 | u >>> 14;
          u = a + d | 0; b ^= u << 7 | u >>> 25; u = b + a | 0; c ^= u << 9 | u >>> 23; u = c + b | 0; d ^= u << 13 | u >>> 19; u = d + c | 0; a ^= u << 18 | u >>> 14;
          u = f + e | 0; g ^= u << 7 | u >>> 25; u = g + f | 0; h ^= u << 9 | u >>> 23; u = h + g | 0; e ^= u << 13 | u >>> 19; u = e + h | 0; f ^= u << 18 | u >>> 14;
          u = m + l | 0; n ^= u << 7 | u >>> 25; u = n + m | 0; k ^= u << 9 | u >>> 23; u = k + n | 0; l ^= u << 13 | u >>> 19; u = l + k | 0; m ^= u << 18 | u >>> 14;
          u = s + q | 0; o ^= u << 7 | u >>> 25; u = o + s | 0; p ^= u << 9 | u >>> 23; u = p + o | 0; q ^= u << 13 | u >>> 19; u = q + p | 0; s ^= u << 18 | u >>> 14;
        }
        x[0] = a; x[1] = b; x[2] = c; x[3] = d; x[4] = e; x[5] = f; x[6] = g; x[7] = h;
        x[8] = k; x[9] = l; x[10] = m; x[11] = n; x[12] = o; x[13] = p; x[14] = q; x[15] = s;
        for (let j = 0; j < 16; j++) x[j] += z[j];
        Y.set(x, (i >> 1) * 16 + (i & 1 ? R * 16 : 0));
      }
      B.set(Y);
    }
    for (let i = 0; i < N; i++) { V.set(B, i * W); blockMix(); }
    for (let i = 0; i < N; i++) {
      const at = (B[W - 16] & (N - 1)) * W;
      for (let j = 0; j < W; j++) B[j] ^= V[at + j];
      blockMix();
    }
    return pbkdf2(secret, new Uint8Array(B.buffer), 32);
  }

  const keyFrom = (secret, salt) => scrypt(enc.encode(secret), salt, 32768);
  const aes = (raw, use) => crypto.subtle.importKey("raw", raw, "AES-GCM", false, [use]);
  async function seal(raw, plain, label) {
    const iv = random(12);
    const body = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv, additionalData: enc.encode(label) }, await aes(raw, "encrypt"), plain));
    const all = new Uint8Array(12 + body.length); all.set(iv); all.set(body, 12);
    return b64(all);
  }
  async function open(raw, sealed, label) {
    const all = unb64(sealed);
    return new Uint8Array(await crypto.subtle.decrypt({ name: "AES-GCM", iv: all.subarray(0, 12), additionalData: enc.encode(label) }, await aes(raw, "decrypt"), all.subarray(12)));
  }
  const cleanCode = code => code.replace(/\D/g, "");
  function newCode() {
    let digits = "";
    while (digits.length < 20) for (const b of random(20)) if (b < 250 && digits.length < 20) digits += b % 10;
    return digits.match(/.{4}/g).join(" ");
  }

  // ---- Passwords for everything else (as in diary_core.py) ----
  function strongPassword(length) {
    const kinds = ["abcdefghijkmnopqrstuvwxyz", "ABCDEFGHJKLMNPQRSTUVWXYZ", "23456789", "!@#*-"], all = kinds.join("");
    for (;;) {
      let p = "";
      while (p.length < (length || 16)) for (const b of random(32)) if (b < 256 - 256 % all.length && p.length < (length || 16)) p += all[b % all.length];
      if (kinds.every(k => [...p].some(c => k.includes(c)))) return p;
    }
  }
  function olderPasswords(record, password) {
    if (!record) return [];
    if (!record.password || record.password === password) return record.old;
    return [{ password: record.password, until: today() }, ...record.old].slice(0, 10);
  }

  const SAFE_LENGTH = 12;       // as in diary_core.py
  class Diary {
    // store: { load() -> text or null, save(text) }
    constructor(store) { this.store = store; this.key = null; this.locks = {}; this.data = null; this.short = false; this.saving = Promise.resolve(); }
    exists() { return !!this.store.load(); }
    async lockWith(name, secret) {
      const salt = random(16);
      this.locks[name] = { salt: b64(salt), key: await seal(await keyFrom(secret, salt), this.key, name) };
    }
    async create(password) {
      if (this.exists()) throw new Error("exists");
      const code = newCode();
      this.short = password.length < SAFE_LENGTH;
      this.key = random(32); this.locks = {};
      await this.lockWith("password", password);
      await this.lockWith("recovery", cleanCode(code));
      this.data = { start: FIRST_DAY, years: YEARS, pages: {}, notes: [], contacts: [], birthdays: [], books: [], passwords: [] };
      await this.save();
      return code;
    }
    // Throws an Error named "wrong" or "damaged".
    async unlock(secret, name = "password") {
      const fail = kind => Object.assign(new Error(kind), { name: kind });
      let box, lock, salt;
      try { box = JSON.parse(this.store.load()); lock = box.locks[name]; salt = unb64(lock.salt); if (!box.diary || !lock.key) throw 0; } catch (e) { throw fail("damaged"); }
      const wrapping = await keyFrom(name === "recovery" ? cleanCode(secret) : secret, salt);
      let key, data;
      try { key = await open(wrapping, lock.key, name); } catch (e) { throw fail("wrong"); }
      try { data = JSON.parse(dec.decode(await open(key, box.diary, "diary"))); } catch (e) { throw fail("damaged"); }
      if (!data.books) data.books = [];
      if (!data.passwords) data.passwords = [];      // diaries from before 1.4.0
      this.key = key; this.locks = box.locks; this.data = data;
      this.short = name === "password" && secret.length < SAFE_LENGTH;
    }
    // Brings a backup copy in, only where there is no diary yet. False when it is something else.
    restore(text) {
      if (this.exists()) throw new Error("There is already a diary here.");
      try { const b = JSON.parse(text); if (b.app !== "daily-diary" || !b.diary || !b.locks.password.key) return false; } catch (e) { return false; }
      if (this.store.save(text) === false) throw new Error("The diary file could not be written.");
      return true;
    }
    async changePassword(password) { await this.lockWith("password", password); await this.save(); this.short = password.length < SAFE_LENGTH; }
    // One save at a time, so an older one can never land on top of a newer one.
    save() {
      const key = this.key, words = enc.encode(JSON.stringify(this.data)), locks = JSON.stringify(this.locks);
      const next = this.saving.catch(() => {}).then(async () => {
        const text = JSON.stringify({ app: "daily-diary", format: 1, locks: JSON.parse(locks), diary: await seal(key, words, "diary") });
        if (this.store.save(text) === false) throw new Error("The diary file could not be written.");
      });
      this.saving = next;
      return next;
    }
    lock() { this.key = null; this.data = null; }
    get firstDay() { return this.data.start; }
    get lastDay() { const y = Number(this.data.start.slice(0, 4)) + this.data.years; return addDays(y + this.data.start.slice(4), -1); }
    clamp(day) { return day < this.firstDay ? this.firstDay : day > this.lastDay ? this.lastDay : day; }
    page(day) { return this.data.pages[day] || ""; }
    setPage(day, text) {
      if (text === this.page(day)) return false;
      if (text.trim()) this.data.pages[day] = text; else delete this.data.pages[day];
      return true;
    }
    find(words) {
      const want = (words || "").toLowerCase().split(/\s+/).filter(Boolean);
      return Object.keys(this.data.pages).sort().reverse().map(day => ({ day, text: this.data.pages[day] }))
        .filter(p => { const hay = (p.text + " " + longDate(p.day)).toLowerCase(); return want.every(w => hay.includes(w)); });
    }
    birthdaysOn(day) {
      const [y, m, d] = day.split("-").map(Number);
      return this.data.birthdays.filter(b => b.month === m && Math.min(b.day, daysInMonth(b.month, y)) === d)
        .map(b => "Today is " + b.name + "'s birthday" + (b.year && y > b.year ? ", turning " + (y - b.year) : "") + ".");
    }
    booksFinishedIn(year) { return this.data.books.filter(b => b.finished.startsWith(year + "-")).length; }
  }

  // What Talking Calendar should hold for this birthday (as tc_entry in diary_core.py).
  function calendarEntry(b, person, year) {
    year = year || new Date().getFullYear();
    while (b.day > daysInMonth(b.month, year)) year--;
    return { person, date: year + "-" + pad(b.month) + "-" + pad(b.day),
      words: (b.name + "'s").split(/\s+/).filter(Boolean).join(" ") + " birthday" + (b.year ? ", born " + b.year : ""),
      early: { both: [1440, 0], day: [0], before: [1440] }[b.warn || "both"] };
  }

  return { Diary, MONTHS, FIRST_DAY, today, addDays, daysInMonth, longDate, shortDate, quoteFor, calendarEntry, strongPassword, olderPasswords, cleanCode, scrypt, locking: { seal, open, b64, unb64 } };
})();
if (typeof module !== "undefined") module.exports = DiaryCore;
