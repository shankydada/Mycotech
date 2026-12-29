"""Convert a Stable-Baselines3 checkpoint to plain JSON weights."""
import json
import sys
import numpy as np
from stable_baselines3 import PPO

from .net import HERE, forward


def layers(path):
    p = PPO.load(path, device="cpu").policy
    mods = [m for m in p.mlp_extractor.policy_net if hasattr(m, "weight")]+[p.action_net]
    return [(m.weight.detach().numpy().astype(float), m.bias.detach().numpy().astype(float)) for m in mods]


def main(path, name="controller"):
    ls = layers(path)
    # Same answer as PyTorch before anything is written.
    x = np.random.default_rng(0).uniform(-4, 4, (500, ls[0][0].shape[1]))
    ref = PPO.load(path, device="cpu").predict(x.astype(np.float32), deterministic=True)[0]
    assert np.abs(np.clip(forward(ls, x), -1, 1)-ref).max() < 1e-4
    ls = [(np.round(w, 5).tolist(), np.round(b, 5).tolist()) for w, b in ls]
    (HERE/"weights").mkdir(exist_ok=True)
    n = sum(np.size(w)+np.size(b) for w, b in ls)
    (HERE/"weights"/f"{name}.json").write_text(json.dumps({"parameters": n, "layers": ls}))
    print("exported", n, "parameters")


if __name__ == "__main__":
    main(*sys.argv[1:])
