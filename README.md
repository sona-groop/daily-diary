# Keeper Keyring

This program was called Daily Diary before version 1.2.1. Your diary, password and reminder stay the same after the update. Some folders and files keep the old name so that nothing is lost.

A locked diary for four years, for blind and sighted people. For Linux and Sona, Windows and Android. Works with Linda, Orca, NVDA, JAWS, Narrator and TalkBack, and with the keyboard, mouse and touch.

- One page for every day for four years (1,461 pages), from January 1, 2027 to December 31, 2030. You can add four more years.
- The date and a famous quote of the day at the top of every page. No quote comes twice within a year.
- A voice says "Welcome! I'm your Keeper of Secrets, ideas and anything else you need kept." when you open it. You can turn it off in Settings.
- A daily reminder goes across the top of the screen, with a chime, and is spoken. It stays quiet if you already wrote that day.
- Locked with your password (AES-256). A recovery code opens it if you forget the password. Without one of the two, nobody can open it.
- A Library: every page you write on goes there by itself, on a shelf for its month, with a search.
- A Reading Log for books: title, author, when you started and finished, and what you thought.
- Shared Notes: send notes back and forth with another person, add to each other's notes, and share notes you already have. They travel by email, locked, so only the two of you can read them.
- Passwords: keep your passwords for everything, with the user name, website and notes. They are hidden until you ask, can be copied for two minutes, and earlier ones are kept. It can make strong passwords too, and it tells you when your diary password is short.
- Backup copies: save a locked copy of the whole diary where you choose, and bring it in on a new computer or phone.
- Extra pages for notes, contacts and birthdays.
- Birthdays show on their diary page and go into [Talking Calendar](https://github.com/sona-groop/talking-calendar), which reminds you.

Press F1 in the program for all the keys.

## Install

Windows: download KeeperKeyring-Setup.exe from the newest release and run it. Windows may warn that it does not know the maker, because the program is not signed; choose More info, then Run anyway. Or unpack KeeperKeyring-Windows.zip and run DailyDiary.exe.

Android 8 or newer: download KeeperKeyring.apk from the newest release and open it.

Each computer or phone has its own diary. They are not joined together, but notes can be shared between them.

On Windows, birthdays go into Talking Calendar by themselves, as on Linux. A phone app cannot reach another app's files, so on Android a button adds the birthday to the phone's own calendar instead.

Linux:

`bash scripts/build-linux.sh` installs it with a menu entry, on Sona, NixOS, Arch, Debian, Ubuntu and Fedora. Or, with Nix: `nix-build`, then `result/bin/daily-diary`. Or `nix profile install -f .`

## Shared Notes

1. Choose Connect with a person, and send the email that opens.
2. The other person copies that email, chooses Bring in an email, and sends the answer. Bring their answer in the same way. This is needed only once.
3. Choose New shared note, or Share this note in the Notes tab. Send the email that opens.
4. When a note comes, copy the whole email and choose Bring in an email. Add your words and choose Send by email.

The program itself never uses the internet. It hands the locked note to your email program, and you send it. If both of you add at the same time, both parts are kept. Each diary has its own key (ECDH P-256, HKDF, AES-256-GCM), and only its open half goes by email. People shows a check number: if it is the same for both of you, nobody changed the emails on the way. The email service can see who writes to whom, but not the words or the name of the note.

## What is private

The pages, notes, contacts, birthdays, reading log and passwords are locked in `~/.local/share/DailyDiary/diary.json`. Birthdays you send to Talking Calendar can be read there without the diary password. Anyone who knows the diary password or the recovery code can read the saved passwords, so choose a long one. Save a backup copy makes a copy that is locked in the same way. The settings file only holds choices and the last date you wrote.

On Windows the diary is `diary.json` in `AppData\Roaming\DailyDiary`, and it is kept when the program is removed. On Android it is in the app's private storage, and it goes away if the app is removed.

## Building for Windows and Android

`www` holds the pages both share. `windows/build.sh` makes the installer and the zip. `mobile/android/build.sh` makes the APK; phones only accept updates signed with the same `release.keystore`, which is not in git. `tools/make_web_quotes.py` writes `www/quotes.js` again after the quotes change.

## Tests

`python3 tests/test_core.py` (runs in every build) and `tests/window_check.sh result/bin/daily-diary` (a hidden screen with its own folders, sound and speech).

`node tests/test_web.js` checks that the Windows and Android lock, quotes and dates match the Linux ones. `tests/windows_check.sh` uses the Windows program on a hidden screen.

## Credits

The voice is Piper's Kristin voice, made from LibriVox recordings (public domain). The chime was made for this program (`tools/make_sounds.py`). Most of the quotes come from Sona Daily Wisdom.

## License

Copyright (C) 2026 Carol and Josh (jhdrummer3). GNU Affero General Public License, version 3 or later. See LICENSE.
