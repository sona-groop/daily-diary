// SPDX-License-Identifier: AGPL-3.0-or-later
// Keeper Keyring. Copyright (C) 2026 Carol and Josh (jhdrummer3).
// Shared notes that travel by email, locked: the same as shared_notes.py, for Windows and Android.
"use strict";
var SharedNotes = (function () {
  const { seal, open, b64, unb64 } = (typeof DiaryCore !== "undefined" ? DiaryCore : require("./diary.js")).locking;
  const START = "[KEEPER KEYRING START]", END = "[KEEPER KEYRING END]", MAX_TEXT = 4000000;
  const enc = new TextEncoder(), dec = new TextDecoder("utf-8", { fatal: true });
  const EC = { name: "ECDH", namedCurve: "P-256" };
  const problem = text => Object.assign(new Error(text), { name: "problem" });
  const DAMAGED = "That message is damaged. Ask for it to be sent again.", NOTE_DAMAGED = "This note is damaged. Ask for it to be sent again.";
  const tidy = s => [...s.trim().replace(/\s+/g, " ")].slice(0, 80).join("");
  // The time now, but always later than what is there, also when somebody's clock is wrong.
  const after = parts => new Date(Math.max(Date.now(), ...parts.map(p => Date.parse(p.when) + 1000))).toISOString().slice(0, 19) + "Z";
  const hex = bytes => Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
  const newId = () => hex(crypto.getRandomValues(new Uint8Array(12)));
  const sha = async bytes => new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  const pubId = async pub => hex(await sha(unb64(pub))).slice(0, 20);
  const text = s => typeof s === "string";
  const goodTime = s => text(s) && /^20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(s) && !isNaN(new Date(s));

  const wrap = message => [START, ...b64(enc.encode(JSON.stringify(message))).match(/.{1,64}/g), END].join("\n");
  const hasMessage = t => !!t && t.includes(START) && t.includes(END);
  // The Keeper Keyring messages in an email, also when it was quoted or wrapped.
  async function findMessages(t) {
    if (t.length > MAX_TEXT) throw problem("That is too long to be a Keeper Keyring email.");
    const found = t.split(START).slice(1).filter(p => p.includes(END)).map(p => p.slice(0, p.indexOf(END)));
    if (!found.length) throw problem("There is no whole Keeper Keyring message there. Copy the whole email and try again.");
    const out = [];
    for (const body of found) {
      let m, good = false;
      try {
        m = JSON.parse(dec.decode(unb64(body.replace(/[^A-Za-z0-9+/=]/g, ""))));
        good = m.v === 1 && text(m.from);
        if (m.t === "hello") { good = good && unb64(m.pub).length === 65 && await pubId(m.pub) === m.from && !!tidy(m.name); m.name = tidy(m.name); }
        else good = good && m.t === "note" && text(m.box);
      } catch (e) { good = false; }
      if (!good) throw problem(DAMAGED);
      out.push(m);
    }
    return out;
  }

  class Shared {
    constructor(data) { this.d = data.shared || (data.shared = { me: null, people: [], notes: [] }); }
    get me() { return this.d.me; }
    get people() { return this.d.people; }
    get notes() { return this.d.notes; }
    async start(name) {
      const pair = await crypto.subtle.generateKey(EC, true, ["deriveBits"]);
      const pub = b64(new Uint8Array(await crypto.subtle.exportKey("raw", pair.publicKey)));
      const secret = b64(new Uint8Array(await crypto.subtle.exportKey("pkcs8", pair.privateKey)));
      this.d.me = { id: await pubId(pub), name: tidy(name), pub, secret };
    }
    person(id) { return this.people.find(p => p.id === id); }
    nameOf(id) { const p = this.person(id); return id === this.me.id ? "You" : p ? p.name : "Somebody"; }

    // -- Connecting --
    hello(answerTo) { const me = this.me; return wrap({ v: 1, t: "hello", from: me.id, name: me.name, pub: me.pub, re: answerTo || "" }); }
    async connect(m, email) {
      try { await this.key(m.pub); } catch (e) { throw problem(DAMAGED); }
      const p = { id: m.from, name: m.name, email: email.trim(), pub: m.pub };
      this.people.push(p);
      return p;
    }
    disconnect(p) {
      this.d.people = this.people.filter(q => q.id !== p.id);
      this.d.notes = this.notes.filter(n => n.with !== p.id);
    }
    // The same 12 numbers on both sides, unless somebody changed the emails on the way.
    async checkNumber(p) {
      const h = await sha(enc.encode([this.me.pub, p.pub].sort().join("")));
      return (BigInt("0x" + hex(h.subarray(0, 8))) % 1000000000000n).toString().padStart(12, "0").match(/.{4}/g).join(" ");
    }
    async key(pub) {
      const mine = await crypto.subtle.importKey("pkcs8", unb64(this.me.secret), EC, false, ["deriveBits"]);
      const theirs = await crypto.subtle.importKey("raw", unb64(pub), EC, false, []);
      const x = await crypto.subtle.importKey("raw", await crypto.subtle.deriveBits({ name: "ECDH", public: theirs }, mine, 256), "HKDF", false, ["deriveBits"]);
      return new Uint8Array(await crypto.subtle.deriveBits({ name: "HKDF", hash: "SHA-256", salt: new Uint8Array(0), info: enc.encode("keeper-keyring shared notes 1") }, x, 256));
    }

    // -- Notes --
    newNote(id, name, words) {
      const n = { id: newId(), with: id, name: tidy(name) || tidy(words).slice(0, 40), parts: [], draft: "", sent: false, new: false };
      this.notes.push(n); this.add(n, words);
      return n;
    }
    add(note, words) {
      if (!words.trim()) return false;
      note.parts.push({ id: newId(), by: this.me.id, when: after(note.parts), rev: 1, text: words.trim() });
      note.sent = false;
      return true;
    }
    parts(note) { return note.parts.filter(p => p.text).sort((a, b) => a.when + a.id < b.when + b.id ? -1 : 1); }
    myParts(note) { return this.parts(note).filter(p => p.by === this.me.id); }
    // Only your own words. Empty takes them away.
    change(note, part, words) { if (part.text !== words.trim()) { part.text = words.trim(); part.rev++; note.sent = false; } }
    delete(note) { this.d.notes = this.notes.filter(n => n !== note); }
    title(n) { return n.name + ", with " + this.nameOf(n.with) + (n.new ? ", new" : "") + (n.sent ? "" : ", not emailed yet"); }
    who(p) {
      const t = new Date(p.when);
      return this.nameOf(p.by) + ", " + t.toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" }) + ", " + (t.getHours() % 12 || 12) + ":" + String(t.getMinutes()).padStart(2, "0") + (t.getHours() < 12 ? " AM" : " PM");
    }
    async pack(note) {
      const them = this.person(note.with), words = enc.encode(JSON.stringify({ id: note.id, name: note.name, parts: note.parts }));
      return wrap({ v: 1, t: "note", from: this.me.id, box: await seal(await this.key(them.pub), words, "keeper-note:" + this.me.id + ":" + them.id) });
    }
    // Joins a note that came by email with the one here. Gives { note, fresh }.
    async bringIn(m) {
      const them = this.person(m.from);
      if (!them) throw problem("This note is from somebody you are not connected with yet, or it was not meant for this diary. Connect first.");
      let got;
      try { got = JSON.parse(dec.decode(await open(await this.key(them.pub), m.box, "keeper-note:" + them.id + ":" + this.me.id))); }
      catch (e) { throw problem("This note cannot be opened. It is damaged, or it was not meant for this diary."); }
      if (!got || !text(got.id) || !got.id || !text(got.name) || !tidy(got.name) || !Array.isArray(got.parts) ||
        !got.parts.every(p => p && [them.id, this.me.id].includes(p.by) && text(p.id) && text(p.text) && Number.isInteger(p.rev) && p.rev > 0 && goodTime(p.when))) throw problem(NOTE_DAMAGED);
      let note = this.notes.find(n => n.id === got.id), fresh = 0;
      if (note && note.with !== them.id) throw problem(NOTE_DAMAGED);
      if (!note) { note = { id: got.id, with: them.id, name: tidy(got.name), parts: [], draft: "", sent: true, new: true }; this.notes.push(note); }
      for (const { id, by, when, rev, text } of got.parts) {
        const old = note.parts.find(p => p.id === id);
        if (!old) { note.parts.push({ id, by, when, rev, text }); if (text) fresh++; }
        // Only the one who wrote the words can change them.
        else if (old.by === by && by === them.id && rev > old.rev) { Object.assign(old, { when, rev, text }); fresh++; }
      }
      const theirs = new Map(got.parts.map(p => [p.id, p.rev]));
      if (note.parts.every(p => (theirs.get(p.id) || 0) >= p.rev)) note.sent = true;      // they have everything that is here
      note.new = note.new || fresh > 0;
      return { note, fresh };
    }
  }

  // The subject never tells what the note is about.
  function emailWords(kind, name) {
    const how = "copy this whole email, open Keeper Keyring, go to Shared Notes and choose Bring in an email.";
    return kind === "hello" ? ["Share notes with me in Keeper Keyring", name + " would like to share notes with you in Keeper Keyring. To connect, " + how]
      : ["A Keeper Keyring note for you", name + " sent you a locked note. To read it, " + how];
  }
  const mailto = (email, subject, body) => "mailto:" + encodeURIComponent(email.trim()).replace(/%40/g, "@") + "?subject=" + encodeURIComponent(subject) + "&body=" + encodeURIComponent(body.replace(/\n/g, "\r\n"));
  return { Shared, findMessages, hasMessage, emailWords, mailto };
})();
if (typeof module !== "undefined") module.exports = SharedNotes;
