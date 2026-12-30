"""Training environments built on the twin.

GrowVec: batched environment for Stable-Baselines3 (fast).
GrowRoom: ordinary single-room Gymnasium wrapper, used for the API check."""
import gymnasium as gym
import numpy as np
from stable_baselines3.common.vec_env import VecEnv

from .features import Memory, N_OBS
from .recipes import RECIPES, STRICT
from .score import reward
from .twin import Twin
from .weather import RealTwin

HORIZON = 288*2     # two days per training episode
STAGES = [s[2:] for crop in RECIPES.values() for s in crop]
REAL_STAGES = [s[2:] for crop in STRICT.values() for s in crop]


def random_stage(r, stages=STAGES):
    """Half real mushroom stages, half invented ones, so the network learns to follow
    any recipe instead of memorising three crops."""
    if r.random() < .5:
        return stages[r.integers(len(stages))]
    t, h = r.uniform(12, 30), r.uniform(45, 88)
    plant = r.random() < .4
    return (t, t+r.uniform(3, 7), h, min(96, h+r.uniform(8, 16)),
            5000 if r.random() < .25 else r.uniform(800, 1500),
            r.integers(8, 17) if plant else r.choice([0, 12]),
            r.uniform(-.7, 0) if plant else r.uniform(.6, 1.4))


class Core:
    """years: None for the synthetic climate, or the years of measured Patna weather to use."""

    def __init__(self, n, seed, years=None):
        self.n, self.years = n, years
        self.t = Twin(n, seed) if years is None else RealTwin(n, seed, years, days=6)
        self.mem = Memory(n)
        self.age = np.zeros(n, int)
        self.start(np.arange(n))
        self.age = self.t.rng.integers(0, HORIZON, n)   # desynchronise episodes

    def start(self, i):
        t, r = self.t, self.t.rng
        t.reset(i)
        t.set_stage(i, np.array([random_stage(r, STAGES if self.years is None else REAL_STAGES) for _ in i]).T)
        t.month[i] = r.integers(0, 12, len(i))
        t.minute[i] = r.integers(0, 1440, len(i))
        if self.years is not None:
            t.begin(i, t.month[i])
        far = r.random(len(i)) < .3
        t.place(i[~far])
        t.place(i[far], near=False)
        self.age[i] = 0
        self.mem.reset(i, t.sense())

    def obs(self):
        t = self.t
        return self.mem.observe(t.sense(), t.band, t.hour(), t.light()).T.astype(np.float32)

    def step(self, a):
        t = self.t
        act = np.clip((np.asarray(a, float).T+1)/2, 0, 1)
        kwh, litres = t.step(act)
        r = reward(t.true(), t.band, kwh, litres, t.st[4], act, self.mem.prev)
        self.mem.record(act)
        self.age += 1
        return r


class GrowVec(VecEnv):
    def __init__(self, n, seed, years=None):
        self.core = Core(n, seed, years)
        super().__init__(n, gym.spaces.Box(-4, 4, (N_OBS,), np.float32),
                         gym.spaces.Box(-1, 1, (3,), np.float32))
        self.ret, self.len = np.zeros(n), np.zeros(n, int)

    def reset(self):
        return self.core.obs()

    def step_async(self, actions):
        self.a = actions

    def step_wait(self):
        r = self.core.step(self.a)
        self.ret += r
        self.len += 1
        done = self.core.age >= HORIZON
        obs = self.core.obs()
        infos = [{} for _ in range(self.num_envs)]
        i = np.flatnonzero(done)
        if len(i):
            for j in i:          # a time limit, not a failure: SB3 bootstraps the value
                infos[j] = {"terminal_observation": obs[j], "TimeLimit.truncated": True,
                            "episode": {"r": self.ret[j], "l": self.len[j], "t": 0}}
            self.core.start(i)
            self.ret[i], self.len[i] = 0, 0
            fresh = self.core.mem
            t = self.core.t
            keep = [m.copy() for m in (fresh.fast, fresh.slow)]
            new = fresh.observe(t.sense(), t.band, t.hour(), t.light()).T.astype(np.float32)
            fresh.fast, fresh.slow = keep
            obs[i] = new[i]
        return obs, r.astype(np.float32), done, infos

    def close(self):
        pass

    def get_attr(self, name, indices=None):
        return [None]*self.num_envs

    def set_attr(self, name, value, indices=None):
        pass

    def env_method(self, name, *a, indices=None, **k):
        return [None]*self.num_envs

    def env_is_wrapped(self, cls, indices=None):
        return [False]*self.num_envs


class GrowRoom(gym.Env):
    observation_space = gym.spaces.Box(-4, 4, (N_OBS,), np.float32)
    action_space = gym.spaces.Box(-1, 1, (3,), np.float32)

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.core = Core(1, int(self.np_random.integers(2**31)))
        self.core.age[:] = 0
        return self.core.obs()[0], {}

    def step(self, action):
        r = self.core.step(np.asarray(action)[None])
        return self.core.obs()[0], float(r[0]), False, bool(self.core.age[0] >= HORIZON), {}
