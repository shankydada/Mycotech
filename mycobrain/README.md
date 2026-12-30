# MycoBrain

A trained neural network that runs the climate of a grow room, a digital twin to train and test it in, and a live learner that adapts to each room while it runs.

**Status:** trained and examined in simulated rooms, now with measured Patna weather. Live learning has also been tested on 46 days of readings from a real oyster mushroom house. The AI has not controlled a real room or grown a crop, and no gain in yield, savings or crop loss has been measured.

## Real data

| Part | Data |
|---|---|
| Weather | **Measured.** 93,000 hours from Patna airport. 2015 to 2021 for training and tuning, 2022 for choosing, 2023 to 2025 only for the exam |
| Live learning | **Measured.** 46 days from a real oyster mushroom house in Thailand, run by timers, and 16 days from one real office room |
| Grow room, crop and machines | **Simulated.** Physics, not recordings |

Share of time with temperature, humidity and CO₂ all in band, on 2023 to 2025 weather. Oyster uses the stricter 800 ppm limit here, so do not compare this table with the older one below.

| Crop | Sensor rules | Tuned PI loops | AI |
|---|---:|---:|---:|
| Oyster | 57.6% | 70.2% | **72.8%** |
| Milky | 69.3% | 81.5% | **87.3%** |
| Button | 50.5% | 71.0% | **75.5%** |

All rivals were tuned again on the same training years. Retraining on real weather added about 1.6 to 1.9 points over the first network.

- **Live learning, real oyster house:** 12,374 forecasts, each scored before the AI saw the answer. Forecasts 30 minutes ahead were 34% (temperature), 32% (humidity) and 32% (CO₂) better than assuming no change. The 90% range was right 90% of the time. After the first week they were 5%, 11% and 9% better than "the usual change at this time of day", and 32%, 28% and 29% better than a copy that stopped learning after a week.
  - *How we got there:* the first version, run untouched, was 22 to 25% better than no change but 3 to 12% **worse** than the time-of-day rule, because this house runs on a timer. We then gave the learner that daily routine as an input. So the numbers above are not from a first look at this recording.
- **The same house, no AI involved:** temperature and humidity were both inside our oyster fruiting band (20 to 26 °C, 85 to 93%) 19% of the time, or 77% on a wider band (20 to 30 °C, 80 to 95%). The crop stage was not recorded.
- **Live learning, real office:** 17% (temperature), 18% (humidity) and 17% (CO₂) better than no change. In the last half of the recording CO₂ gained almost nothing.
- **Live learning, control:** +1.1 points in 288 simulated rooms with 2023 to 2025 weather (95% interval 0.7 to 1.5), using 3% less electricity.
- **Fault alarm, complete controller:** named 59 of 60 machines that broke while they were needed. 9 false alarms in 360 healthy room-days.

Sources and licences are in [`data/`](data).

## Live lab

Double-click `start-live-lab.cmd` on Windows, or run `./start-live-lab.sh`. It needs Python 3.11 or newer, and the internet the first time. Choose a recording, a simulated room in real weather, or your own sensors, then open `http://localhost:8000`.

Libraries: [River](https://riverml.xyz) for live learning, FastAPI for the page, Paho for MQTT, SQLite for storage. Training uses PyTorch and Stable-Baselines3. It takes about six minutes on four CPU cores, so no GPU is needed.

**Send readings from your own sensors**, every 15 seconds or so:

```sh
curl -X POST localhost:8000/api/reading -H "Content-Type: application/json" -d '{"temperature":24.1,"humidity":88,"co2":760}'
```

or over MQTT, with a broker such as Mosquitto on your network:

```sh
python -m mycobrain.live.server --source mqtt://192.168.1.10/mycotech/room1
python -m mycobrain.live.sensor_node --broker 192.168.1.10        # on the Raspberry Pi
```

`sensor_node` has been tested over a real MQTT connection with made-up readings, not yet with sensors attached. The lab stores every reading, saves what it has learned and continues after a restart. It gives advice only and cannot switch a machine.

**Repeat the tests:**

```sh
python -m mycobrain.tune real 240
python -m mycobrain.train 1 10e6 runs/r1 real
python -m mycobrain.choose real runs/r1.zip
python -m mycobrain.evaluate real
python -m mycobrain.live.replay_exam office mycobrain/data/office_recording.csv
python -m mycobrain.live.replay_exam oyster_house mycobrain/data/oyster_house_recording.csv.gz
python -m mycobrain.live.farm_checks
python -m mycobrain.manual real
python -m mycobrain.live.alarm_exam
```

## What it does

Every five minutes:

1. `SensorCheck` rejects missing, impossible or frozen readings. Control then goes back to the GrowOS rules. The lab does the same from raw sensor bytes in `sensorbus.py`.
2. `Memory` turns temperature, humidity, CO₂, the clock, the crop recipe and past commands into 25 inputs.
3. `Brain`, a network with 6,019 weights (25 → 64 → 64 → 3), proposes fan, mist and cooler run time.
4. `Learner` predicts the next readings for this room, corrects itself when the real ones arrive, and picks the best of 27 small variations. It may act only while its predictions beat two simple rivals.
5. `shield` applies fixed safety rules. Nothing learned can change them.
6. A second network compares commands with what the air did, and names a fan, mist line or cooler that has stopped working.

## First results, synthetic climate

Share of time that temperature, humidity and CO₂ were all inside the crop's band. Full crop cycles, in rooms and weather never used for training or for choosing the network. Every controller met the same rooms.

| Crop | Timer | Sensor rules | Tuned PI loops | MycoBrain |
|---|---:|---:|---:|---:|
| Oyster (12 months) | 19.9% | 62.4% | 74.6% | **76.3%** |
| Milky (April to October) | 29.4% | 69.0% | 77.6% | **83.4%** |
| Button (November to February) | 9.8% | 47.0% | 62.6% | **66.8%** |
| Saffron, never trained on | 17.6% | 42.7% | 58.8% | **62.9%** |
| Lettuce, never trained on | 15.1% | 39.8% | 47.5% | **56.4%** |
| Microgreens, never trained on | 10.2% | 28.5% | 32.6% | **40.0%** |

These figures are for the network plus the safety shield, with live learning off. In a separate 14 day test on 288 rooms, live learning added 1.8 points (95% interval 1.4 to 2.3). In rooms outside the training range it cut prediction error by about 81%, but control did not clearly improve (+0.2 points, −0.2 to +0.7).

With a small thermostat heater, the oyster result rises from 76.3% to 88.5% over the year. Most of what the AI cannot fix is the cold: January scores 29% without a heater.

All results are in `results/` as JSON.

## Simulation lab

`website/dashboard.html` is the grower's view of the same controller, for three simulated rooms. `website/lab.html` shows the whole loop live: virtual sensors, a simulated room, and the real controller. Amber parts are deterministic, mint parts are learned.

| Deterministic: fixed rules | Probabilistic: learned estimates |
|---|---|
| Decode sensor bytes, check the checksum, refuse missing, frozen, impossible or conflicting readings | Control network: how hard to run fans, mist and cooler |
| Recipe bands and light clock | Room model: what the air will be in 30 minutes, with a 90% range |
| Safety shield on every command | Fault network: probability that a fan, mist line or cooler has failed |
| Safe settings when there is no trustworthy reading | Live learning, used only while it beats two simple rivals |

The network itself is repeatable: the same reading gives the same command. What is uncertain is whether its estimate fits the room.

The Python lab runs `edge.Controller`, the class that reads the real GrowOS log, in a closed loop:

```sh
python -m mycobrain.lab --crop oyster --month 4 --days 4 --break "fan@30" --break "probe A:frozen@60" --break "co2:unplugged@80"
python -m mycobrain.lab_exam                              # 108 rooms, writes results/lab.json
python -m mycobrain.manual                                # hand-run room and electricity comparison
```

In 108 simulated rooms and 62,208 decisions no command broke a safety rule. Unplugged, frozen, badly wired and noisy sensors were noticed within three hours every time, with no false alarms in healthy rooms. About 90% of 30 minute forecasts fell inside their 90% range. **Blind spot:** a slow drift in the single CO₂ sensor was never noticed. Fit a second one, or check it in fresh air every month.

## Run it

```sh
pip install -r mycobrain/requirements.txt
python -m unittest discover -s mycobrain/tests -t .      # Node.js is needed for the parity test
python mycobrain/demo/build.py site                       # website: open site/index.html
```

Run it beside a real room, advice only. It reads the GrowOS log and writes `advice.csv`. It contains no code that can switch a machine on.

```sh
python -m mycobrain.edge path/to/growos.db --crop oyster --stage Fruiting --follow
```

Train it again. No graphics card is needed.

```sh
pip install -r mycobrain/requirements-train.txt
python -m mycobrain.tune                                  # tune the conventional controllers
python -m mycobrain.train 1 8000000 seed1                 # seed, five-minute decisions, output
python -m mycobrain.choose seed1.zip seed2.zip seed3.zip  # pick on validation rooms and export
python -m mycobrain.fit_prior && python -m mycobrain.faults fit
python -m mycobrain.evaluate trained                      # also: unseen, heater, noheater
python -m mycobrain.selflearn
python -m mycobrain.trace                                 # one recorded day and one fan failure, for the film and slides
```

The finished website is in [`website/`](../website). Open `index.html` in Chrome or Edge; it works offline. To rebuild the 3D parts, run these in `mycobrain/demo`:

```sh
npm install
npm run room                                              # writes room.js, then run build.py again
```

The film has its own folder: [`film/`](film).

## How it was trained

- **Data:** generated by `twin.py`, a physics model of a 500 sq ft room. Each simulated room draws its own size, insulation, leaks, machine strength, sensor error and weather around approximate Patna averages.
- **Recipes:** half real mushroom stages, half random made-up bands, so the network learns to follow a recipe instead of memorising crops.
- **Method:** it first imitated a tuned PI controller, then improved with PPO (Stable-Baselines3) for about 20 million five-minute decisions. One of three final seeds was picked on validation rooms.

## Limits

- The twin treats the room as well mixed. Real rooms have hot and damp corners.
- Room parameters are engineering estimates, not measurements of our room. Calibrate them in shadow mode.
- Recipe bands are starting points from grower guidance. Confirm them with the spawn supplier.
- A failed machine that is not needed at the time often shows no sign, so no alarm is raised.
- This is not a personnel gas alarm or an electrical safety system. Use independent hardware cut-outs.

## Credits

The training setup was guided by the Stable-Baselines3 skill from [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills) (MIT), kept in `.claude/skills/stable-baselines3`. Its authors ask that work using it cites Kassis et al. (2026), [arXiv:2609.00065](https://doi.org/10.48550/arXiv.2609.00065). The 3D view uses [three.js](https://threejs.org) (MIT).
