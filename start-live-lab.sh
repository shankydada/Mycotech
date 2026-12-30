#!/bin/sh
# Starts the MycoTech live lab on Linux, macOS or a Raspberry Pi. Needs Python 3.11 or newer.
cd "$(dirname "$0")" || exit 1
[ -d .venv ] || python3 -m venv .venv || exit 1
.venv/bin/python -m pip install -q -r mycobrain/requirements-live.txt || exit 1
echo "1  A recording of a real oyster mushroom house, played back fast"
echo "2  A simulated mushroom room in real Patna weather, run by the AI"
echo "3  My own sensors (they send readings to this computer)"
printf "Choose 1, 2 or 3: "; read -r n
case "$n" in
 1) set -- --source replay:mycobrain/data/oyster_house_recording.csv.gz --speed 3000 --note "A recording of a real oyster mushroom house in Thailand, September to October 2026, played back faster. Data: Tummu et al., Mendeley Data, CC BY 4.0." ;;
 2) set -- --source twin --month 5 --speed 3000 ;;
 *) set -- --source http ;;
esac
echo "Open http://localhost:8000 in your browser. Press Ctrl+C here to stop."
exec .venv/bin/python -m mycobrain.live.server "$@"
