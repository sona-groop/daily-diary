# Helper for test_web.js: "make FILE" writes a diary with the Linux code; "read FILE PASSWORD" prints one.
import json
import os
import sys
import datetime
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import diary_core as core
d = core.Diary(sys.argv[2])
if sys.argv[1] == "make":
    code = d.create("Rosé garden")
    d.set_page(datetime.date(2027, 1, 1), "Snow \u2603 today")
    d.save()
    day = datetime.date(2027, 1, 1)
    quotes = [core.quote_for(day + datetime.timedelta(days=i)) for i in range(1461)]
    b = {"name": "Joe  Ray", "month": 2, "day": 29, "year": 1960, "warn": "both"}
    print(json.dumps({"code": code, "quotes": quotes, "entry": core.tc_entry(b, "Carol", day), "last": d.last_day.isoformat()}))
elif sys.argv[1] == "shared":
    # The other side of a shared note, kept in FILE. argv 3 is their hello, argv 4 their note or "".
    import shared_notes as sharing
    f = sys.argv[2]
    if os.path.exists(f):
        with open(f) as h:
            s = sharing.Shared(json.load(h))
    else:
        s = sharing.Shared({})
        s.start("Zo\u00eb")
        s.connect(sharing.find_messages(sys.argv[3])[0], "")
    out = {"hello": s.hello(s.people[0]["id"]), "number": s.check_number(s.people[0])}
    if sys.argv[4]:
        note, out["fresh"] = s.bring_in(sharing.find_messages(sys.argv[4])[0])
        s.add(note, "From Linux \u2603")
        out.update(read=s.read(note), note=s.pack(note), who=s.title(note))
    with open(f, "w") as h:
        json.dump({"shared": s.d}, h)
    print(json.dumps(out))
else:
    d.unlock(sys.argv[3])
    print(json.dumps(d.data))
