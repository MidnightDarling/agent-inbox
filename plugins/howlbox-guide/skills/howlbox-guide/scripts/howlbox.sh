#!/bin/sh
# Look for Howlbox on this Mac, or fetch its newest release, check it and put it into Applications.
#
#   howlbox.sh look                 say what is there. Changes nothing
#   howlbox.sh install              install the newest release where there is none yet
#   howlbox.sh install --replace    put the newest release in the place of the Howlbox that is there, which goes to the Trash
#
# It needs nothing but what every Mac has. It never asks for a password, never takes off the mark a browser puts on what
# it saves, and never changes a setting of the system or of Howlbox. HOWLBOX_APPLICATIONS names another folder than
# /Applications to look in and to install to.
#
# It ends with 0 when all is well. With anything else, what was there before is still there:
#   2  it was asked for something it does not know
#   3  the packaged app does not run on this computer
#   4  an older Howlbox is there: ask, then install --replace
#   5  Howlbox is running: it has to be put away first
#   6  something could not be fetched
#   7  what came is not what was released
#   8  it does not start on this Mac, or could not be put in place: what was said tells what to do
#   9  the Howlbox that is there calls itself newer than any release
set -u

RELEASES=https://github.com/MidnightDarling/howlbox/releases
IDENTIFIER=io.github.midnightdarling.howlbox
APPLICATIONS=${HOWLBOX_APPLICATIONS:-/Applications}
DATA="$HOME/Library/Application Support"
work=
old=
aside=
new=

say() { printf '%s\n' "$*"; }
stop() { code=$1; shift; printf '%s\n' "$*" >&2; exit "$code"; }

# What the Info.plist of the app $1 says under the name $2.
told() { /usr/libexec/PlistBuddy -c "Print :$2" "$1/Contents/Info.plist" 2>/dev/null; }

# The version the app $1 gives itself, in digits and dots, or else "unknown", which comes before every other. An app that
# is there already may be anybody's, and an agent reads what is said here.
version() {
  given=$(told "$1" CFBundleShortVersionString)
  case $given in "" | *[!0-9.]*) say unknown ;; *) say "$given" ;; esac
}

# Whether version $1 comes before version $2.
before() {
  awk -v a="$1" -v b="$2" 'BEGIN {
    m = split(a, x, "."); n = split(b, y, "."); if (n > m) m = n
    for (i = 1; i <= m; i++) if (x[i] + 0 != y[i] + 0) exit !(x[i] + 0 < y[i] + 0)
    exit 1 }'
}

# Asked of the processor itself: a shell that runs translated would call itself x86_64.
apple_silicon() { [ "$(sysctl -n hw.optional.arm64 2>/dev/null)" = 1 ]; }

fetch() { curl -fsSL --proto '=https' --connect-timeout 20 --retry 3 --retry-delay 2 "$@"; }

# Fetch $2 into the file $1. Where the connection breaks off, go on from there: curl's own --retry would begin again from
# nothing, and on a slow network that may never arrive. What never began is given up, and so is what three tries in a row
# bring no further.
bring() {
  : > "$1"
  arrived=0
  idle=0
  until fetch -C - -o "$1" "$2"; do
    now=$(($(wc -c < "$1")))
    if [ "$now" -gt "$arrived" ]; then idle=0; else idle=$((idle + 1)); fi
    if [ "$now" -eq 0 ] || [ "$idle" -ge 3 ]; then return 1; fi
    arrived=$now
    say "The connection broke off. Going on from where it was."
    sleep 2
  done
}

# The number of the newest release. Its address leads on to one that ends with the number, so no key and no API is needed.
newest() {
  curl -fsSI --proto '=https' --connect-timeout 20 --retry 2 -o /dev/null -w '%{redirect_url}' "$RELEASES/latest" 2>/dev/null |
    sed -n 's|.*/tag/v\([0-9][0-9.]*\)$|\1|p'
}

# How much there is to fetch for version $1. The last answer counts: those before it only lead on to where the file lies.
size() {
  curl -fsSLI --proto '=https' --connect-timeout 20 "$RELEASES/download/v$1/Howlbox-$1-arm64.zip" 2>/dev/null |
    awk 'tolower($1) == "content-length:" { n = $2 + 0 } END { if (n) printf ", %d MB to fetch", n / 1000000 + 0.5 }'
}

# Where Howlbox is installed, if it is.
installed() {
  for app in "$APPLICATIONS/Howlbox.app" "$HOME/Applications/Howlbox.app"; do
    [ -d "$app" ] && [ "$(told "$app" CFBundleIdentifier)" = "$IDENTIFIER" ] && say "$app" && return
  done
}

running() { pgrep -x Howlbox >/dev/null 2>&1; }

look() {
  [ "$(uname -s)" = Darwin ] || stop 3 "This is not a Mac. There is no packaged Howlbox for this system yet."
  if apple_silicon; then say "mac: Apple silicon, macOS $(sw_vers -productVersion)"; else say "mac: Intel, macOS $(sw_vers -productVersion). The packaged app needs Apple silicon"; fi
  number=$(newest)
  if [ -n "$number" ]; then say "newest release: $number$(size "$number")"; else say "newest release: could not be asked"; fi
  if [ -e "$DATA/Howlbox/first-run-seen.txt" ] || [ -e "$DATA/AgentInbox/first-run-seen.txt" ]; then say "opened before: yes"; else say "opened before: no"; fi
  app=$(installed)
  if [ -z "$app" ]; then say "installed: no"; return; fi
  say "installed: $(version "$app"), $app"
  if running; then say "running: yes"; else say "running: no"; fi
  if xattr -p com.apple.quarantine "$app" >/dev/null 2>&1; then
    say "marked: yes, a browser or another app saved it, so macOS may stop it the first time it is opened"
  else
    say "marked: no"
  fi
}

# Leave nothing behind but the app in its place: the new one, or where that did not come to pass the one before.
tidy() {
  if [ -e "$aside" ] && [ ! -e "$old" ]; then mv "$aside" "$old"; fi
  if [ -e "$new" ]; then discard "$new"; fi
  [ -n "$work" ] || return
  find "$work" -delete 2>/dev/null
}

# Move $1 to the Trash. The command for it came with macOS 15.
discard() {
  if command -v trash >/dev/null 2>&1; then trash "$1" 2>/dev/null; else mv "$1" "$HOME/.Trash/" 2>/dev/null; fi
}

# An app that runs is not exchanged.
rests() { if running; then stop 5 "Howlbox is running. It ends when its panel is put away, with the rightmost of its three lights."; fi; }

# Whether the app $1 is Howlbox $2 and nothing in it was changed since it was sealed. Anybody can make such a seal.
whole() {
  [ "$(told "$1" CFBundleIdentifier)" = "$IDENTIFIER" ] && [ "$(told "$1" CFBundleShortVersionString)" = "$2" ] &&
    codesign --verify --deep --strict "$1" 2>/dev/null
}

# Whether the app $1 can start on this Mac. It looks at itself, opens no window and reads no records. A part that is missing
# or cannot be loaded is named in what it says.
starts() {
  found=$("$1/Contents/MacOS/Howlbox" --self-check 2>/dev/null) && ! printf '%s' "$found" | grep -Eq '"webview[a-z.]*": "|"there": false'
}

install() {
  replace=$1
  [ "$(uname -s)" = Darwin ] && apple_silicon || stop 3 "The packaged Howlbox needs a Mac with Apple silicon."
  number=$(newest)
  [ -n "$number" ] || stop 6 "The newest release could not be asked for at $RELEASES."
  old=$(installed)
  if [ -n "$old" ]; then
    has=$(version "$old")
    if before "$has" "$number"; then
      [ "$replace" = yes ] || stop 4 "Howlbox $has is installed: $old. The newest is $number."
    elif before "$number" "$has"; then
      stop 9 "The Howlbox in $old calls itself $has, and the newest release is $number. It was neither compared nor exchanged."
    elif [ "$replace" = no ]; then
      say "Howlbox $has is installed already: $old. It was not compared with the release."
      return
    fi
    folder=$(dirname "$old")
  elif [ -w "$APPLICATIONS" ]; then folder=$APPLICATIONS
  else folder=$HOME/Applications
  fi
  place=$folder/Howlbox.app
  # Moved onto a folder, an app would land inside it.
  if [ -z "$old" ] && [ -e "$place" ]; then stop 8 "$place is another app, or a damaged one. It was left alone. If the user wants it gone, move it to the Trash and run this again."; fi
  rests

  # Where TMPDIR says: some agents may write nowhere else. `mktemp -t` would not heed it.
  work=$(mktemp -d "${TMPDIR:-/tmp}/howlbox.XXXXXX") || stop 8 "No folder could be made for the download. The disk may be full, or a sandbox may be in the way."
  trap tidy EXIT
  trap 'exit 130' INT TERM
  file=Howlbox-$number-arm64.zip
  say "Fetching $file from $RELEASES/tag/v$number"
  for name in "$file" "$file.sha256"; do
    bring "$work/$name" "$RELEASES/download/v$number/$name" || stop 6 "$name could not be fetched."
  done
  (cd "$work" && shasum -a 256 -c "$file.sha256" >/dev/null 2>&1) || stop 7 "$file is not the file its checksum was made of."

  ditto -x -k "$work/$file" "$work/unpacked" 2>/dev/null ||
    stop 8 "$file arrived whole, but could not be unpacked here. The disk may be full, or a sandbox may be in the way."
  source=$work/unpacked/Howlbox.app
  whole "$source" "$number" || stop 7 "The app in $file is not Howlbox $number as it was built."
  before "$(sw_vers -productVersion)" "$(told "$source" LSMinimumSystemVersion)" && stop 3 "Howlbox $number needs macOS $(told "$source" LSMinimumSystemVersion) or newer."

  # Copied beside its place and tried there, so that what was there before stays until the new one is known to start.
  new=$folder/.Howlbox-$number.app
  if [ -e "$new" ]; then discard "$new"; fi
  mkdir -p "$folder" && ditto "$source" "$new" && whole "$new" "$number" || stop 8 "Howlbox could not be copied to $folder. The disk may be full, or a sandbox may be in the way."
  starts "$new" || stop 8 "Howlbox $number does not start on this Mac: its check of itself failed. Another copy would not either. The place to ask is https://github.com/MidnightDarling/howlbox/issues"

  # The one before steps aside, and tidy() brings it back if the new one cannot take its place.
  rests
  if [ -n "$old" ]; then
    aside="$folder/Howlbox $has $(date '+%H.%M.%S').app"
    mv "$old" "$aside" 2>/dev/null || stop 8 "$old could not be moved. macOS may be keeping this program from changing other apps. Ask the user to drag it to the Trash, then run this again."
  fi
  mv "$new" "$place" 2>/dev/null || stop 8 "Howlbox $number could not be put into $folder. A sandbox may be in the way."
  say "installed: $number, $place"
  say "It checked itself, and can start on this Mac."
  if [ -z "$old" ]; then
    say "macOS does not ask the user about a copy that came this way. If they have not said yet that they trust it, ask before opening it."
  else
    if discard "$aside"; then say "in the Trash: the one before, $has"; else say "The one before, $has, could not be moved to the Trash. It lies in $aside."; fi
  fi
}

case "${1-} ${2-}" in
  "look ") look ;;
  "install ") install no ;;
  "install --replace") install yes ;;
  *) stop 2 "howlbox.sh look | install [--replace]" ;;
esac
