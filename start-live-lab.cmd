@echo off
rem Starts the MycoTech live lab on Windows. Needs Python 3.11 or newer from python.org.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3 -m venv .venv || goto fail
.venv\Scripts\python -m pip install -q -r mycobrain\requirements-live.txt || goto fail
echo 1  A recording of a real oyster mushroom house, played back fast
echo 2  A simulated mushroom room in real Patna weather, run by the AI
echo 3  My own sensors (they send readings to this computer)
choice /c 123 /n /m "Press 1, 2 or 3: "
set PICK=%errorlevel%
start "" /min cmd /c "timeout /t 6 >nul & start http://localhost:8000"
if %PICK%==1 .venv\Scripts\python -m mycobrain.live.server --source replay:mycobrain/data/oyster_house_recording.csv.gz --speed 3000 --note "A recording of a real oyster mushroom house in Thailand, September to October 2026, played back faster. Data: Tummu et al., Mendeley Data, CC BY 4.0."
if %PICK%==2 .venv\Scripts\python -m mycobrain.live.server --source twin --month 5 --speed 3000
if %PICK%==3 .venv\Scripts\python -m mycobrain.live.server --source http
pause
exit /b
:fail
echo Could not start. Install Python 3.11 or newer from python.org, tick "Add python.exe to PATH", then try again.
pause
