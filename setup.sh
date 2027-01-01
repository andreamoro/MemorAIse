#!/usr/bin/env bash
# Sets up MemorAIse! on Linux and macOS. On Windows, use setup.ps1.
#
# From https://github.com/andreamoro/MemorAIse. If the other files are beside it, it uses those. Otherwise it downloads them from there.
#
#   bash setup.sh
#       shows the settings in place, and asks what to do: install or update the server, change its settings,
#       connect a project's folder, or remove the server.
#       Where nobody can answer, it installs the server for this computer only
#   bash setup.sh --lan
#       installs or updates the server, and lets other computers on your network reach it. Asks whether to start it with
#       the computer, and whether to open its port in the firewall
#   bash setup.sh --lan --autostart yes --firewall yes
#       answers the questions beforehand, with yes or no. Where nobody can answer, it starts with the computer and
#       the firewall stays as it is
#   bash setup.sh --search llama.cpp
#       installs or updates the server, and answers beforehand how search by meaning works: built-in (needs nothing else),
#       none (by words only), llama.cpp (installs it if it is missing, downloads the EmbeddingGemma model and keeps it running), or the address of an
#       embedding server that already runs. Where nobody can answer, a new server uses the built-in model
#   bash setup.sh --text-model yes
#       answers beforehand whether Ministral 3 3B writes drafts in Reduce topics, with yes or no. It installs llama.cpp if that is
#       missing, and the server downloads the model (2.15 GB). Where nobody can answer, there is none
#   curl -fsSL http://SERVER:7400/setup.sh | bash
#       on another computer, in a project's folder. The script that a running server hands out never installs a server:
#       without options it connects to the one it came from
#   bash setup.sh connect http://SERVER:7400
#       the same with this file. Run in a project's folder: connects agents to that project. It shows a code, and waits until you allow
#       this computer in the dashboard. With a project file in the folder, or once allowed, it doesn't ask for that.
#       The first time in a folder it asks which agents. After that it updates those. Or name the ones to connect at the end: claude, qwen, vibe.
#   curl -fsSL http://SERVER:7400/setup.sh | bash -s -- agents
#       in a connected folder: lists the agents, to connect or disconnect them. To name them instead: connect qwen, or remove qwen
#   bash setup.sh uninstall
#       stops the server and removes the service and the firewall rule. Your data stays.
#
# To update, run the first command again. It backs up your data first and keeps your settings. In the unzipped folder of a new version it
# installs that one. The installed copy, ~/MemorAIse/setup.sh, gets the newest version from the git repository, with update.sh.
# Without the other files, with the same options after  bash -s -- :
#   curl -fsSL https://raw.githubusercontent.com/andreamoro/MemorAIse/main/setup.sh | bash

set -euo pipefail

SERVER=""               # a running server writes its address here when it hands out this script

REPOSITORY="${MEMORAISE_REPOSITORY:-andreamoro/MemorAIse}"          # the GitHub repository to install from
SOURCE="${MEMORAISE_SOURCE:-https://raw.githubusercontent.com/$REPOSITORY/main}"
FOLDER="${MEMORAISE_FOLDER:-$HOME/MemorAIse}"
FILES="server.py server.py.lock lance_copy.py lance_copy.py.lock connect.py memories.py agents/claude.py agents/qwen.py agents/vibe.py dashboard/pages.py dashboard/parts.py dashboard/dashboard.js dashboard/editor.js dashboard/style.css dashboard/icons.json docs/install.md docs/connect-agents.md docs/daily-use.md docs/dashboard.md docs/settings.md docs/backup.md docs/faq.md docs/troubleshooting.md docs/add-an-agent.md docs/credits.md docs/how-it-works.md docs/README.md setup.sh update.sh delete-backup.sh setup.ps1 README.md comparison.md CHANGELOG.md LICENSE NOTICE"

DATA="${XDG_DATA_HOME:-}"; case "$DATA" in /*) ;; *) DATA="$HOME/.local/share" ;; esac
DATA="$DATA/MemorAIse/MemorAIse.db"            # where the database goes, apart from the program
CONFIG="${XDG_CONFIG_HOME:-}"; case "$CONFIG" in /*) ;; *) CONFIG="$HOME/.config" ;; esac
CONFIG="$CONFIG/MemorAIse/MemorAIse.toml"      # and the settings
[ "$FOLDER" = "$HOME/MemorAIse" ] || { DATA="$FOLDER/MemorAIse.db"; CONFIG="$FOLDER/MemorAIse.toml"; }        # a second server must not share them
SETTINGS="$CONFIG"; [ -f "$CONFIG" ] || SETTINGS="$FOLDER/MemorAIse.toml"      # up to 0.23 they were in the program's folder

say() { printf '%s\n' "$@"; }
stopped() {             # stopped WHAT WHY: a failure is plain at a glance, in red where the terminal can show it
  if [ -t 2 ] && [ -z "${NO_COLOR:-}" ] && [ "${TERM:-dumb}" != dumb ]; then printf '\n\033[31m✗\033[0m \033[1m%s\033[0m %s\n' "$1" "$2" >&2
  else printf '\n✗ %s %s\n' "$1" "$2" >&2; fi
}
fail() { stopped "Setup stopped:" "$*"; exit 1; }
ask() {                 # ask QUESTION DEFAULT: prints yes or no, or back. The keyboard is /dev/tty, because the script itself can arrive through standard input
  local answer=""
  if { : < /dev/tty; } 2>/dev/null; then
    printf '%s [%s%s] ' "$1" "$([ "$2" = yes ] && echo Y/n || echo y/N)" "${BACK:+, 0 = back}" > /dev/tty
    read -r answer < /dev/tty || true
  fi
  case "$answer${BACK:+.}" in 0.) echo back ;; [Yy]*) echo yes ;; [Nn]*) echo no ;; *) echo "$2" ;; esac
}

header() { say "" "MemorAIse! ver ${1:-unknown}" "$2" ""; }          # header VERSION WHERE: every start of setup.sh, update.sh and the connect command opens with this
program_header() {      # the server on this computer, or the one that this setup brings
  if [ -f "$FOLDER/memoraise" ] && [ -f "$SETTINGS" ]; then header "$(version "$FOLDER")" "Installed in $FOLDER"
  else header "$(version "$SOURCE")" "Not installed on this computer yet"; fi
}
version() {             # version FOLDER: of the MemorAIse! in it, or at an address
  local text; case "$1" in http*) text="$(curl -fsSL "$1/CHANGELOG.md" 2>/dev/null || true)" ;; *) text="$(cat "$1/CHANGELOG.md" 2>/dev/null || true)" ;; esac
  sed -n 's/^## \[\([0-9][^]]*\)\].*/\1/p' <<< "$text" | sed -n 1p
}
older() {               # older A B: whether version A came before B
  awk -v a="$1" -v b="$2" 'BEGIN { split(a, x, "."); split(b, y, "."); for (n = 1; n <= 4; n++) if (x[n] + 0 != y[n] + 0) exit !(x[n] + 0 < y[n] + 0); exit 1 }'
}

can_ask() { { : < /dev/tty; } 2>/dev/null; }
leave() { say "" "Nothing was changed."; [ -z "${MEMORAISE_PREPARE:-}" ] || exit 1; exit 0; }           # so that update.sh doesn't go on
BACK=""                 # what 0 does in a question below a menu: go one step back. Empty in the first menu, where 0 is Exit
RETURN="Return to the previous menu"
WENT=""                 # back, after a question that was answered with 0
choose() {              # choose QUESTION DEFAULT ANSWER...: prints the number of the chosen answer. 0 = exit or back, which the caller does
  local question="$1" default="$2" answer n=0; shift 2
  { say "" "$question"; for answer in "$@"; do n=$((n + 1)); say "  $n  $answer"; done; say "  0  ${BACK:-Exit}"; } > /dev/tty
  while true; do
    printf 'Number [%s]: ' "$default" > /dev/tty
    read -r answer < /dev/tty || fail "nothing was changed"
    answer="${answer:-$default}"
    case "$answer" in *[!0-9]*|????*) ;; *) if [ "$answer" -ge 0 ] && [ "$answer" -le $# ]; then echo "$answer"; return; fi ;; esac
    say "Type a number from 0 to $#." > /dev/tty
  done
}
ask_folder() {          # ask_folder QUESTION FILE MISSING: prints a folder that holds FILE, or any folder if FILE is empty. Enter means the current folder
  local answer
  while true; do
    printf '\n%s\n%s[%s]: ' "$1" "${BACK:+0 = back }" "$PWD" > /dev/tty
    read -r answer < /dev/tty || fail "nothing was changed"
    if [ "$answer${BACK:+.}" = 0. ]; then echo 0; return; fi
    answer="${answer#[\"\']}"; answer="${answer%[\"\']}"; answer="${answer:-$PWD}"
    case "$answer" in "~"|"~/"*) answer="$HOME${answer#\~}" ;; esac
    if (cd "$answer" 2>/dev/null && { [ -z "$2" ] || compgen -G "$2" > /dev/null; }); then (cd "$answer" && pwd); return; fi
    if [ -d "$answer" ]; then say "There is no $2 in $answer. $3" > /dev/tty; else say "There is no folder $answer." > /dev/tty; fi
  done
}

here="$(cd "$(dirname "${BASH_SOURCE[0]:-/nonexistent}")" 2>/dev/null && pwd || true)"
if [ -z "${MEMORAISE_SOURCE:-}" ] && [ -f "${BASH_SOURCE[0]:-}" ] && [ -f "$here/server.py" ]; then SOURCE="$here"; fi

get() {                 # get NAME TARGET
  [ -z "$SERVER" ] || fail "this script came from the server at $SERVER, and only connects computers to it. To install another server, use setup.sh from https://github.com/andreamoro/MemorAIse"
  case "$SOURCE" in
    http*) curl -fsSL "$SOURCE/$1" -o "$2" || fail "could not download $SOURCE/$1" ;;
    *) cp "$SOURCE/$1" "$2" ;;
  esac
}

# ------------------------------------------------------------ service

# service start|stop|remove [AUTOSTART] [NAME], or: service autostart, which prints yes or no, or nothing if it isn't installed.
# NAME is memoraise, or memoraise-embeddings for the embedding server that this script set up
service() {
  local name="${3:-memoraise}" about="MemorAIse!, shared project memories" word command="" words=""
  local unit="$HOME/.config/systemd/user/$name.service" wanted=default.target
  local plist="$HOME/Library/LaunchAgents/$name.plist"
  local ctl="systemctl --user"
  set -- "$1" "${2:-}" "$FOLDER/.venv/bin/python" "$FOLDER/server.py" --config "$CONFIG" serve
  if [ "$name" != memoraise ]; then about="The embedding server for MemorAIse!"; set -- "$1" "$2" "$FOLDER/embedding-server"; fi
  for word in "${@:3}"; do command="$command \"$word\""; words="$words<string>$word</string>"; done
  if [ "$(id -u)" = 0 ]; then unit="/etc/systemd/system/$name.service"; wanted=multi-user.target; ctl=systemctl; fi

  if [ "$(uname)" = Darwin ]; then
    if [ "$1" = autostart ]; then [ ! -f "$plist" ] || echo yes; [ ! -f "$FOLDER/$name.plist" ] || echo no; return; fi
    launchctl bootout "gui/$(id -u)/$name" 2>/dev/null || true
    if [ "$1" = stop ]; then                                   # that finishes in the background
      for _ in $(seq 40); do launchctl print "gui/$(id -u)/$name" >/dev/null 2>&1 || break; sleep 0.5; done; return
    fi
    rm -f "$plist" "$FOLDER/$name.plist"
    if [ "$1" = remove ]; then return; fi
    if [ "$2" = no ]; then plist="$FOLDER/$name.plist"; fi          # macOS loads only what is in LaunchAgents by itself
    mkdir -p "$(dirname "$plist")"
    local log=server; [ "$name" = memoraise ] || log=embedding-server
    cat > "$plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$name</string>
  <key>ProgramArguments</key><array>$words</array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>StandardOutPath</key><string>$FOLDER/$log.log</string>
  <key>StandardErrorPath</key><string>$FOLDER/$log.log</string>
</dict></plist>
PLIST
    # bootout finishes in the background, so the first try can come too early
    for _ in 1 2 3 4 5; do launchctl bootstrap "gui/$(id -u)" "$plist" 2>/dev/null && return; sleep 1; done
    return 1
  fi

  if [ "$1" = autostart ]; then
    [ -f "$unit" ] || return 0
    $ctl is-enabled --quiet "$name" 2>/dev/null && echo yes || echo no; return
  fi
  $ctl show-environment >/dev/null 2>&1 || return 1            # no systemd here
  if [ "$1" = stop ]; then $ctl stop "$name" 2>/dev/null; return; fi
  if [ "$1" = remove ]; then $ctl disable --now "$name" 2>/dev/null || true; rm -f "$unit"; $ctl daemon-reload; return; fi
  mkdir -p "$(dirname "$unit")"
  cat > "$unit" <<UNIT
[Unit]
Description=$about
After=network.target

[Service]
ExecStart=${command# }
Restart=on-failure
RestartSec=3

[Install]
WantedBy=$wanted
UNIT
  $ctl daemon-reload && $ctl "$([ "$2" = yes ] && echo enable || echo disable)" "$name" >/dev/null 2>&1 && $ctl restart "$name" || return 1
  if [ "$2" = yes ] && [ "$(id -u)" != 0 ] && ! loginctl enable-linger 2>/dev/null; then
    say "To keep it running while you are logged out, run: sudo loginctl enable-linger $(id -un)"
  fi
}

# ------------------------------------------------------------ firewall

as_root() { if [ "$(id -u)" = 0 ]; then "$@" < /dev/null; else sudo "$@" < /dev/null; fi; }

APPS=/usr/libexec/ApplicationFirewall/socketfilterfw
firewall_in_use() {     # prints the firewall that is switched on here, if it is one of those we know
  if [ "$(uname)" = Darwin ]; then ! "$APPS" --getglobalstate 2>/dev/null | grep -qi 'enabled' || echo macos
  elif grep -qs '^ENABLED=yes' "${UFW_CONF:-/etc/ufw/ufw.conf}"; then echo ufw
  elif systemctl is-active --quiet firewalld 2>/dev/null; then echo firewalld; fi
}

network_cards() {       # the cards that a local network can be on, best first. Not those of VPNs, Docker and virtual machines
  local virtual='^(lo|docker|br-|veth|virbr|vmnet|vboxnet|tun|tap|wg|tailscale|zt|ppp|utun|awdl|llw|bridge|cni|flannel|podman|lxc|lxd|nordlynx|proton)'
  if [ "$(uname)" = Darwin ]; then { route -n get default 2>/dev/null | sed -n 's/.*interface: //p'; ifconfig -l | tr ' ' '\n' | grep '^en'; }
  else { ip -4 route show default 2>/dev/null | sed -n 's/.* dev \([^ ]*\).*/\1/p'; ip -o -4 addr show scope global 2>/dev/null | awk '{print $2}'; }
  fi | grep -Ev "$virtual" | awk '!seen[$0]++'
}

addresses() {           # this computer's addresses on local networks, best first
  local card found=""
  for card in $(network_cards); do
    if [ "$(uname)" = Darwin ]; then found="$found $(ipconfig getifaddr "$card" 2>/dev/null || true)"
    else found="$found $(ip -o -4 addr show dev "$card" scope global 2>/dev/null | awk '{sub("/.*", "", $4); print $4}')"; fi
  done
  found="$(printf '%s\n' $found | grep -v '^169\.254' || true)"
  [ -n "$found" ] || found="$(hostname -I 2>/dev/null | awk '{print $1}')"
  [ -n "$found" ] || found="$(hostname)"
  printf '%s\n' $found
}

local_network() {       # such as 192.168.1.0/24
  local card
  for card in $(network_cards); do
    ip -4 route show dev "$card" scope link 2>/dev/null | awk '$1 ~ /\// && $1 !~ /^169\.254/ {print $1; exit}'
  done | head -1
}

tailscale_here() {      # if Tailscale runs here: this computer's address in it, then its name there if it has one
  local command python state; command="$(command -v tailscale || echo /Applications/Tailscale.app/Contents/MacOS/Tailscale)"
  python="$FOLDER/.venv/bin/python"; [ -x "$python" ] || python="$(command -v python3 || true)"
  [ -x "$command" ] && [ -n "$python" ] || return 0
  state="$("$command" status --json --peers=false 2>/dev/null < /dev/null || true)"
  printf '%s' "$state" | "$python" -c '
import json, sys
d = json.load(sys.stdin); me = d["Self"]
if d["BackendState"] == "Running":
    print(next(a for a in me["TailscaleIPs"] if "." in a), me["DNSName"].strip(".") if (d.get("CurrentTailnet") or {}).get("MagicDNSEnabled") else "")' 2>/dev/null || true
}

networks() {            # from where the firewall should let others in: the local network, and Tailscale's if it runs here
  local near; near="$(local_network)"
  [ -z "$near" ] || echo "$near$([ -z "$(tailscale_here)" ] || echo " 100.64.0.0/10")"
}

open_to_all() {         # open_to_all PORTS: whether firewalld lets everybody in anyway, as on Fedora Workstation
  [ "$(firewall_in_use)" = firewalld ] && firewall-cmd --list-ports 2>/dev/null < /dev/null | tr ' ' '\n' | awk -F'[-/]' -v first="${1%%-*}" -v last="${1##*-}" '
    $NF == "tcp" && $1 <= first + 0 && (NF == 3 ? $2 : $1) >= last + 0 { found = 1 } END { exit !found }'
}

firewall_rule() {       # firewall_rule add|remove KIND WHAT NETWORKS, where WHAT is the port or range, or on macOS the program
  local network rule
  for network in ${4:-program}; do
  rule="rule family=\"ipv4\" source address=\"$network\" port port=\"$3\" protocol=\"tcp\" accept"
  case "$2 $1" in
    "ufw add") as_root ufw allow from "$network" to any port "${3/-/:}" proto tcp ;;
    "ufw remove") as_root ufw delete allow from "$network" to any port "${3/-/:}" proto tcp ;;
    firewalld*) as_root firewall-cmd --quiet "--$1-rich-rule=$rule" && as_root firewall-cmd --quiet --permanent "--$1-rich-rule=$rule" ;;
    "macos add") as_root "$APPS" --add "$3" && as_root "$APPS" --unblockapp "$3" ;;
    "macos remove") as_root "$APPS" --remove "$3" ;;
  esac >/dev/null || return 1
  done
}

close_firewall() {      # removes the rule that this script added, and no other
  [ -f "$FOLDER/firewall-rule" ] || return 0
  local kind what network; IFS='|' read -r kind what network < "$FOLDER/firewall-rule"
  if firewall_rule remove "$kind" "$what" "$network"; then rm -f "$FOLDER/firewall-rule"
  else say "The firewall rule for $what is still there, because removing it needs your administrator password."; fi
}

# ------------------------------------------------------------ settings, read from and written to a TOML file line by line

DRAFT="" KEY="" AUTOSTART="" KIND="" NETWORK="" DATABASE="" STOPPED="" SEARCH="" TEXT=""
temporary() { [ -n "${part:-}" ] || { part="$(mktemp -d)"; trap 'rm -rf "$part" "$FOLDER/.next"; [ -z "$STOPPED" ] || service start "$AUTOSTART"' EXIT; }; }

# setting FILE SECTION NAME [VALUE]: prints the value as it is written there, or puts another in its place. Comments stay
setting() {
  awk -v section="[$2]" -v name="$3" -v value="${4:-}" -v write="$([ $# = 4 ] && echo 1)" '
    function add() { if (write && !done) print name " = " value; done = 1 }
    /^\[/ { if (inside) add(); inside = index($0, section) == 1 }
    inside && !done && match($0, "^" name "[ \t]*=[ \t]*") {
      start = substr($0, 1, RLENGTH); rest = substr($0, RLENGTH + 1); done = 1
      if (!match(rest, /^("[^"]*"|\[[^]]*\]|[^ \t#]+)/) || rest ~ /^\[[^]]*$/) {     # such as a list over several lines
        if (!write) print "(set by hand)"
        exit 3 * (write + 0)
      }
      if (!write) { print substr(rest, 1, RLENGTH); exit }
      print start value substr(rest, RLENGTH + 1); next
    }
    write { print }
    END { if (write && !done) { if (!inside) print "\n" section; add() } }' "$1"
}
change() {              # change SECTION NAME VALUE, in the draft
  if setting "$DRAFT" "$@" > "$DRAFT.new"; then mv "$DRAFT.new" "$DRAFT"; else fail "$2 under [$1] in MemorAIse.toml was changed by hand in a way that can't be updated here. Edit the file"; fi
}
plain() { tr -d "\"'[]" | sed 's/, */ /g'; }
host_in() { setting "$1" server host | plain; }
ports_in() { setting "$1" server port | plain | tr -d ' '; }
backup_in() {           # backup_in FILE NAME: the value, or what the server uses if the file doesn't have it
  local value; value="$(setting "$1" backup "$2" | plain)"
  if grep -q "^$2 *=" "$1"; then echo "$value"; else case "$2" in times) echo 03:00 ;; keep_days) echo 5 ;; folder) echo backups ;; esac; fi
}
database_in() {         # the database's whole path
  local value; value="$(setting "$1" storage database)"; value="${value#[\"\']}"; value="${value%[\"\']}"
  case "$value" in /*) echo "$value" ;; "~/"*) echo "$HOME${value#\~}" ;; *) echo "$(dirname "$SETTINGS")/$value" ;; esac
}
prompt() {              # prompt QUESTION CURRENT: prints the answer, or CURRENT after Enter
  local answer
  printf '%s%s%s: ' "$1" "${BACK:+. 0 = back}" "${2:+ [$2]}" > /dev/tty
  read -r answer < /dev/tty || fail "nothing was changed"
  echo "${answer:-$2}"
}

firewall_now() {        # firewall_now PORTS: none, unknown, open or closed
  local kind; kind="$(firewall_in_use)"
  case "$kind" in
    "") echo none ;;
    macos) if grep -qs '^macos' "$FOLDER/firewall-rule"; then echo open; else echo closed; fi ;;
    *) if [ -z "$(local_network)" ]; then echo unknown
       else case "$(cat "$FOLDER/firewall-rule" 2>/dev/null) " in "$kind|$1|$(local_network) "*) echo open ;; *) echo closed ;; esac; fi ;;
  esac
}

# ------------------------------------------------------------ search by meaning, through an embedding server

MODEL=https://huggingface.co/unsloth/embeddinggemma-300m-GGUF/resolve/6661a6504c30d8304af13455cb4a5d4f5bc6011f/embeddinggemma-300M-BF16.gguf
GGUF="$FOLDER/models/${MODEL##*/}"                            # beside it, while it is downloaded: .part, .size (of the whole file) and .problem
TEXT_GGUF="$FOLDER/models/text/Ministral-3-3B-Instruct-2512-Q4_K_M.gguf"       # the server downloads it, see TEXT_MODEL in server.py
UNASKED=http://127.0.0.1:8081/v1/embeddings                    # up to 0.32 this was in the settings without anybody choosing it

local_curl() { curl -s --noproxy localhost,127.0.0.1 --connect-timeout 3 "$@"; }
embeds() {              # embeds URL MODEL [TEXT]: whether an embedding server answers there
  local_curl -f --max-time 20 -H 'Content-Type: application/json' -d "{\"model\": \"$2\", \"input\": \"${3:-hello}\"}" "$1" 2>/dev/null | grep -Eq '"embedding" *: *\[ *-?[0-9]'
}
url_in() { setting "$1" search embedding_url | plain; }
model_in() { setting "$1" search embedding_model | plain; }

find_llama() {          # prints the llama.cpp program that is installed here. Packages bring llama-server, its own installer brings only llama
  local name place
  for name in llama-server llama; do
    for place in "$(command -v $name || true)" "$HOME/.local/bin/$name" "/opt/homebrew/bin/$name" "/usr/local/bin/$name" "/home/linuxbrew/.linuxbrew/bin/$name"; do
      [ -x "$place" ] || continue
      if [ $name = llama ]; then "$place" service --help 2>/dev/null | grep -q '^ *run ' || continue
      else "$place" --version >/dev/null 2>&1 || continue; fi
      echo "$place"; return
    done
  done
}

downloading() {         # prints how far the model is, or nothing if it isn't being downloaded
  [ -f "$GGUF.size" ] || return 0
  local size have; size="$(cat "$GGUF.size")"; have="$(cat "$GGUF.part" 2>/dev/null | wc -c | tr -d ' ')"
  if [ -n "$size" ]; then echo "$((have * 100 / size))%"; else echo "$((have / 1000000)) MB so far"; fi
  if [ -f "$GGUF.problem" ] && ! [ "$GGUF.part" -nt "$GGUF.problem" ]; then echo " (stopped: $(cat "$GGUF.problem"). It tries again by itself)"; fi
}

show_search() {         # show_search FILE: how search by meaning works with these settings
  local url; url="$(url_in "$1")"
  if [ "$SEARCH" = llama.cpp ]; then echo "EmbeddingGemma in llama.cpp, which this setup gets and starts"
  elif [ "$(setting "$1" search vectors)" = false ]; then echo "off, so search is by words only"
  elif [ -z "$url" ]; then
    if [ "$(setting "$1" search built_in_model)" = false ]; then echo "off, so search is by words only"; else echo "the built-in model"; fi
  elif [ -f "$FOLDER/embedding-server" ] && [ -f "$GGUF.size" ]; then echo "the built-in model, until EmbeddingGemma is downloaded: $(downloading | tr -d '\n')"
  elif embeds "$url" "$(model_in "$1")"; then
    if [ -f "$FOLDER/embedding-server" ]; then echo "EmbeddingGemma in llama.cpp, at $url"; else echo "the embedding server at $url"; fi
  else echo "the built-in model, because no embedding server answers at $url"; fi
}

use_server() {          # use_server ADDRESS: puts an embedding server that runs already in the draft, if it really gives embeddings
  local url="${1%/}" names name model=""
  case "$url" in http://*|https://*) ;; *) url="http://$url" ;; esac
  case "$url" in *[\"\\\ \#]*) return 1 ;; */embeddings) ;; */v1) url="$url/embeddings" ;; *) url="$url/v1/embeddings" ;; esac
  names="$(local_curl -f --max-time 10 "${url%/embeddings}/models" 2>/dev/null | grep -o '"id" *: *"[^"\\]*"' | sed 's/.*"\([^"]*\)"$/\1/' || true)"
  # Models of the same name need the same name here, because the limits for overlaps were measured with it
  if [ -z "$names" ] || printf '%s\n' "$names" | grep -qi embeddinggemma; then
    if embeds "$url" embeddinggemma; then model=embeddinggemma; fi
  fi
  if [ -z "$model" ]; then
    name="$(printf '%s\n' "$names" | grep -i embed | head -1 || true)"; name="${name:-$(printf '%s\n' "$names" | head -1)}"
    [ -n "$name" ] && embeds "$url" "$name" || return 1
    model="$name"
  fi
  if ! embeds "$url" "$model" "$(printf 'long text %.0s' $(seq 400))"; then
    say "It refuses long texts, so search by meaning would miss long entries." "For those, llama-server needs the options -b 2048 -ub 2048."
  fi
  change search embedding_url "\"$url\""; change search embedding_model "\"$model\""; change search vectors true
}

use_built_in() { change search vectors true; change search built_in_model true; change search embedding_url '""'; }
use_none() { change search vectors false; change search embedding_url '""'; }

edit_search() {         # asks how search by meaning works. Sets SEARCH, and the draft unless something has to be installed first
  local program url="" known default=1 value; WENT=""
  program="$(find_llama)"; known="$(url_in "$DRAFT")"
  if [ -f "$FOLDER/embedding-server" ] && [ -n "$known" ]; then default=2
  else
    for value in "$known" "$UNASKED" http://127.0.0.1:8080/v1/embeddings; do
      if [ -n "$value" ] && embeds "$value" "$([ "$value" = "$known" ] && model_in "$DRAFT" || echo embeddinggemma)"; then url="$value"; default=3; break; fi
    done
    if [ $default = 1 ] && [ -n "$program" ]; then default=2; fi
  fi
  if [ "$(setting "$DRAFT" search vectors)" = false ]; then default=4; fi
  say "" "A small AI model on this computer can compare texts by meaning. Search then" "finds the same thing in other words too, and MemorAIse! points out overlaps" "and duplicates. It's optional." > /dev/tty
  while true; do
    value="$(choose "Which model should do that?" $default \
      "The built-in model. Finds less, but needs nothing else. 135 MB" \
      "EmbeddingGemma. Finds more, and needs llama.cpp$([ -n "$program" ] && echo ", which is here" || echo ", which this installs")$([ -f "$GGUF" ] || echo ". 612 MB")" \
      "An embedding server that already runs$([ -z "$url" ] || echo ", such as the one found at $url")" \
      "None. Search goes by words only, and there are no possible overlaps")"
    case "$value" in
      0) if [ -n "$BACK" ]; then WENT=back; return; fi; leave ;;
      1) SEARCH=built-in; use_built_in; return ;;
      2) SEARCH=llama.cpp; change search vectors true; return ;;
      4) SEARCH=none; use_none; return ;;
      3)
        value="$(prompt "Its address, such as http://192.168.1.20:8081" "$url")"
        if [ "$value${BACK:+.}" = 0. ]; then continue; fi
        if [ -n "$value" ] && use_server "$value" > /dev/tty; then SEARCH=server; return; fi
        say "No embedding server answers there." > /dev/tty ;;
    esac
  done
}

ask_search() {          # before an installation or an update: asks only if nobody chose yet
  local new="$1"
  case "$SEARCH" in
    "") if can_ask && { [ -n "$new" ] || { [ "$(url_in "$DRAFT")" = "$UNASKED" ] && [ "$(setting "$DRAFT" search vectors)" != false ] && [ ! -f "$FOLDER/embedding-server" ] && ! embeds "$UNASKED" embeddinggemma; }; }; then edit_search; fi ;;
    built-in) use_built_in ;;
    none) use_none ;;
    llama.cpp) change search vectors true ;;
    http*) use_server "$SEARCH" || fail "no embedding server answers at $SEARCH, so nothing was changed"; SEARCH=server ;;
  esac
}

need_llama() {          # prints the llama.cpp program, and installs it first if it is missing. Everything else goes to stderr
  local program; program="$(find_llama)"
  if [ -z "$program" ]; then
    say "Installing llama.cpp with its own installer, https://llama.app/install.sh ..." >&2
    curl -LsSf https://llama.app/install.sh | sh >&2 || true
    program="$(find_llama)"
    [ -n "$program" ] || { say "llama.cpp could not be installed." >&2; return 1; }
  fi
  echo "$program"
}

edit_text() {           # asks whether a text model writes drafts. Sets TEXT, and the draft unless llama.cpp has to be installed first
  local program now=no answer; program="$(find_llama)"; WENT=""
  if [ -f "$FOLDER/memoraise" ] && ! grep -q '^TEXT_MODEL ' "$FOLDER/server.py"; then say "Update the server first. Then it can use a text model." > /dev/tty; return; fi
  case "$(setting "$DRAFT" text_model program)" in ""|'""') ;; *) now=yes ;; esac
  { say "" "A second model, Ministral 3 3B, can suggest clearer wording, and one text for" "several topics. You accept, edit or refuse. It runs on this computer too, in"
    say "llama.cpp. It's optional: without it, you write these texts yourself."
    [ -f "$TEXT_GGUF" ] || say "  Download  2.15 GB, in the background"
    say "  Memory    3 GB, only while it writes"
    [ -n "$program" ] || say "  Also      installs llama.cpp"; } > /dev/tty
  answer="$(ask "Use it?" $now)"
  if [ "$answer" = back ]; then WENT=back; return; fi
  TEXT="$answer"
  if [ "$TEXT" = no ]; then change text_model program '""'; elif [ -n "$program" ]; then change text_model program "\"$program\""; fi
}

apply_text() {          # after the questions: writes the choice into the draft. The server downloads the model and runs it itself
  local program=""
  [ -n "$TEXT" ] || return 0
  if [ "$TEXT" = yes ]; then
    program="$(need_llama)" || { program=""; say "So there are no drafts. To try again, change number 8 of the settings."; }
    if [ -n "$program" ] && [ ! -f "$TEXT_GGUF" ]; then say "Ministral 3 3B is downloaded in the background." "The dashboard shows how far it is, on the Projects page and in the Settings."; fi
  fi
  change text_model program "\"$program\""
}

show_text() {           # show_text FILE
  case "$(setting "$1" text_model program)" in
    ""|'""') if [ "$TEXT" = yes ]; then echo "Ministral 3 3B. This setup gets llama.cpp for it"; else echo "none"; fi ;;
    *) if [ -f "$TEXT_GGUF" ]; then echo "Ministral 3 3B, installed"
       elif [ -s "${TEXT_GGUF%.gguf}.size" ]; then echo "Ministral 3 3B, downloading: $(($(cat "${TEXT_GGUF%.gguf}.part" 2>/dev/null | wc -c) * 100 / $(cat "${TEXT_GGUF%.gguf}.size")))%"
       else echo "Ministral 3 3B, not downloaded yet"; fi ;;
  esac
}

get_llama() {           # installs llama.cpp if it is missing, and starts it. It downloads its model first. Prints the address as the last line, everything else goes to stderr
  local program port url run
  program="$(need_llama)" || return 1
  mkdir -p "$FOLDER/models"
  service stop "" memoraise-embeddings 2>/dev/null || true
  for port in $(seq 8081 8099) ""; do
    [ -n "$port" ] || { say "No port from 8081 to 8099 is free." >&2; return 1; }
    (: < "/dev/tcp/127.0.0.1/$port") 2>/dev/null || break
  done
  # -b and -ub let it take entries of the full length. The program llama would otherwise join the person's own models
  # to this one, so it gets a folder for itself
  if [ "${program##*/}" = llama-server ]; then
    run="exec \"$program\" -m \"\$model\" --alias embeddinggemma --embedding -b 2048 -ub 2048 --host 127.0.0.1 --port $port"
  else
    printf '[embeddinggemma]\nmodel = %s\nembedding = true\nbatch-size = 2048\nubatch-size = 2048\nload-on-startup = true\n' "$GGUF" > "$FOLDER/models/llama.ini"
    run="LLAMA_HOME=\"$FOLDER/models\" exec \"$program\" service run --models-preset \"$FOLDER/models/llama.ini\" --host 127.0.0.1 --port $port"
  fi
  cat > "$FOLDER/embedding-server" <<LAUNCHER
#!/bin/sh
# Written by the setup of MemorAIse!: downloads the EmbeddingGemma model if it isn't there yet, and runs it.
# A download that stops is tried again after 30 seconds, and goes on from there. The dashboard shows how far it is
url="$MODEL"
model="$GGUF"
while [ ! -f "\$model" ]; do
  size="\$(curl -sIL --max-time 30 "\$url" | tr -d '\\r' | awk 'tolower(\$1) == "x-linked-size:" {linked = \$2} tolower(\$1) == "content-length:" {size = \$2} END {print linked ? linked : size}')"
  if [ -n "\$size" ] || [ ! -f "\$model.size" ]; then printf '%s\n' "\$size" > "\$model.size"; fi          # kept while there is no connection
  if problem="\$(curl -fsSL --connect-timeout 20 --speed-limit 1000 --speed-time 60 -C - "\$url" -o "\$model.part" 2>&1)" || [ "\$(cat "\$model.part" 2>/dev/null | wc -c | tr -d ' ')" = "\$(cat "\$model.size")" ]; then
    if [ "\$(head -c 4 "\$model.part")" = GGUF ]; then mv "\$model.part" "\$model"; rm -f "\$model.size" "\$model.problem"; break; fi
    rm -f "\$model.part"; problem="what arrived is not a model"
  fi
  printf '%s\\n' "\$problem" > "\$model.problem"
  sleep 30
done
$run
LAUNCHER
  chmod +x "$FOLDER/embedding-server"
  url="http://127.0.0.1:$port/v1/embeddings"
  [ -f "$GGUF" ] || : > "$GGUF.size"
  if ! service start "$AUTOSTART" memoraise-embeddings >&2; then
    rm -f "$GGUF.size"
    say "No service manager was found here, so start the model yourself: $FOLDER/embedding-server" >&2
  elif [ ! -f "$GGUF" ]; then
    say "EmbeddingGemma is downloaded in the background (612 MB)." "Search uses the built-in model until then." "The dashboard shows how far it is, on the Projects page and in the Settings." >&2
  else
    for _ in $(seq 60); do
      if embeds "$url" embeddinggemma; then say "The EmbeddingGemma model answers." >&2; echo "$url"; return; fi
      sleep 1
    done
    say "llama.cpp doesn't answer with this model. See why with: $FOLDER/embedding-server" >&2
    return 1
  fi
  echo "$url"
}

apply_search() {        # apply_search FILE: after the questions, does what was chosen and writes it into the settings FILE
  local url="" draft="$DRAFT"
  if [ "$SEARCH" = llama.cpp ]; then
    url="$(get_llama)" || { url=""; say "So search uses the built-in model. To try again, run the setup, and change number 7 of the settings."; }
    DRAFT="$part/search"; cat "$1" > "$DRAFT"
    change search embedding_url "\"$url\""
    if [ -n "$url" ]; then change search embedding_model '"embeddinggemma"'; fi
    cat "$DRAFT" > "$1"; DRAFT="$draft"
  fi
  if [ -n "$SEARCH" ] && [ -z "$url" ]; then remove_llama; fi
}

remove_llama() {        # stops the embedding server that this script set up
  [ -f "$FOLDER/embedding-server" ] || return 0
  service remove "" memoraise-embeddings || true
  rm -f "$FOLDER/embedding-server" "$FOLDER/models/llama.ini" "$GGUF.size" "$GGUF.problem"
}

show_settings() {       # show_settings FILE AUTOSTART FIREWALL
  local host ports reach wall="" times days data
  host="$(host_in "$1")"; ports="$(ports_in "$1")"
  case "$host" in
    0.0.0.0) reach="every computer on your local network, at http://$(addresses | head -1):${ports%%-*}" ;;
    127.0.0.1|localhost) reach="only this computer, at http://localhost:${ports%%-*}" ;;
    *) reach="through the address $host, at http://$host:${ports%%-*}" ;;
  esac
  case "$host $3" in
    127.0.0.1*|localhost*) wall="not needed, because only this computer reaches the server" ;;
    *none) wall="none that this script knows is switched on here" ;;
    *unknown) wall="could not find out your local network, so allow port $ports yourself" ;;
    *open) wall="lets other computers reach the server" ;;
    *) ! open_to_all "$ports" || wall="lets everybody reach this port, as on Fedora Workstation" ;;
  esac
  [ -n "$wall" ] || wall="closed, so other computers can't reach the server"
  times="$(backup_in "$1" times)"; days="$(backup_in "$1" days)"
  if [ -z "$times" ]; then times="off"
  else times="${days:-every day} at $times, kept for $(backup_in "$1" keep_days) days, in $(backup_in "$1" folder)"; fi
  data="${DATABASE:-$(database_in "$1")}"
  if [ "$data" = "$FOLDER/MemorAIse.db" ] && [ "$data" != "$DATA" ]; then data="$data. An update moves it to $DATA"; fi
  say "  1  Who can reach the server    $reach" "  2  Port                        $ports" \
      "  3  Start with this computer    $2" "  4  Firewall                    $wall" "  5  Automatic backups           $times" \
      "  6  Database                    $data" "  7  Search by meaning           $(show_search "$1")" \
      "  8  Text model for drafts       $(show_text "$1")" > /dev/tty
}

ask_wall() {            # asks whether to open the firewall, if there is one. Prints open, closed, none, unknown or back
  local wall; wall="$(firewall_now "$1")"
  if [ "$wall" = closed ]; then
    if [ "$(firewall_in_use)" = macos ]; then wall="The macOS firewall works per program, so this can't be limited to your local network.
Let MemorAIse! through it?"
    else wall="Open port $1 in the firewall ($(firewall_in_use)), only for your local network $(networks | sed "s# 100.64.0.0/10# and for Tailscale#")?"; fi
    case "$(ask "$wall
This needs your administrator password." "${2:-no}")" in yes) wall=open ;; back) wall=back ;; *) wall=closed ;; esac
  fi
  echo "$wall"
}

edit_settings() {       # edit_settings FILE NEW: lets the person change the settings of a copy, DRAFT. Sets AUTOSTART and WALL
  local number host ports value step=1 wall BACK="$RETURN" was_auto was_wall
  temporary; DRAFT="$part/draft"; cat "$1" > "$DRAFT"
  AUTOSTART="$(service autostart)"; AUTOSTART="${AUTOSTART:-yes}"
  WALL="$(firewall_now "$(ports_in "$DRAFT")")"
  DATABASE="" SEARCH="" TEXT="" was_auto="$AUTOSTART" was_wall="$WALL"
  if [ -n "$2" ]; then
    if [ "$(database_in "$1")" = "$FOLDER/MemorAIse.db" ]; then DATABASE="$DATA"; fi
    while [ $step -lt 4 ]; do
      case $step in 1) edit_reach ;; 2) edit_search ;; 3) edit_text ;; esac
      if [ -z "$WENT" ]; then step=$((step + 1)); elif [ $step = 1 ]; then return; else step=$((step - 1)); fi
    done
  fi
  while true; do
    say "" "$([ -n "$2" ] && echo "The settings for the new server:" || echo "The settings:")" > /dev/tty
    show_settings "$DRAFT" "$AUTOSTART" "$WALL"; say "  0  $RETURN" > /dev/tty
    while true; do
      number="$(BACK=""; prompt "Press Enter to use these, or type the number of one to change" "")"
      case "$number" in ""|0|[1-8]) break ;; *) say "Type a number from 0 to 8, or only press Enter." > /dev/tty ;; esac
    done
    host="$(host_in "$DRAFT")"; ports="$(ports_in "$DRAFT")"
    case "$number" in
      "") WENT=""; return ;;
      0)
        if { [ -z "$2" ] && cmp -s "$1" "$DRAFT" && [ "$AUTOSTART$WALL$DATABASE$SEARCH" = "$was_auto$was_wall" ] && [ "$TEXT" != yes ]; } ||
          [ "$(BACK=""; ask "These settings are not in use yet. Drop them?" no)" = yes ]; then WENT=back; return; fi ;;
      1) edit_reach ;;
      2)
        while true; do
          value="$(prompt "Port, or a range such as 7400-7410 to use the first free one" "$ports" | tr -d ' ')"
          if [ "$value" = 0 ]; then continue 2; fi
          if [[ "$value" =~ ^([1-9][0-9]{0,4})(-([1-9][0-9]{0,4}))?$ ]] && [ "${BASH_REMATCH[1]}" -le "${BASH_REMATCH[3]:-65535}" ] && [ "${BASH_REMATCH[3]:-${BASH_REMATCH[1]}}" -le 65535 ]; then break; fi
          say "A port is a number from 1 to 65535." > /dev/tty
        done
        if [ "$value" != "$ports" ] && [ "$host" = 0.0.0.0 ]; then
          wall="$(ask_wall "$value" "$([ "$WALL" = open ] && echo yes || echo no)")"
          if [ "$wall" = back ]; then continue; fi
          WALL="$wall"
        fi
        case "$value" in "$ports") ;; *-*) change server port "\"$value\"" ;; *) change server port "$value" ;; esac ;;
      3) value="$(ask "Start MemorAIse! automatically with this computer?" "$AUTOSTART")"; [ "$value" = back ] || AUTOSTART="$value" ;;
      4)
        case "$host $WALL" in
          0.0.0.0\ open) if [ "$(ask "Close the firewall for MemorAIse! again?" no)" = yes ]; then WALL=closed; fi ;;
          0.0.0.0\ closed) wall="$(ask_wall "$ports" yes)"; [ "$wall" = back ] || WALL="$wall" ;;
          0.0.0.0*) say "There is nothing to change here." > /dev/tty ;;
          *) say "The firewall only matters if other computers can reach the server. Change number 1 first." > /dev/tty ;;
        esac ;;
      5) edit_backups ;;
      6) edit_database "$2" ;;
      7) edit_search ;;
      8) edit_text ;;
    esac
  done
}

edit_reach() {
  local host wall
  while true; do
    WENT=""; host="$(host_in "$DRAFT")"
    case "$(choose "Who should reach the server?" "$([ "$host" = 0.0.0.0 ] && echo 2 || echo 1)" "Only this computer" "Every computer on your local network")" in
      0) WENT=back; return ;;
      1) change server host '"127.0.0.1"'; return ;;
      2) wall="$(ask_wall "$(ports_in "$DRAFT")")"; if [ "$wall" != back ]; then change server host '"0.0.0.0"'; WALL="$wall"; return; fi ;;
    esac
  done
}

edit_backups() {        # four questions, and 0 goes back to the one before
  local value list item good step=1
  for item in times days keep_days folder; do
    case "$(backup_in "$DRAFT" $item)" in "(set by hand)") say "$item was set by hand, in a way that can't be changed here. Edit it in MemorAIse.toml." > /dev/tty; return ;; esac
  done
  cat "$DRAFT" > "$DRAFT.before"
  while true; do
    list="" good=yes
    case $step in
      0) cat "$DRAFT.before" > "$DRAFT"; return ;;
      1)
        value="$(prompt "Times, such as 03:00 or 12:30 23:00, or off" "$(backup_in "$DRAFT" times | sed 's/^$/off/')")"
        case "$value" in 0) step=0; continue ;; off) change backup times '[]'; return ;; esac
        for item in ${value//,/ }; do
          if [[ "$item" =~ ^([01][0-9]|2[0-3]):[0-5][0-9]$ ]]; then list="$list${list:+, }\"$item\""; else good=no; fi
        done
        if [ $good = yes ] && [ -n "$list" ]; then change backup times "[$list]"; step=2; else say "Write times as 03:00, with spaces between them." > /dev/tty; fi ;;
      2)
        value="$(prompt "Days, such as monday friday, or every day" "$(backup_in "$DRAFT" days | sed 's/^$/every day/')" | tr 'A-Z' 'a-z')"
        if [ "$value" = 0 ]; then step=1; continue; fi
        if [ "$value" != "every day" ]; then
          for item in ${value//,/ }; do
            case "$item" in monday|tuesday|wednesday|thursday|friday|saturday|sunday) list="$list${list:+, }\"$item\"" ;; *) good=no ;; esac
          done
        fi
        if [ $good = yes ]; then change backup days "[$list]"; step=3; else say "Write weekdays in full, with spaces between them, or every day." > /dev/tty; fi ;;
      3)
        value="$(prompt "Keep for how many days" "$(backup_in "$DRAFT" keep_days)")"
        if [ "$value" = 0 ]; then step=2
        elif [[ "$value" =~ ^[1-9][0-9]{0,4}$ ]]; then change backup keep_days "$value"; step=4
        else say "Type a number of 1 or more." > /dev/tty; fi ;;
      4)
        value="$(prompt "Folder. A name alone is a folder beside the database" "$(backup_in "$DRAFT" folder)")"
        case "$value" in 0) step=3; continue ;; *[\"\\#\&]*) say "Choose a folder without quotes, #, & and backslashes." > /dev/tty; continue ;; esac
        case "$value" in /*|"~"*) case "$value" in "~"*) item="$HOME${value#\~}" ;; *) item="$value" ;; esac
          [ -d "$item" ] || { say "There is no folder $item. Make it first, so that it is on the right disk." > /dev/tty; continue; } ;; esac
        change backup folder "\"$value\""; return ;;
    esac
  done
}

edit_database() {       # edit_database NEW
  local value now; now="${DATABASE:-$(database_in "$DRAFT")}"
  if [ -z "$1" ] && ! grep -q '"move-data"' "$FOLDER/server.py"; then say "Update the server first, which moves the database out of the program's folder." > /dev/tty; return; fi
  while true; do
    value="$(prompt "Folder on this computer for the database and its backups" "$(dirname "$now")")"
    [ "$value" != 0 ] || return 0
    case "$value" in "~"|"~/"*) value="$HOME${value#\~}" ;; esac
    value="${value%/}"
    case "$value" in
      *[\"\\\#\']*) say "Choose a folder without quotes, # and backslashes." > /dev/tty; continue ;;
      /*) ;;
      *) say "Give the whole path, such as $(dirname "$DATA")" > /dev/tty; continue ;;
    esac
    [ "$value/MemorAIse.db" != "$now" ] && [ "$value" != "$(dirname "$now")" ] || return 0
    if [ ! -d "$value" ] && [ "$value" != "$(dirname "$DATA")" ]; then say "There is no folder $value. Make it first, so that it is on the right disk." > /dev/tty; continue; fi
    if [ -z "$1" ] && [ -f "$value/MemorAIse.db" ] && [ "$value/MemorAIse.db" != "$(database_in "$DRAFT")" ]; then say "There is already a database in $value. Choose another folder." > /dev/tty; continue; fi
    DATABASE="$value/MemorAIse.db"
    [ -n "$1" ] || [ "$DATABASE" != "$(database_in "$DRAFT")" ] || DATABASE=""
    return
  done
}

wall_answer() {         # what the list of settings means for the firewall: yes = open it. Nothing if it is open already
  [ "$WALL" = open ] || { echo no; return; }
  if [ "$(firewall_now "$(ports_in "$DRAFT")")" != open ]; then echo yes; fi
}

follow() {              # follow BEFORE AFTER: gives the draft the paths that a move wrote, except one that the person changed in the list
  local section name
  for section in storage backup lance; do
    name=folder; [ $section != storage ] || name=database
    if [ "$(setting "$DRAFT" $section $name)" = "$(setting "$1" $section $name)" ]; then change $section $name "$(setting "$2" $section $name)"; fi
  done
}

change_settings() {     # for a server that is installed: applies them and restarts it. If it doesn't start, they are put back
  local old="$SETTINGS" before lan=no wall database moved=""
  before="$(service autostart)"; wall="$(firewall_now "$(ports_in "$old")")"
  edit_settings "$old" ""
  if [ "$WENT" = back ]; then DRAFT="" AUTOSTART="" DATABASE="" SEARCH="" TEXT=""; return; fi
  if cmp -s "$old" "$DRAFT" && [ "$AUTOSTART" = "${before:-yes}" ] && [ "$WALL" = "$wall" ] && [ -z "$DATABASE" ] && [ -z "$SEARCH" ] && [ "$TEXT" != yes ]; then say "" "Nothing was changed."; show_addresses; return; fi
  apply_search "$DRAFT"
  apply_text
  if [ "$(ask "The server has to restart to use these settings. Restart it now?" yes)" = no ]; then
    show_addresses                                             # those of now, before the new settings are in place
    cat "$DRAFT" > "$old"
    say "" "The settings are saved, and count from the next restart: run bash $FOLDER/setup.sh and choose Restart the server."
    [ "$AUTOSTART$WALL$DATABASE" = "${before:-yes}$wall" ] || say "Starting with the computer, the firewall and the database's place stay as they were."
    return
  fi
  database="$(database_in "$old")"
  if [ -n "$DATABASE" ] && [ "$SETTINGS" != "$CONFIG" ]; then
    cat "$old" > "$part/first"; place_data "$database" || fail "nothing was changed"; old="$SETTINGS"
    follow "$part/first" "$old"
  fi
  cat "$old" > "$part/before"
  [ "$(host_in "$DRAFT")" != 0.0.0.0 ] || lan=yes
  prepare_service $lan "$AUTOSTART" "$(wall_answer)"
  if [ -n "$DATABASE" ]; then                                  # first, because the server may still run with the earlier port
    place_data "$DATABASE" || fail "nothing was changed"
    moved=yes
    follow "$part/before" "$old"
  fi
  cat "$DRAFT" > "$old"
  if [ $lan = no ] || [ "$WALL" = closed ]; then KIND=close; fi
  STOPPED=""
  if ! (run_service $lan ""); then
    if [ -n "$moved" ]; then place_data "$database" || fail "the server didn't start, and your data stays in $(dirname "$DATABASE")"; STOPPED=""; fi
    cat "$part/before" > "$old"; service start "${before:-no}" || true
    fail "the server didn't start with these settings, so the earlier ones are back"
  fi
  if [ "$(host_in "$old") $(ports_in "$old")" != "$(host_in "$part/before") $(ports_in "$part/before")" ]; then
    say "" "The server's address or port changed." "Run the connect command again in the projects that you connected before." "The dashboard shows it under New computer."
  fi
}

# ------------------------------------------------------------ server

need_source() {         # a script that a server handed out only connects
  [ -z "$SERVER" ] || get server.py /dev/null                  # says why not, and stops
}

install_server() {
  local lan="$1" autostart="$2" firewall="$3" new="" name data ask_text=""
  need_source
  case "$FOLDER$CONFIG$DATA" in *[\"\&\<\>\\%]*) fail "choose a folder without special characters: $FOLDER, $CONFIG, $DATA" ;; esac
  if ! command -v uv >/dev/null; then
    export PATH="$HOME/.local/bin:$PATH"
    command -v uv >/dev/null || { say "Installing uv, which provides Python..."; curl -LsSf https://astral.sh/uv/install.sh | sh; }
  fi

  # The files can be right in $FOLDER, so the settings file alone doesn't say that it was installed before
  [ -f "$SETTINGS" ] && [ -f "$FOLDER/memoraise" ] || new=yes
  mkdir -p "$FOLDER"
  temporary                                                    # nothing is replaced until every file has arrived
  mkdir -p "$part/agents" "$part/dashboard" "$part/docs/images" "$FOLDER/agents" "$FOLDER/dashboard" "$FOLDER/docs/images"
  for name in $FILES MemorAIse.toml; do get "$name" "$part/$name"; done
  for name in $(cat "$part"/docs/*.md | grep -oE 'images/[A-Za-z0-9_-]+\.(png|svg)' | sort -u); do get "docs/$name" "$part/docs/$name"; done      # the pictures in the help
  if [ -z "$new" ] && [ -z "${MEMORAISE_PREPARE:-}${MEMORAISE_BACKED_UP:-}" ] && older "$(version "$part")" "$(version "$FOLDER")"; then      # update.sh looks itself
    [ "$(ask "This setup is version $(version "$part"), older than the installed $(version "$FOLDER").
It may not be able to read your data.
Replace the newer one anyway?" no)" = yes ] ||
      fail "nothing was changed. Version $(version "$FOLDER") stays"
  fi
  if [ -z "$DRAFT" ]; then
    DRAFT="$part/draft"; cat "$([ -f "$SETTINGS" ] && echo "$SETTINGS" || echo "$part/MemorAIse.toml")" > "$DRAFT"
    if [ "$lan" = yes ]; then change server host '"0.0.0.0"'; fi
  fi
  # Before 0.38.1 the default was 7 days
  if [ -z "$new" ] && older "$(version "$FOLDER")" 0.38.1 && [ "$(backup_in "$DRAFT" keep_days)" = 7 ]; then
    change backup keep_days 5; say "Backups are now kept for 5 days, not 7. You can change that on the dashboard's Backups page."
  fi
  # All questions come before the slow part. An update keeps what was chosen before.
  ask_search "$new"
  if can_ask && [ -z "$TEXT" ]; then
    if [ -n "$new" ]; then edit_text; elif older "$(version "$FOLDER")" 0.44.0; then ask_text=yes; fi
  fi
  prepare_service "$lan" "$autostart" "$firewall"

  # A server that runs keeps its files, libraries and settings until the question below
  [ -n "${MEMORAISE_BACKED_UP:-}" ] || say "Installing Python and the libraries..."
  rm -rf "$FOLDER/.next"; mkdir "$FOLDER/.next"
  # uv's own Python, because the one in macOS can't load SQLite extensions
  uv venv --quiet --managed-python --python 3.13 "$FOLDER/.next/.venv"
  uv export --quiet --frozen --script "$part/server.py" --output-file "$part/requirements.txt" >/dev/null
  uv pip sync --quiet --require-hashes --python "$FOLDER/.next/.venv/bin/python" "$part/requirements.txt"
  apply_search "$DRAFT"
  [ -z "$new" ] || apply_text
  if [ -n "${MEMORAISE_PREPARE:-}" ]; then cat "$DRAFT" > "$SETTINGS"; return; fi          # update.sh goes on from here

  if [ -z "$new" ] && [ -z "${MEMORAISE_BACKED_UP:-}" ]; then       # update.sh asked, and has its own backup
    if [ -n "$(service autostart)" ] && [ "$(ask "Everything is ready. Restart the server now, with the new version?" yes)" = no ]; then
      show_addresses
      cat "$DRAFT" > "$SETTINGS"
      say "The server goes on with the version it had. To update it, run the setup again."; return
    fi
    data="$(database_in "$SETTINGS")"
    if [ -n "$(service autostart)" ] && service stop; then STOPPED=yes; fi
    if [ -f "$data" ]; then
      data="$(dirname "$data")/backups"; mkdir -p "$data"
      name="$data/before-update-$(date +%Y%m%d-%H%M%S).db"
      "$FOLDER/memoraise" backup "$name" >/dev/null || fail "could not back up your data, so nothing was changed"
      say "Backed up your data to $name"
    fi
  fi
  for name in $FILES; do cp "$part/$name" "$FOLDER/$name"; done
  cp "$part"/docs/images/* "$FOLDER/docs/images/"
  rm -f "$FOLDER/dashboard.html"                               # up to 0.29 the dashboard was this one file
  cat "$DRAFT" > "$SETTINGS"
  rm -rf "$FOLDER/.venv"; mv "$FOLDER/.next/.venv" "$FOLDER/.venv"
  printf '#!/bin/sh\nexec "%s/.venv/bin/python" "%s/server.py" --config "%s" "$@"\n' "$FOLDER" "$FOLDER" "$CONFIG" > "$FOLDER/memoraise"
  chmod +x "$FOLDER/memoraise"

  # update.sh does this itself, once the new version has proved that it starts: going back restores the data in its old place
  if [ -z "${MEMORAISE_BACKED_UP:-}" ]; then place_data "$DATABASE" || say "So your data stays in $(dirname "$(database_in "$SETTINGS")"), and your settings in $SETTINGS"; fi

  if [ -n "$new" ] && [ "$(setting "$SETTINGS" search vectors)" != false ]; then      # in an update the server gets it, if it is missing
    say "Fetching the built-in search model (135 MB, only the first time)..."
    "$FOLDER/memoraise" get-model || say "Search matches words only for now. The server keeps trying to fetch the model."
  fi
  [ -z "$new" ] || KEY="$("$FOLDER/memoraise" admin-password)"

  # update.sh does this itself too, once it no longer needs its backup
  [ -n "${MEMORAISE_BACKED_UP:-}" ] || delete_old_backups
  run_service "$lan" "$new"
  [ -n "$new" ] || ! answers_here || update_connected

  # In an update this comes last, because versions before 0.44 refuse settings with a text model, and may have to come back
  if [ -z "$new" ] && [ -n "$ask_text$TEXT" ]; then
    cat "$SETTINGS" > "$DRAFT"
    [ -n "$TEXT" ] || { say ""; edit_text; }
    if [ "$TEXT" = no ] && [ -z "$(setting "$SETTINGS" text_model program | tr -d '"')" ]; then return; fi
    apply_text
    cmp -s "$DRAFT" "$SETTINGS" || { cat "$DRAFT" > "$SETTINGS"; service start "$AUTOSTART" || say "Restart the server yourself, so that it uses this."; }
  fi
}

delete_old_backups() { "$FOLDER/memoraise" delete-old-backups || say "The old backups stay, and MemorAIse! goes on without that."; }

place_data() {          # place_data [DATABASE]: with the server stopped, moves the settings out of the program's folder, and the database too, or to DATABASE
  local now to="${1:-}"; now="$(database_in "$SETTINGS")"
  if [ -z "$to" ]; then to="$now"; if [ "$now" = "$FOLDER/MemorAIse.db" ]; then to="$DATA"; fi; fi
  if [ "$to" = "$now" ] && [ "$SETTINGS" = "$CONFIG" ] && [ ! -f "$(dirname "$CONFIG")/.moving" ]; then return 0; fi
  if [ -n "$(service autostart)" ] && service stop; then STOPPED=yes; fi
  "$FOLDER/memoraise" move-data "$to" "$CONFIG" || return 1
  SETTINGS="$CONFIG"
}

prepare_service() {     # sets AUTOSTART, and for the firewall KIND (empty if nothing has to change, close to remove the rule) and NETWORK
  local lan="$1" autostart="$2" firewall="$3" kind="" network="" name ports
  [ -n "$autostart" ] || autostart="$(service autostart)"
  [ -n "$autostart" ] || autostart="$(ask "Start MemorAIse! automatically with this computer?" yes)"
  ports="$(ports_in "${DRAFT:-$SETTINGS}")"
  if [ "$lan" = yes ] && [ "$firewall" != no ]; then
    kind="$(firewall_in_use)"
    [ "$kind" = macos ] || network="$(networks)"
    if [ -z "$kind" ]; then
      [ "$firewall" != yes ] || say "No firewall that this script knows is switched on here, so there is nothing to open."
    elif [ "$kind" != macos ] && [ -z "$network" ]; then
      kind=""; say "Could not find out your local network, so the firewall stays as it is."
    elif [ "$kind" != macos ] && { grep -qsF "$kind|$ports|$network" "$FOLDER/firewall-rule" || open_to_all "$ports"; }; then
      kind=""                                                  # open already
    elif [ "$kind$firewall" = macos ] && grep -qs '^macos' "$FOLDER/firewall-rule"; then
      kind=""
    elif [ -z "$firewall" ]; then
      if [ "$kind" = macos ]; then name="The macOS firewall works per program, so this can't be limited to your local network.
Let MemorAIse! through it?"
      else name="Open port $ports in the firewall ($kind), only for your local network ${network/ 100.64.0.0\/10/ and for Tailscale}?"; fi
      firewall="$(ask "$name
This needs your administrator password." no)"
    fi
    [ "$firewall" = yes ] || kind=""
    [ -z "$kind" ] || [ "$(id -u)" = 0 ] || sudo -v || true    # asks for the password now, not after the downloads
  fi
  AUTOSTART="$autostart" KIND="$kind" NETWORK="$network"
}

nearest() {             # nearest HOST: the name or address at which this computer reaches its own server
  case "$1" in 0.0.0.0|127.0.0.1) echo localhost ;; *) echo "$1" ;; esac
}

router_names() {        # router_names PORT: this computer's names in the domains that the router gives, such as fedora.home, if they lead to this server
  local name domain; name="$(hostname)"; name="$(printf '%s' "${name%%.*}" | tr '[:upper:]' '[:lower:]')"
  case "$name" in ""|localhost) return ;; esac
  for domain in $(if [ "$(uname)" = Darwin ]; then scutil --dns 2>/dev/null | awk '/search domain/ {print $NF}'
                  else awk '$1 == "search" || $1 == "domain" {for (n = 2; n <= NF; n++) print $n}' "${RESOLV:-/etc/resolv.conf}" 2>/dev/null; fi | awk '{sub(/\.$/, "")} $0 && !seen[$0]++'); do
    case "$domain" in local|*.ts.net) continue ;; esac         # those two are looked for by themselves
    if leads_here "$name.$domain" "$1"; then echo "$name.$domain"; fi
  done
}

network_name() {        # network_name PORT: this computer's name in the local network, such as fedora.local, if it leads to this server. Otherwise nothing
  local name=""
  if [ "$(uname)" = Darwin ]; then name="$(scutil --get LocalHostName 2>/dev/null || true)"; fi
  [ -n "$name" ] || name="$(hostname)"
  name="$(printf '%s' "${name%%.*}" | tr '[:upper:]' '[:lower:]')"
  case "$name" in ""|localhost) return ;; esac
  if leads_here "$name.local" "$1"; then echo "$name.local"; fi
}

leads_here() {          # leads_here NAME PORT: whether this name leads to this server, also for others
  local id at; at="$(nearest "$(host_in "$SETTINGS")")"
  id="$(curl -fs --max-time 5 --noproxy "$at" "http://$at:$2/server-id" || true)"
  # Not if the name only means this computer itself, as a line in /etc/hosts can make it: then others can't use it
  case "$(curl -fs --max-time 5 --noproxy "$1" -w ' %{remote_ip}' "http://$1:$2/server-id" || true)" in
    *" 127."*|*" ::1") return 1 ;;
    "$id "?*) [ -n "$id" ] ;;
    *) return 1 ;;
  esac
}

answers_here() {        # whether the server on this computer runs
  local near ports; near="$(nearest "$(host_in "$SETTINGS")")"; ports="$(ports_in "$SETTINGS")"
  curl -fs --max-time 5 --noproxy "$near" -o /dev/null "http://$near:${ports%%-*}/server-id"
}

show_addresses() {      # every address of the dashboard, and what each is for
  local host ports port name address far label="On other computers" stays="   (its name, which stays when the IP address changes)"
  host="$(host_in "$SETTINGS")"; ports="$(ports_in "$SETTINGS")"; port="${ports%%-*}"
  say "" "Version $(version "$FOLDER")" "" "Dashboard. Type the whole address in the browser, also http:// and :$port"
  case "$host" in
    127.0.0.1|localhost)
      say "  On this computer      http://localhost:$port" "  On other computers    not possible. To allow it, run:" "                        bash $FOLDER/setup.sh --lan"
      return ;;
    0.0.0.0) say "  On this computer      http://localhost:$port" ;;
    *) label="On every computer " stays="" ;;                    # the server only listens at that one address
  esac
  name="$(network_name "$port")"
  if [ -n "$name" ]; then say "  $label    http://$name:$port$stays"; label="  or by IP address"; fi
  for name in $(router_names "$port"); do
    say "$(printf '  %-18s    http://%s:%s   (the name that your router gives it)' "$([ "$label" = "  or by IP address" ] && echo "  or" || echo "$label")" "$name" "$port")"
    label="  or by IP address"
  done
  for address in $(if [ "$host" = 0.0.0.0 ]; then addresses; else echo "$host"; fi); do
    say "$(printf '  %-18s    http://%s:%s' "$label" "$address" "$port")"
    label="  if that fails"
  done
  [ "$host" = 0.0.0.0 ] || return 0
  far="$(tailscale_here)"
  if [ -n "$far" ]; then
    address="${far%% *}"; name="${far#* }"; label="On any network"; stays="   (through Tailscale, for computers that are in it too)"
    if [ -n "$name" ] && leads_here "$name" "$port"; then say "  $label        http://$name:$port$stays"; label="  or by IP address"; stays=""; fi
    say "$(printf '  %-18s    http://%s:%s%s' "$label" "$address" "$port" "$stays")"
  fi
  if open_to_all "$ports"; then return 0; fi
  if [ -n "$far" ] && [ "$(firewall_in_use) $(firewall_now "$ports")" = "firewalld open" ] && ! grep -qs '100\.64\.' "$FOLDER/firewall-rule"; then
    say "  The firewall may still block Tailscale. To open it for Tailscale too, run: bash $FOLDER/setup.sh --lan"
  fi
  [ "$(firewall_now "$ports")" != closed ] || say "  Other computers can't connect yet, because the firewall is closed." "  To open it, run the setup again and change number 4."
}

run_service() {         # starts the server with the settings in place, opens the firewall as prepared, and says where it is
  local lan="$1" new="$2" port ports kind="$KIND" network="$NETWORK" autostart="$AUTOSTART" what near
  ports="$(ports_in "$SETTINGS")"; port="${ports%%-*}"
  STOPPED=""
  # Unless it was started just now. If it is off, the built-in model takes over
  if [ -f "$FOLDER/embedding-server" ] && [ "$SEARCH" != llama.cpp ]; then service start "$autostart" memoraise-embeddings || true; fi
  if service start "$autostart"; then
    near="$(nearest "$(host_in "$SETTINGS")")"
    for _ in $(seq 60); do curl -fs --noproxy "$near" -o /dev/null "http://$near:$port/connect.py" && break; sleep 0.5; done
    curl -fs --noproxy "$near" -o /dev/null "http://$near:$port/connect.py" || fail "the server didn't answer on port $port.
See why with: $FOLDER/memoraise serve"
    if [ "$autostart" = yes ]; then say "" "MemorAIse! is running, and starts again with this computer."
    else say "" "MemorAIse! is running. It doesn't start with this computer: run the setup again to start it, or add --autostart yes."; fi
  else
    say "" "No service manager was found here, so start the server yourself: $FOLDER/memoraise serve"
  fi

  if [ "$kind" = close ]; then close_firewall; kind=""
  elif [ -n "$kind" ]; then
    what="$ports"; [ "$kind" != macos ] || what="$("$FOLDER/.venv/bin/python" -c 'import os, sys; print(os.path.realpath(sys.executable))')"
    close_firewall                                             # the one for an earlier port or network
    if firewall_rule add "$kind" "$what" "$network"; then
      printf '%s\n' "$kind|$what|$network" > "$FOLDER/firewall-rule"
      say "The firewall now lets ${network:+your network ${network/ 100.64.0.0\/10/ and Tailscale}}$([ -n "$network" ] || echo "other computers") reach MemorAIse!"
    else say "The firewall was not changed, because that needs your administrator password. Run the setup again to try once more."; kind=""; fi
  fi
  if [ -z "$kind" ] && grep -qs '^macos' "$FOLDER/firewall-rule" && ! grep -qF "|$("$FOLDER/.venv/bin/python" -c 'import os, sys; print(os.path.realpath(sys.executable))')|" "$FOLDER/firewall-rule"; then
    say "The update brought a new Python, which the firewall doesn't know. Run the setup again with --lan --firewall yes."
  fi
  case "$lan $(firewall_now "$ports")" in "yes none"|"yes unknown") say "If other computers can't connect, allow port $ports in this computer's firewall." ;; esac

  show_addresses
  [ -z "${KEY:-}" ] || say "" "Username:       admin" "Password:       $KEY   (shown only now; keep it in your password manager)"
  say "Settings:       $SETTINGS"
  [ -z "$new" ] || say "" "Next, open the dashboard on the computer you work on, create a project, and follow the steps there." \
    "" "Optional: connect a project to its GitHub repository. Then you also see its open" "issues, what can be built next, and what is blocked by another issue." \
    "In the dashboard, open the project's Settings, then GitHub." "A public repository needs no token to be read."
}

# ------------------------------------------------------------ agents

greet() {               # greet URL: the header says once which version the server there is
  local version
  [ -z "${GREETED:-}" ] || return 0
  version="$(curl -fsS --max-time 5 --noproxy '127.0.0.1,localhost' "$1/server-id" 2>/dev/null | sed -n 's/.*"version": *"\([0-9][^"]*\)".*/\1/p' || true)"
  [ -n "$version" ] || return 0
  GREETED=yes
  header "$version" "On the server at $1"
}

CONNECTOR="$HOME/.local/share/MemorAIse"
fetch_connector() {     # fetch_connector URL: puts connect.py and memories.py of the server there in $CONNECTOR, and sets $python
  local url="$1" folder="$CONNECTOR" name
  python="$(command -v python3 || true)"
  [ -n "$python" ] && "$python" -c 'import sys; sys.exit(sys.version_info < (3, 8))' 2>/dev/null || fail "this needs Python 3.8 or newer"
  mkdir -p "$folder" "$HOME/.local/bin"
  name=0; curl -fs --connect-timeout 5 --noproxy '127.0.0.1,localhost' "$url/connect.py" -o "$folder/connect.py.part" || name=$?
  case $name in
    0) ;;
    7|28) fail "the server at $url can't be reached. On the computer it runs on, check that it is running, that it was set up with --lan,
and that the firewall lets your network reach it. Running the setup there again with --lan offers to open the firewall." ;;
    *) fail "no MemorAIse! server answers at $url" ;;
  esac
  curl -fsS --noproxy '127.0.0.1,localhost' "$url/memories.py" -o "$folder/memories.py.part" || fail "the server at $url is older than this script; update it first"
  for name in connect.py memories.py; do mv "$folder/$name.part" "$folder/$name"; done
  printf '#!/bin/sh\nexec "%s" "%s" "$@"\n' "$python" "$folder/memories.py" > "$HOME/.local/bin/memoraise"
  chmod +x "$HOME/.local/bin/memoraise"
}

update_connected() {    # after an update of the server: brings the connected folders on this computer up to date, and says what happens on the others
  local others port near python; others="$("$FOLDER/memoraise" computers 2>/dev/null || true)"
  if [ -f "$CONNECTOR/connect.py" ]; then
    near="$(nearest "$(host_in "$SETTINGS")")"; port="$(ports_in "$SETTINGS")"
    (fetch_connector "http://$near:${port%%-*}"; MEMORAISE_COMPUTERS="$others" "$python" "$CONNECTOR/connect.py" update --from "http://$near:${port%%-*}" < /dev/null) || true          # it says itself what went wrong, and the server is updated in any case
  elif [ -n "$others" ]; then say "" "Other computers" ""; printf '%s\n' "$others" | awk -F '\t' '{printf "  %-16s %s\n", $1, $2}'; fi
}

connect() {             # connect URL [AGENT...]
  local url="${1%/}" folder="$CONNECTOR" python done=yes; shift || true
  case "$url" in http://*|https://*) ;; *) fail "give the server's address, such as: setup.sh connect http://192.168.1.20:7400" ;; esac
  greet "$url"
  fetch_connector "$url"
  # It may ask which agents and which project. The keyboard is /dev/tty, because the script itself can arrive through standard input.
  if { : < /dev/tty; } 2>/dev/null; then "$python" "$folder/connect.py" setup --from "$url" "$@" < /dev/tty || done=$?
  else "$python" "$folder/connect.py" setup --from "$url" "$@" < /dev/null || done=$?; fi
  case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) say "" "To use the memoraise command, add ~/.local/bin to your PATH." ;; esac
  [ $done = yes ] || [ $done = 3 ]          # 3 = the computer is allowed, without a project for this folder
}

# ------------------------------------------------------------ questions, when it is started without options

menu() {                # comes back here from a question that was answered with 0
  while true; do WENT=""; one_menu; [ "$WENT" = back ] || return 0; done
}
one_menu() {
  local file host folder lan=no now next="" update="" first=1
  case "$SOURCE" in http*) ;; *) next="$(version "$SOURCE")" ;; esac
  program_header > /dev/tty
  if [ -f "$FOLDER/memoraise" ] && [ -f "$SETTINGS" ]; then
    now="$(version "$FOLDER")"
    say "Settings:" > /dev/tty
    file="$(service autostart)"
    show_settings "$SETTINGS" "${file:-no}" "$(firewall_now "$(ports_in "$SETTINGS")")"
    if [ "$here" = "$FOLDER" ]; then
      case "$(choose "What do you want to do?" 1 "Get the newest version, and keep these settings" "Change the settings" "Restart the server" "Connect the agents in a project's folder to a server" "Remove the server from this computer. Your data stays")" in
        0) leave ;;
        1) HEADED=yes bash "$FOLDER/update.sh" || exit $?; exit ;;       # this file may be another one now, so nothing more of it is read
        2) change_settings ;; 3) prepare_service no "$file" no; run_service no "" ;; 4) ask_connect menu ;; 5) uninstall ;;
      esac
    else
      update="Update the server${next:+ to $next}, and keep these settings"
      if [ -z "$next" ] || [ -z "$now" ]; then :
      elif older "$next" "$now"; then
        say "" "Careful: this setup is version $next, older than the installed $now." "Is this the folder of the newest version?" > /dev/tty
        update="Go back to the older version $next"
      elif older "$now" "$next"; then say "" "This setup brings the newer version $next." > /dev/tty
      else say "" "Version $next is installed already, so there is nothing to update." > /dev/tty; first=2; update="Install $next again, and keep these settings"; fi
      case "$(choose "What do you want to do?" $first "$update" "Change the settings" "Connect the agents in a project's folder to a server" "Remove the server from this computer. Your data stays")" in
        0) leave ;; 1) install_server no "" "" ;; 2) change_settings ;; 3) ask_connect menu ;; 4) uninstall ;;
      esac
    fi
    return
  fi
  case "$(choose "What do you want to do?" 1 "Install the server on this computer" "Connect the agents in a project's folder to a server")" in
    0) leave ;; 2) ask_connect menu; return ;;
  esac
  need_source; temporary
  file="$SETTINGS"
  [ -f "$file" ] || { file="$part/first"; get MemorAIse.toml "$file"; }
  edit_settings "$file" new
  if [ "$WENT" = back ]; then DRAFT="" AUTOSTART="" DATABASE="" SEARCH="" TEXT=""; return; fi
  [ "$(host_in "$DRAFT")" != 0.0.0.0 ] || lan=yes
  install_server $lan "$AUTOSTART" "$(wall_answer)"
}

ask_connect() {         # ask_connect [menu]: from a menu, 0 goes back to it
  local folder url="" BACK="${1:+$RETURN}"
  folder="$(ask_folder "Which project's folder?" "" "")"
  if [ "$folder" = 0 ]; then WENT=back; return; fi
  cd "$folder"
  set -- MemorAIse.project*.toml
  [ $# = 1 ] || { [ $# = 2 ] && [ -f MemorAIse.project.toml ]; } || fail "$folder has more than one project file: $*. Keep the one for this project and this computer, and delete or move the others."
  if [ -f "$1" ]; then connect "$(sed -n 's/^[[:space:]]*url[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' "$1" | head -1)"; return; fi
  if [ -n "$SERVER" ]; then connect "$SERVER"; return; fi
  if [ -f "$FOLDER/memoraise" ] && [ -f "$SETTINGS" ]; then        # the server is on this computer
    url="$(host_in "$SETTINGS")"
    case "$url" in 0.0.0.0) url="$(addresses | head -1)" ;; 127.0.0.1) url=localhost ;; esac
    folder="$(ports_in "$SETTINGS")"; url="http://$url:${folder%%-*}"
  fi
  url="$(prompt "The server's address, such as http://192.168.1.20:7400" "$url")"
  if [ "$url" = 0 ]; then ask_connect "${BACK:+menu}"; return; fi
  connect "$url"
}

server_url() {          # the server that this script came from, or the one of the project in this folder
  local url="$SERVER"
  [ -n "$url" ] || [ ! -f MemorAIse.project.toml ] || url="$(sed -n 's/^[[:space:]]*url[[:space:]]*=[[:space:]]*"\([^"]*\)".*/\1/p' MemorAIse.project.toml | head -1)"
  printf '%s\n' "$url"
}

uninstall() { service remove || true; remove_llama; close_firewall
  say "Stopped. What is still there:" "  Program   $FOLDER" "  Settings  $SETTINGS" "  Data      $(database_in "$SETTINGS"), and the backups"; }

main() {                # in a function, so that a cut-off download runs nothing
  local lan=no autostart="" firewall="" word words="" odd
  # A command copied from a chat or a document can have invisible characters in it: no-break and zero-width spaces, line ends
  for word in "$@"; do
    for odd in $'\xc2\xa0' $'\xe2\x80\x8b' $'\xe2\x80\xaf' $'\xe2\x81\xa0' $'\xef\xbb\xbf' $'\r'; do word="${word//"$odd"/ }"; done
    words="$words $word"
  done
  set -f; set -- $words; set +f
  if [ $# = 0 ] && [ -n "$SERVER" ]; then
    greet "$SERVER"
    # Piped into bash it is in the project's folder. If not, connect.py asks. A saved file can be anywhere
    if can_ask && [ -f "${BASH_SOURCE[0]:-}" ]; then ask_connect; else connect "$SERVER"; fi
    return
  fi
  if [ $# = 0 ] && can_ask; then menu; return; fi
  while case "${1:-}" in --*) true ;; *) false ;; esac; do
    case "$1 ${2:-}" in
      --lan*) lan=yes; shift ;;
      "--autostart yes"|"--autostart no") autostart=$2; shift 2 ;;
      "--firewall yes"|"--firewall no") firewall=$2; shift 2 ;;
      "--search built-in"|"--search llama.cpp"|"--search none"|"--search http"*) SEARCH=$2; shift 2 ;;
      "--text-model yes"|"--text-model no") TEXT=$2; shift 2 ;;
      *) fail "unknown option $1. Use --lan, --autostart yes or no, --firewall yes or no, --search built-in, llama.cpp, none or the address of an embedding server, --text-model yes or no." ;;
    esac
  done
  case "${1:-}" in ""|uninstall) [ -n "$SERVER${MEMORAISE_PREPARE:-}${MEMORAISE_BACKED_UP:-}" ] || program_header ;; esac        # update.sh has its own
  case "${1:-}" in
    "") install_server $lan "$autostart" "$firewall" ;;
    connect|agents|remove)
      word="$1"; shift; case "${1:-}" in http*) ;; *) set -- "$(server_url)" "$@" ;; esac
      odd="$1"; shift
      case $word in agents) set -- --choose ;; remove) [ $# != 0 ] || fail "name the agents to remove, such as: remove qwen"; set -- --remove "$@" ;; esac
      connect "$odd" "$@" ;;
    uninstall) uninstall ;;
    *) fail "unknown option $1. Use nothing, --lan, connect http://SERVER:7400, agents, remove AGENT or uninstall." ;;
  esac
}
[ -n "${MEMORAISE_LIBRARY:-}" ] || main "$@"          # update.sh uses the functions above
