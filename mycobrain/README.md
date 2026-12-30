# MycoBrain

A trained neural network that runs the climate of a grow room, a digital twin to train and test it in, and a live learner that adapts to each room while it runs.

**Status:** trained and tested in simulation only. It has not grown a real crop. No gain in yield, savings or crop loss has been measured.

## What it does

Every five minutes:

1. `SensorCheck` rejects missing, impossible or frozen readings. Control then goes back to the GrowOS rules. The lab does the same from raw sensor bytes in `sensorbus.py`.
2. `Memory` turns temperature, humidity, CO₂, the clock, the crop recipe and past commands into 25 inputs.
3. `Brain`, a network with 6,019 weights (25 → 64 → 64 → 3), proposes fan, mist and cooler run time.
4. `Learner` predicts the next readings for this room, corrects itself when the real ones arrive, and picks the best of 27 small variations. It may act only while its predictions beat two simple rivals.
5. `shield` applies fixed safety rules. Nothing learned can change them.
6. A second network compares commands with what the air did, and names a fan, mist line or cooler that has stopped working.

## Results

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
