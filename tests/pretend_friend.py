# SPDX-License-Identifier: AGPL-3.0-or-later
# Keeper Keyring. Copyright (C) 2026 Carol and Josh (jhdrummer3).
"""The other person in the shared notes tests: FILE (their notes) LINK (the mailto link that was opened).
Checks the email, prints what came in to stderr, and prints the answering email."""
import json
import os
import sys
import urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import shared_notes as sharing
f = sys.argv[1]
data = json.load(open(f)) if os.path.exists(f) else {}
s = sharing.Shared(data)
if not s.me:
    s.start("Carol")
link = urllib.parse.urlsplit(sys.argv[2])
assert link.scheme == "mailto" and link.path == "carol@example.org", link[:3]
body = urllib.parse.parse_qs(link.query)["body"][0]
m = sharing.find_messages(body)[0]
if m["t"] == "hello":
    if not s.person(m["from"]):
        s.connect(m, "")
    answer = s.hello(m["from"])
else:
    note, _ = s.bring_in(m)
    print(s.title(note) + "\n" + s.read(note), file=sys.stderr)
    s.add(note, "Carol says eggs")
    answer = s.pack(note)
json.dump(data, open(f, "w"))
print("Hi! Here it is.\n" + answer + "\nCarol")
