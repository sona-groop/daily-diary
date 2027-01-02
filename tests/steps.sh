# The steps of window_check.sh (runs inside the private session).
fail=0
ok() { if eval "$2"; then echo "ok: $1"; else echo "FAILED: $1"; fail=1; fi; }
k() { xdotool key --delay 60 "$@"; sleep 0.4; }
t() { xdotool type --delay 25 "$1"; sleep 0.3; }
focus() { local w; for i in 1 2 3 4 5 6 7 8 9 10; do w=$(xdotool search --onlyvisible --name "^$1\$" 2>/dev/null | tail -1); [ -n "$w" ] && break; sleep 0.4; done
  [ -n "$w" ] && xdotool windowfocus --sync "$w" || { echo "FAILED: no window $1"; fail=1; }; sleep 0.4; }
pic() { import -window root "$PICS/$1.png"; }
said() { grep -q "SAY: .*$1" "$DD_LOG"; }
# A pretend clock, so the tests do not depend on the real date.
export FAKETIME_DONT_FAKE_MONOTONIC=1
MARCH="@2027-03-10 20:30:00"; WHEN=$MARCH; [ $PART = reminder ] && WHEN="@2026-12-26 20:30:00"
python3 "$HERE/fake_linda.py" "$DD_LOG" & L=$!
sleep 1
faketime -f "$WHEN" "$APP" 2>"$T/err" & A=$!
focus "Keeper Keyring"; sleep 0.5
[ $fail = 0 ] || { cat "$T/err"; kill $L $A 2>/dev/null; exit 1; }
make() { t "rose"; k Return; t "rose"; k Return; focus "Your recovery code"; k alt+k; focus "Keeper Keyring"; sleep 2; }
clip() { xclip -o -selection clipboard 2>/dev/null; }
case $PART in
diary)
pic 1-create
python3 "$HERE/tree.py" > "$T/tree0"; ok "password field has focus and a name" 'grep -q "password text | Choose a password.*FOCUSED" "$T/tree0"'
t "abc"; k Return; t "abc"; k Return
ok "short password refused" 'said "too short"'
k ctrl+a; t "rose"; k Return; t "rose"; k Return
focus "Your recovery code"; pic 2-code
CODE=$(python3 "$HERE/tree.py" >/dev/null; k ctrl+a; k ctrl+c; sleep 0.2; xclip -o -selection clipboard 2>/dev/null)
k alt+k; focus "Keeper Keyring"; sleep 0.3; pic 2b-welcome; sleep 2.5
ok "welcome voice played" 'grep -q "paplay .*welcome.wav" "$DD_LOG"'
ok "date and quote said" 'said "20[0-9][0-9]\. Famous quote of the day: "'
ok "voice before the page" '[ $(grep -n welcome.wav "$DD_LOG" | head -1 | cut -d: -f1) -lt $(grep -n "Famous quote of the day" "$DD_LOG" | head -1 | cut -d: -f1) ]'
ok "reminder timer turned on" 'grep -q "systemctl --user enable daily-diary-reminder.timer" "$DD_LOG"'
t "Today I made cookies."; sleep 2; pic 3-diary
python3 "$HERE/tree.py" > "$T/tree1"; :
ok "page has focus and a name" 'grep -q "text | Diary page for .*FOCUSED" "$T/tree1"'
ok "today counts as written" 'grep -q "last_written\": \"20" "$XDG_CONFIG_HOME/daily-diary/settings.json"'
k alt+Page_Down; ok "next day" 'said "This page is empty"'
k alt+Page_Up
k ctrl+g; focus "Go to a date"; pic 4-goto; k alt+g; focus "Keeper Keyring"
k ctrl+f; t "cookies"; k Return; ok "find" 'said "1 page found"'; pic 5-find; k Return
ok "find opens the page" 'said "You have written on this page"'
k ctrl+l; ok "locked" 'said "Your diary is locked"'; pic 12-locked
python3 "$HERE/tree.py" > "$T/tree6"; ok "nothing readable when locked" '! grep -qi "cookies" "$T/tree6"'
t "nope"; k Return; ok "wrong password" 'said "not right"'
k alt+f; focus "I forgot my password"; t "$CODE"; k Return
focus "Choose a new password"; t "tulip"; k Return; t "tulip"; k Return
focus "Keeper Keyring"; sleep 2.5; k ctrl+l; t "tulip"; k Return; sleep 2
n=$(grep -c "paplay .*welcome.wav" "$DD_LOG"); ok "recovery code, new password, unlocked" '[ $n = 3 ]'
k ctrl+q; sleep 1; ok "closed" '! kill -0 $A 2>/dev/null'
ok "no private words in the files" '! grep -rqi "cookies" "$XDG_DATA_HOME" "$XDG_CONFIG_HOME"'
;;
records)
make
k alt+2; t "Shopping"; k Tab; t "Milk and eggs"; k alt+s; ok "note saved" 'said "Saved Shopping"'; pic 6-notes
k alt+w; t "Second"; k alt+s; python3 "$HERE/tree.py" > "$T/tree2"; ok "two notes in the list" '[ $(grep -c "list item | S" "$T/tree2") = 2 ]'
k shift+Tab; k Up; sleep 0.5; k Down; k Up; pic 6b-notes
k alt+3; t "Mary Smith"; k Tab; t "555 0100"; k alt+s; ok "contact saved" 'said "Saved Mary Smith"'; pic 7-contacts
python3 "$HERE/tree.py" > "$T/tree3"
k alt+4; t "Joe"; k Tab; k Tab; k Tab; t "1960"; k alt+s; ok "birthday saved" 'said "Saved Joe, .*Talking Calendar will remind you"'; pic 8-birthdays
python3 "$HERE/tree.py" > "$T/tree4"
ok "birthday is in Talking Calendar twice (day before, day)" '[ $(grep -c "Joe.s birthday, born 1960" "$TC/players/Carol/reminders.txt") = 2 ]'
cat "$TC/players/Carol/reminders.txt"
echo "allday=$(( 20 * 60 ))" > "$TC/players/Carol/settings.cfg"
[ -x "${TC_HELPER:-}" ] && { faketime -f "$MARCH" "$TC_HELPER" --list | tee "$T/due"; ok "Talking Calendar's own helper reads it" 'grep -q "due: Joe.s birthday" "$T/due"'; }
ok "the lists have labels" 'grep -q "combo box | .* | Month" "$T/tree4" && grep -q "combo box | .* | Day" "$T/tree4"'
k alt+5; pic 9-settings; python3 "$HERE/tree.py" > "$T/tree5"
k alt+1; pic 10-birthday-on-page; k F2; ok "birthday on its page" 'said "Today is Joe.s birthday, turning"'
k F1; focus "Keeper Keyring help"; pic 11-help; k Escape; focus "Keeper Keyring"
k ctrl+l; python3 "$HERE/tree.py" > "$T/tree6"
ok "nothing readable when locked" '! grep -qi "Joe\|Mary\|Shopping" "$T/tree6"'
k ctrl+q; sleep 1; ok "closed" '! kill -0 $A 2>/dev/null'
ok "notes and contacts are not readable in the files" '! grep -rqi "Milk\|555 0100" "$XDG_DATA_HOME" "$XDG_CONFIG_HOME"'
;;
library)
make
k alt+6; ok "empty library says so" 'said "Library. No pages here yet"'; k alt+1
t "Snow in March"; k alt+Page_Down; t "Second page"
k alt+6; python3 "$HERE/tree.py" > "$T/tree2"; pic 15-library
ok "written pages went in by themselves" '[ $(grep -c "list item | .*March 1[01], 2027: S" "$T/tree2") = 2 ]'
ok "keyboard is on the newest page" 'grep -q "list item | Thursday, March 11.*FOCUSED" "$T/tree2"'
ok "says how many pages" 'said "Library. 2 pages"'
ok "a shelf for the month" 'grep -q "combo box | All pages, 2 pages | Shelf" "$T/tree2"'
k Down; k Return; ok "Enter opens the page" 'said "Wednesday, March 10, 2027.*You have written on this page"'
k ctrl+a; k BackSpace; k alt+6; python3 "$HERE/tree.py" > "$T/tree3"
ok "an emptied page leaves" '[ $(grep -c "list item" "$T/tree3") = 1 ]'
k alt+7; t "Heidi"; k Tab; t "Johanna Spyri"; k alt+r; k alt+s; ok "book being read" 'said "Saved Heidi by Johanna Spyri, reading since March 10, 2027"'
k alt+f; k alt+s; ok "book finished" 'said "Heidi by Johanna Spyri, finished March 10, 2027. That is 1 book finished in 2027"'
k alt+g; t "Lovely"; k alt+w; t "Black Beauty"; k alt+1; k alt+7; pic 16-books
python3 "$HERE/tree.py" > "$T/tree4"
ok "both books, the finished one last" '[ "$(grep "list item" "$T/tree4" | cut -d"|" -f2 | cut -c2-6 | tr "\n" " ")" = "Black Heidi " ]'
ok "date lists have labels" 'grep -q "combo box | March | Started month" "$T/tree4" && grep -q "combo box | 2027 | Finished year" "$T/tree4"'
k ctrl+l; python3 "$HERE/tree.py" > "$T/tree5"; ok "nothing readable when locked" '! grep -qi "Heidi\|Beauty\|Second page" "$T/tree5"'
t "rose"; k Return; sleep 2.5; k alt+7; python3 "$HERE/tree.py" > "$T/tree6"; ok "books are kept" '[ $(grep -c "list item" "$T/tree6") = 2 ]'
k ctrl+q; sleep 1; ok "closed" '! kill -0 $A 2>/dev/null'
ok "books are not readable in the files" '! grep -rqi "Heidi\|Spyri" "$XDG_DATA_HOME" "$XDG_CONFIG_HOME"'
;;
shared)
# A stand-in email program, which writes down the link it is given.
mkdir -p "$XDG_DATA_HOME/applications" "$XDG_CONFIG_HOME"; printf '#!/bin/sh\nprintf "%%s" "$1" > "%s/link"\n' "$T" > "$T/mailer"; chmod +x "$T/mailer"
printf '[Desktop Entry]\nType=Application\nName=Mailer\nExec=%s/mailer %%u\nMimeType=x-scheme-handler/mailto;\n' "$T" > "$XDG_DATA_HOME/applications/mailer.desktop"
printf '[Default Applications]\nx-scheme-handler/mailto=mailer.desktop\n' > "$XDG_CONFIG_HOME/mimeapps.list"
friend() { for i in $(seq 20); do [ -s "$T/link" ] && break; sleep 0.3; done; python3 "$HERE/pretend_friend.py" "$T/friend.json" "$(cat "$T/link")" 2>"$T/came" >"$T/answer"; r=$?; rm -f "$T/link"; [ $r = 0 ] || cat "$T/came"; xclip -i -selection clipboard < "$T/answer" >/dev/null 2>&1; sleep 0.3; return $r; }
make
k alt+8; ok "says how to begin" 'said "Shared Notes. No shared notes yet. First choose Connect"'
k alt+c; focus "Your name"; t "Josh"; k Return; focus "Connect with a person"; t "carol@example.org"; k Return; sleep 1
ok "the connection email opens" friend; focus "Keeper Keyring"
k alt+b; sleep 0.5; pic 17-connect; k alt+c; focus "Email address of Carol"; t "carol@example.org"; k Return; focus "Keeper Keyring"
ok "connected" 'said "You are connected with Carol"'
k alt+w; focus "New shared note with Carol"; t "Food"; k Tab; t "Josh wants milk"; pic 18-new; k alt+s; sleep 1
ok "the note reaches her" 'friend && grep -q "Josh wants milk" "$T/came"'; focus "Keeper Keyring"
k alt+b; sleep 0.5; ok "her answer comes in" 'said "Food, with Carol: 1 new part"'
python3 "$HERE/tree.py" > "$T/tree2"; pic 19-shared
ok "the note is read first, and all has names" 'grep -q "text | The note.*FOCUSED" "$T/tree2" && grep -q "text | Add to the note" "$T/tree2" && grep -q "list item | Food, with Carol |" "$T/tree2"'
k alt+a; t "And tea"; k alt+s; sleep 1; ok "adding to it" 'friend && [ $(grep -c "milk\|eggs\|And tea" "$T/came") = 3 ]'; focus "Keeper Keyring"
k alt+a; t "Not finished"; k alt+m; focus "Change my words"; k Escape; focus "Keeper Keyring"
k alt+2; t "My own note"; k Tab; t "Only a copy"; k alt+h; sleep 1
ok "a note from the Notes tab" 'friend && grep -q "Only a copy" "$T/came"'; focus "Keeper Keyring"
printf nothing | xclip -i -selection clipboard >/dev/null 2>&1; k alt+b; focus "Bring in an email"; python3 "$HERE/tree.py" > "$T/tree3"; pic 20-paste
ok "a place to paste" 'grep -q "text | Paste the whole email here.*FOCUSED" "$T/tree3"'; k Escape; focus "Keeper Keyring"
k alt+p; focus "Carol"; pic 21-person; python3 "$HERE/tree.py" > "$T/tree4"; k Escape; focus "Keeper Keyring"
k ctrl+l; python3 "$HERE/tree.py" > "$T/tree5"; ok "nothing readable when locked" '! grep -qi "Carol\|Food" "$T/tree5"'
t "rose"; k Return; sleep 2.5; k alt+8; ok "notes are kept" 'said "Shared Notes. 2 notes, 0 new"'; k Down; python3 "$HERE/tree.py" > "$T/tree6"; pic 22-kept
k ctrl+q; sleep 1; ok "closed" '! kill -0 $A 2>/dev/null'
ok "shared notes are not readable in the files" '! grep -rqi "milk\|eggs\|carol@" "$XDG_DATA_HOME" "$XDG_CONFIG_HOME"'
;;
passwords)
make
k alt+9; ok "empty tab says so" 'said "Passwords. No passwords yet"'
t "Bank"; k Tab; t "carol"; k Tab; t "first-pass"; python3 "$HERE/tree.py" > "$T/tree2"; pic 23-password
ok "the password is hidden and has a name" 'grep -q "password text |.*| Password | FOCUSED" "$T/tree2" || grep -q "password text | Password.*FOCUSED" "$T/tree2"'
ok "all fields have names" '[ $(grep -c "| What it is for\|| User name or email\|| Website\|| Find" "$T/tree2") -ge 4 ] && grep -q "text | Notes about this password" "$T/tree2"'
k alt+s; ok "saved" 'said "Saved Bank, carol"'
k alt+h; python3 "$HERE/tree.py" > "$T/tree3"; ok "shown when asked" '! grep -q "password text" "$T/tree3"'; k alt+h
k alt+m; k alt+s; k alt+o; focus "Older passwords"; pic 24-older; python3 "$HERE/tree.py" > "$T/tree4"
ok "the earlier password is kept" 'grep -q "combo box | Used until March 10, 2027" "$T/tree4"'; k Escape; focus "Keeper Keyring"
k alt+w; t "Netflix"; k Tab; t "josh"; k Tab; t "movie-night"; k alt+s
k alt+w; t "Left without saving"; k alt+1; k alt+9; ok "counts them" 'said "Passwords. 3 passwords"'
t "netf"; k Return; ok "find" 'said "1 password found"'; python3 "$HERE/tree.py" > "$T/tree5"; pic 25-find
ok "only that one is in the list, with the keyboard on it" '[ $(grep -c "list item" "$T/tree5") = 1 ] && grep -q "list item | Netflix, josh.*FOCUSED" "$T/tree5"'
k alt+5; k alt+z; k Down; k Down; sleep 0.5; k alt+9; sleep 0.5; pic 26-large; k alt+5; k alt+z; k Up; k Up
k ctrl+l; python3 "$HERE/tree.py" > "$T/tree6"; ok "nothing readable when locked" '! grep -qi "Netflix\|Bank\|movie" "$T/tree6"'
t "rose"; k Return; sleep 2.5; k alt+9; t "bank"; k Return; python3 "$HERE/tree.py" > "$T/tree7"
ok "kept, and hidden again" 'grep -q "list item | Bank, carol" "$T/tree7" && grep -q "password text" "$T/tree7"'
k ctrl+f; ok "Control F finds passwords here" 'said "Type to find a password"'
k ctrl+q; sleep 1; ok "closed" '! kill -0 $A 2>/dev/null'
ok "no password was ever spoken" '! grep -q "first-pass\|movie-night" "$DD_LOG"'
ok "passwords are not readable in the files" '! grep -rqi "first-pass\|movie-night\|netflix" "$XDG_DATA_HOME" "$XDG_CONFIG_HOME"'
;;
backup)
make
k alt+9; ok "a short diary password is mentioned" 'said "Your diary password is short"'
t "Bank"; k Tab; k Tab; t "hush-hush"; k alt+s
k alt+g; focus "Change my password"; t "a long rose garden"; k Return; t "a long rose garden"; k Return; focus "Keeper Keyring"
ok "changed from the Passwords tab" 'said "Your new password is saved"'
n=$(grep -c "password is short" "$DD_LOG"); k alt+1; k alt+9; ok "a long one is not mentioned" '[ $(grep -c "password is short" "$DD_LOG") = $n ]'
k alt+v; focus "Save a backup copy"; python3 "$HERE/tree.py" > "$T/tree2"; pic 27-backup; k ctrl+a; t "$T/copy.json"; k Return; sleep 1; focus "Keeper Keyring"
ok "backup copy saved and locked" 'said "Backup copy saved" && [ -s "$T/copy.json" ] && ! grep -q "hush\|Bank" "$T/copy.json"'
k ctrl+q; sleep 1; rm -r "$XDG_DATA_HOME/DailyDiary"      # a new computer
faketime -f "$MARCH" "$APP" 2>>"$T/err" & A=$!
focus "Keeper Keyring"; pic 28-new; echo nonsense > "$T/bad.json"
k alt+b; focus "Choose your backup copy"; t "$T/bad.json"; k Return; sleep 1; python3 "$HERE/tree.py" > "$T/tree3"; pic 29-bad; k Return; sleep 0.5
ok "another file is refused" '[ ! -e "$XDG_DATA_HOME/DailyDiary/diary.json" ]'
focus "Keeper Keyring"; k alt+b; focus "Choose your backup copy"; t "$T/copy.json"; k Return; sleep 1; focus "Keeper Keyring"
ok "backup copy comes in" 'said "Your backup copy is here"'
t "a long rose garden"; k Return; sleep 2.5; k alt+9; t "bank"; k Return; k alt+c; ok "the password is back" '[ "$(clip)" = hush-hush ]'
k ctrl+q; sleep 1; ok "closed" '! kill -0 $A 2>/dev/null'; ok "no password was ever spoken" '! grep -q "hush-hush" "$DD_LOG"'
;;
clipboard)
make
k alt+9; t "Bank"; k Tab; k Tab; t "first-pass"; k alt+c
ok "copied" '[ "$(clip)" = first-pass ] && said "Password copied"'
for i in $(seq 40); do [ "$(clip)" = first-pass ] || break; sleep 1; done
ok "off the clipboard when the time is up" '[ "$(clip)" != first-pass ]'; ok "not before" '[ $i -ge 20 ]'
k alt+c; printf mine | xclip -i -selection clipboard >/dev/null 2>&1; k ctrl+q; sleep 1
ok "something else that was copied is left alone" '[ "$(clip)" = mine ]'
faketime -f "$MARCH" "$APP" 2>>"$T/err" & A=$!
focus "Keeper Keyring"; t "rose"; k Return; sleep 2.5; k alt+9; t "bank"; k Return; k alt+c; ok "copies the chosen one" '[ "$(clip)" = first-pass ]'
k ctrl+q; sleep 1; ok "closing takes it off the clipboard" '! kill -0 $A 2>/dev/null && [ "$(clip)" != first-pass ]'
ok "no password was ever spoken" '! grep -q "first-pass" "$DD_LOG"'
;;
reminder)
make
ok "begins on January 1, 2027" 'said "Your diary begins on Friday, January 1, 2027"'
k alt+Page_Up; ok "first page" 'said "first page of your diary"'
k ctrl+t; ok "today is not there yet" 'said "goes from Friday, January 1, 2027 to Tuesday, December 31, 2030"'; pic 0-first
k ctrl+q; sleep 1
faketime -f "$WHEN" "$APP" --remind; ok "no reminder before the diary begins" '! said "forget to write"'
faketime -f "$MARCH" "$APP" 2>>"$T/err" & A=$!
focus "Keeper Keyring"; t "rose"; k Return; sleep 2.5; t "Hello"; sleep 2; k ctrl+q; sleep 1
ok "opens on today" 'said "Wednesday, March 10, 2027"'
# The reminder: quiet when written today, across the screen when not.
faketime -f "$MARCH" "$APP" --remind; ok "no reminder when already written" '! said "forget to write"'
rm "$XDG_CONFIG_HOME/daily-diary/settings.json"
faketime -f "$MARCH" "$APP" --remind 2>>"$T/err" & R=$!
sleep 5; pic 13-banner1; sleep 4; pic 14-banner2; wait $R
ok "reminder said and chimed" 'said "forget to write in your Diary today" && grep -q "paplay .*reminder.wav" "$DD_LOG"'
kill $L; wait $L 2>/dev/null
faketime -f "$MARCH" "$APP" --remind 2>>"$T/err"; ok "spoken without a screen reader" 'grep -q "spd-say .*forget to write" "$DD_LOG"'
;;
esac
kill $L 2>/dev/null
for f in "$T"/tree*; do echo "--- $(basename "$f")"; cat "$f"; done
echo "--- messages"; cat "$T/err"
[ $fail = 0 ] && echo "WINDOW TEST PASSED" || echo "WINDOW TEST FAILED"
exit $fail
