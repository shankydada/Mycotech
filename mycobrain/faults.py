"""Early-warning network: which piece of equipment has stopped doing its job?

It sees only commands and sensor readings. Trained on simulated failures in training
rooms, tested on failures in rooms it has never seen."""
import json
import sys
from multiprocessing import Pool
import numpy as np

from .features import Memory
from .net import Brain, HERE, forward, load
from .weather import EXAM, TRAIN

LABELS = ["Healthy", "Fan not moving air", "Mist not arriving", "Cooler not cooling"]
REAL = "real" in sys.argv
BRAIN = "controller_real" if REAL else "controller"
NAME = "faults_real" if REAL else "faults"
# How sure it must be for an hour before it warns. The stricter level for real weather was chosen
# on 2022: at .9 a small cooler in a heatwave was too often called broken.
LEVEL = .98 if REAL else .9
CHANNELS, WINDOW = 9, 24        # two hours
IN_USE = .05                    # a failure matters if the machine was wanted at least 5% of the time


def signals(y, band, act, hour):
    return np.stack([(y[0]-22)/10, (y[1]-80)/20, (y[2]-900)/1000, *act,
                     np.sin(np.pi*hour/12), np.cos(np.pi*hour/12), (y[0]-(band[0]+band[1])/2)/3])


def summary(buf):
    """buf: channel x room x WINDOW. Compact features for the classifier."""
    y, a = buf[:3], buf[3:6]
    dy = np.diff(y, axis=2)
    am = a[:, :, :-1]
    c = [(dy[i]*(am[j]-am[j].mean(-1, keepdims=True))).mean(-1)*50 for i in range(3) for j in range(3)]
    lift = [(dy[i]*am[j]).sum(-1)/(am[j].sum(-1)+.2)*10 for i in range(3) for j in range(3)]
    parts = [y[:, :, -1], y.mean(-1), y[:, :, -1]-y[:, :, 0], a.mean(-1), a[:, :, -6:].mean(-1),
             np.stack(c), np.stack(lift), buf[6:, :, -1]]
    return np.clip(np.concatenate(parts), -5, 5)


def collect(job):
    """Rooms run three days; each may lose one device at a random time."""
    from .env import Core                     # needs the training packages; running the AI does not
    seed, n, days, years, weights = job
    core, brain = Core(n, seed, years), Brain(load(weights)["layers"])
    tw, r = core.t, np.random.default_rng(seed+1)
    core.age[:] = 0
    kind = r.integers(0, 4, n)
    when = r.integers(288, 288*(days-1), n)
    buf, X, Y, T = np.zeros((CHANNELS, n, WINDOW)), [], [], []
    asked = np.zeros((3, n))                  # duty requested after the failure
    for k in range(288*days):
        for d in range(3):
            tw.work[d, (kind == d+1) & (k == when)] = r.uniform(0, .15)
        y = tw.sense()
        act = brain(core.mem.observe(y, tw.band, tw.hour(), tw.light()))
        buf = np.concatenate([buf[:, :, 1:], signals(y, tw.band, act, tw.hour())[:, :, None]], 2)
        tw.step(act)
        core.mem.record(act)
        asked += act*(k > when)/(288*days-when)
        if k >= 144 and k % 3 == 0:
            X.append(summary(buf).T)
            Y.append(np.where(k > when, kind, 0))
            T.append(k-when)
    return np.stack(X), np.stack(Y), np.stack(T), kind, np.where(kind > 0, asked[np.maximum(kind-1, 0), np.arange(n)], 0)


def fit(steps=6000):
    import torch
    torch.manual_seed(0)
    torch.set_num_threads(4)
    with Pool(4) as p:
        parts = p.map(collect, [(5000+i, 500, 4, TRAIN if REAL else None, BRAIN) for i in range(12)])
    X = np.concatenate([p[0].reshape(-1, p[0].shape[2]) for p in parts])
    Y = np.concatenate([p[1].ravel() for p in parts])
    T = np.concatenate([p[2].ravel() for p in parts])
    keep = (T <= 0) | (T >= 12) | (Y == 0)           # first hour after failure is ambiguous
    X, Y = torch.tensor(X[keep], dtype=torch.float32), torch.tensor(Y[keep])
    net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], 64), torch.nn.Tanh(),
                              torch.nn.Linear(64, 32), torch.nn.Tanh(), torch.nn.Linear(32, 4))
    opt = torch.optim.AdamW(net.parameters(), 3e-3, weight_decay=1e-3)
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps)
    for _ in range(steps):
        i = torch.randint(len(X), (2048,))
        loss = torch.nn.functional.cross_entropy(net(X[i]), Y[i])
        opt.zero_grad()
        loss.backward()
        opt.step()
        sch.step()
    ls = [(np.round(m.weight.detach().numpy().astype(float), 5).tolist(),
           np.round(m.bias.detach().numpy().astype(float), 5).tolist()) for m in net if hasattr(m, "weight")]
    n = sum(np.size(w)+np.size(b) for w, b in ls)
    (HERE/f"weights/{NAME}.json").write_text(json.dumps({"labels": LABELS, "parameters": n, "level": LEVEL, "layers": ls}))


def alarms(X, layers, level=.9, hold=4):
    """An alarm needs `hold` confident readings in a row (one hour)."""
    z = forward(layers, X)
    p = np.exp(z-z.max(-1, keepdims=True))
    p /= p.sum(-1, keepdims=True)
    c = np.where((p.max(-1) > level), p.argmax(-1), 0)
    out = np.zeros_like(c)
    for t in range(hold-1, len(c)):
        out[t] = np.where((c[t-hold+1:t+1] == c[t]).all(0), c[t], 0)
    return out


def exam():
    net = load(NAME)
    layers, level = net["layers"], net.get("level", .9)
    with Pool(4) as p:
        parts = p.map(collect, [(990_000+i, 500, 4, EXAM if REAL else None, BRAIN) for i in range(4)])
    conf, need, delay, false_days, days = np.zeros((4, 4), int), np.zeros((4, 2), int), {1: [], 2: [], 3: []}, 0, 0.0
    for X, Y, T, kind, asked in parts:
        a = alarms(X, layers, level)
        for j in range(X.shape[1]):
            pre = a[(T[:, j] <= 0) | (kind[j] == 0), j]
            days += len(pre)*15/1440
            false_days += int(((pre[1:] > 0) & (pre[:-1] == 0)).sum()+(pre[0] > 0))
            post = a[(T[:, j] > 0), j] if kind[j] else a[:, j]
            hit = np.flatnonzero(post)
            got = post[hit[0]] if len(hit) else 0
            conf[kind[j], got] += 1
            if asked[j] >= IN_USE:
                need[kind[j]] += [got == kind[j], 1]
            if kind[j] and got == kind[j]:
                delay[kind[j]].append((hit[0]+1)*15/60)
    return {"labels": LABELS, "rooms": int(conf.sum()), "confusion": conf.tolist(),
            "caught_percent": {LABELS[k]: round(100*conf[k, k]/conf[k].sum(), 1) for k in (1, 2, 3)},
            "caught_when_needed_percent": {LABELS[k]: round(100*need[k, 0]/need[k, 1], 1) for k in (1, 2, 3)},
            "rooms_when_needed": {LABELS[k]: int(need[k, 1]) for k in (1, 2, 3)},
            "wrong_machine_percent": round(100*(conf[1:, 1:].sum()-np.trace(conf[1:, 1:]))/conf[1:].sum(), 1),
            "median_hours": {LABELS[k]: round(float(np.median(delay[k])), 1) for k in (1, 2, 3)},
            "false_alarms_per_room_per_30_days": round(30*false_days/days, 2)}


if __name__ == "__main__":
    if "fit" in sys.argv:
        fit()
    res = exam()
    print(json.dumps(res, indent=1))
    (HERE/"results").mkdir(exist_ok=True)
    (HERE/f"results/{NAME}.json").write_text(json.dumps(res, indent=1))
