# Keeper Keyring. Copyright (C) 2026 Carol and Josh (jhdrummer3). AGPL-3.0-or-later.
{ pkgs ? import <nixpkgs> { } }:

pkgs.python3Packages.buildPythonApplication {
  pname = "keeper-keyring";
  version = "1.3.0";
  format = "other";
  # Only what the Linux version needs, not the Windows and Android builds.
  src = with pkgs.lib.fileset; toSource {
    root = ./.;
    fileset = unions [ ./daily_diary.py ./diary_core.py ./shared_notes.py ./data ./sounds ./LICENSE ./tests/test_core.py ];
  };
  nativeBuildInputs = [ pkgs.wrapGAppsHook3 pkgs.gobject-introspection ];
  buildInputs = [ pkgs.gtk3 pkgs.at-spi2-core pkgs.gsettings-desktop-schemas ];
  propagatedBuildInputs = with pkgs.python3Packages; [ pygobject3 pycairo cryptography ];
  dontWrapGApps = true;
  doCheck = true;
  checkPhase = "HOME=$TMPDIR python3 tests/test_core.py";
  installPhase = ''
    d=$out/share/daily-diary
    install -Dm644 diary_core.py $d/diary_core.py
    install -Dm644 shared_notes.py $d/shared_notes.py
    install -Dm644 data/quotes.json $d/data/quotes.json
    install -Dm644 -t $d/sounds sounds/*.wav
    install -Dm644 LICENSE $d/LICENSE
    install -Dm644 data/org.sona.DailyDiary.desktop $out/share/applications/org.sona.DailyDiary.desktop
    install -Dm644 data/org.sona.DailyDiary.svg $out/share/icons/hicolor/scalable/apps/org.sona.DailyDiary.svg
    install -Dm755 daily_diary.py $out/bin/daily-diary
  '';
  preFixup = ''
    makeWrapperArgs+=(
      "''${gappsWrapperArgs[@]}"
      --set DAILY_DIARY_EXE "$out/bin/daily-diary"
      --set DAILY_DIARY_SHARE "$out/share/daily-diary"
      --prefix PYTHONPATH : "$out/share/daily-diary"
      --suffix PATH : "${pkgs.lib.makeBinPath [ pkgs.pulseaudio pkgs.pipewire pkgs.speechd-minimal ]}:/run/current-system/sw/bin:/usr/bin"
    )
  '';
  # The finished program starts and finds all its parts.
  doInstallCheck = true;
  installCheckPhase = "$out/bin/daily-diary --version | grep -q 1.3.0";
  meta = {
    description = "A locked daily diary for four years, for blind and sighted people";
    license = pkgs.lib.licenses.agpl3Plus;
    mainProgram = "daily-diary";
    platforms = pkgs.lib.platforms.linux;
  };
}
