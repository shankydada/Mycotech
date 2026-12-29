"""Fit the factory room model on training rooms driven by the network plus exploration."""
import json
import numpy as np

from .env import Core
from .learner import N_PHI, SC, clock_of, phi
from .net import Brain, HERE


def main(n=384, days=2):
    core, brain = Core(n, 21), Brain()
    r, tw = np.random.default_rng(3), core.t
    X, D, act2 = [], [], np.zeros((3, n))
    y = tw.sense()
    for k in range(288*days):
        act = brain(core.mem.observe(y, tw.band, tw.hour(), tw.light()))
        act = np.clip(act+r.normal(0, .15, act.shape)*(r.random((1, n)) < .5), 0, 1)
        x = phi(y, act, act2, *clock_of(tw))
        tw.step(act)
        core.mem.record(act)
        new = tw.sense()
        X.append(x)
        D.append((new-y)/SC)
        y, act2 = new, act
    X, D = np.stack(X, 2), np.stack(D, 2)                       # features/outputs x room x time
    A = np.einsum("int,jnt->ij", X, X)
    w = np.linalg.solve(A+np.eye(N_PHI), np.einsum("int,knt->ik", X, D)).T
    # Uncertainty of the prior = how much individual rooms differ from the average room.
    dev = []
    for j in range(n):
        a = X[:, j]@X[:, j].T+2*np.eye(N_PHI)
        dev.append(np.linalg.solve(a, X[:, j]@(D[:, j]-w@X[:, j]).T).T)
    var = np.mean(np.square(dev), axis=(0, 1))
    noise = np.mean((D-np.einsum("ki,int->knt", w, X))**2)
    p = np.diag(np.clip(var/noise, .01, 20))
    (HERE/"weights/room_model.json").write_text(json.dumps(
        {"w": np.round(w, 6).tolist(), "p": np.round(p, 5).tolist()}))
    print("prior fitted; R2 per output", np.round(1-((D-np.einsum('ki,int->knt', w, X))**2).mean((1, 2))/D.var((1, 2)), 3))


if __name__ == "__main__":
    main()
