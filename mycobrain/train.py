"""Train the controller with PPO.   python -m mycobrain.train SEED STEPS OUT [RESUME] [real]"""
import json
import sys
import time
import numpy as np
import torch
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import BaseCallback

from .baselines import tuned
from .env import Core, GrowVec
from .weather import TRAIN


def imitate(model, seed, n=512, rounds=3, steps=288):
    """Head start: copy the tuned PI controller before improving on it by trial and error.

    DAgger style. From round two the network drives and the PI controller only labels
    what it would have done, so the network also learns to recover from its own errors."""
    net, X, A = model.policy, [], []
    opt = torch.optim.Adam(net.parameters(), 1e-3)
    for k in range(rounds):
        core, pi = Core(n, 10_000*seed+k), tuned("pi", n)
        r = np.random.default_rng(seed+k)
        for t in range(steps):
            y = core.t.sense()
            label = 2*pi(y, core.t.band)-1
            m = core.mem
            x = m.observe(y, core.t.band, core.t.hour(), core.t.light()).T.astype(np.float32)
            act = net.predict(x, deterministic=True)[0].T if k else label
            if t >= 24:                     # let the PI integrators settle first
                X.append(x)
                A.append(label.T.astype(np.float32))
            core.step(np.clip(act+r.normal(0, .2, act.shape), -1, 1).T)
        x, a = torch.tensor(np.concatenate(X)), torch.tensor(np.concatenate(A))
        for _ in range(1500):
            i = torch.randint(len(x), (2048,))
            # The mean may saturate past +-1, so compare after clipping plus a small leash.
            mu = net.action_net(net.mlp_extractor.policy_net(x[i]))
            loss = ((mu-a[i])**2).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
        print("imitation round", k+1, "error", round(float(loss), 4), flush=True)


class Log(BaseCallback):
    def __init__(self, path):
        super().__init__()
        self.path, self.rows, self.t0 = path, [], time.time()

    def _on_step(self):
        return True

    def _on_rollout_end(self):
        b = self.model.ep_info_buffer
        if b:
            self.rows.append([self.num_timesteps, round(float(np.mean([e["r"]/e["l"] for e in b])), 4)])
            if len(self.rows) % 25 == 0:
                print(*self.rows[-1], f"{time.time()-self.t0:.0f}s", flush=True)
                self.path.write_text(json.dumps(self.rows))


def main(seed, steps, out, resume=None, years=None):
    from pathlib import Path
    torch.set_num_threads(1)
    env = GrowVec(256, seed, years)
    model = PPO("MlpPolicy", env, seed=seed, device="cpu", n_steps=64, batch_size=2048, n_epochs=6,
                gamma=.985, gae_lambda=.95, ent_coef=0.0, target_kl=.03, clip_range=.2,
                learning_rate=lambda f: 1e-4+6e-4*f, stats_window_size=512,
                policy_kwargs=dict(net_arch=dict(pi=[64, 64], vf=[128, 128]), log_std_init=-1.6))
    if resume:                          # carry on from an earlier checkpoint
        model.set_parameters(resume)
    else:
        imitate(model, seed)
    model.learning_rate = lambda f: 3e-5+(1.5e-4 if resume else 3e-4)*f
    model._setup_lr_schedule()
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    log = Log(out.with_suffix(".curve.json"))
    model.learn(steps, callback=log)
    log.path.write_text(json.dumps(log.rows))
    model.save(out)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "real"]
    main(int(args[0]), int(float(args[1])), *args[2:4], years=TRAIN if "real" in sys.argv else None)
