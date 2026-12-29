"""Live self-learning: predict, compare with what happened, correct, plan again.

1. A small model of THIS room predicts the next reading from the current one and the
   fan / mist / cooler command.
2. Five minutes later the real reading arrives. The error updates the model by
   recursive least squares, so no training job, no cloud and no labels are needed.
3. Before each command it imagines 27 variations on the network's proposal for the next
   15 minutes, using what it has learned about this room, and picks the best.

It may only nudge the network, by a limited amount, and only while its recent
predictions beat the factory model or simple persistence. The safety shield still
has the last word and cannot be learned away."""
import numpy as np

SC = np.array([[1.0], [4.0], [150.0]])     # typical size of a five-minute change
N_PHI = 16
# Chosen on development rooms (seed 700000), then frozen before the final test.
FORGET, HORIZON, STEP = .998, 3, .15
MARGIN, PEN = .7, .01
GRID = np.array([[a, b, c] for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)], float)


def phi(y, act, act2, sin, cos, light):
    """Inputs of the room model. y: T, RH, CO2; act: now; act2: previous command."""
    t, h, c = (y[0]-22)/10, (y[1]-80)/20, (y[2]-900)/1000
    f, m, q = act
    one = np.ones_like(t)
    return np.stack([one, t, h, c, f, m, q, f*t, f*h, f*c, m*h, act2[1], act2[2], sin*one, cos*one, light*one])


class Learner:
    def __init__(self, n, prior, learn=True, gate=True):
        self.n, self.learn, self.gate = n, learn, gate
        self.w0 = np.array(prior["w"])                         # 3 x features, factory model
        self.w = np.repeat(self.w0[None], n, 0)                # one model per room
        self.P0 = np.array(prior["p"])
        self.P = np.repeat(self.P0[None], n, 0)
        self.err = np.ones((3, n))                             # recent error, live model
        self.ref = np.ones((3, n))                             # recent error, best simple rival
        self.last, self.act2, self.seen = None, np.zeros((3, n)), 0

    def update(self, y):
        """Score the prediction made five minutes ago, then learn from it."""
        if self.last is None:
            return
        x, y0 = self.last
        d = (y-y0)/SC                                          # what really happened
        e = d-np.einsum("nkj,jn->kn", self.w, x)
        a = .02
        self.err += a*(np.abs(e)-self.err)
        # The rival is whichever is better: the factory model or "nothing changes".
        self.refs = getattr(self, "refs", np.ones((2, 3, self.n)))
        self.refs[0] += a*(np.abs(d-self.w0@x)-self.refs[0])
        self.refs[1] += a*(np.abs(d)-self.refs[1])
        self.ref = self.refs.min(0)
        self.seen += 1
        if self.learn:
            Px = np.einsum("nij,jn->ni", self.P, x)
            k = Px/(1+np.einsum("ni,in->n", Px, x))[:, None]
            self.w += np.einsum("kn,nj->nkj", np.clip(e, -2, 2), k)
            self.P = self.P-np.einsum("ni,nj->nij", k, Px)
            # Forget slowly, towards the factory uncertainty. Plain exponential forgetting
            # lets the uncertainty grow without limit in a steady room, and then diverges.
            self.P += (1-FORGET)*(self.P0-self.P)
            self.P = (self.P+self.P.transpose(0, 2, 1))/2

    def imagine(self, y, acts, clock, steps=HORIZON):
        """Roll the model ahead for a batch of candidate commands."""
        k = acts.shape[2]
        z = np.repeat(y[:, :, None], k, 2)
        a2 = np.repeat(self.act2[:, :, None], k, 2)
        sin, cos, light = (np.broadcast_to(c, (self.n,))[:, None] for c in clock)
        path = []
        for _ in range(steps):
            x = phi(z, acts, a2, sin, cos, light)
            z = z+np.einsum("nkj,jnc->knc", self.w, x)*SC[:, :, None]
            z = np.clip(z, [[[0]], [[5]], [[350]]], [[[45]], [[100]], [[6000]]])
            a2 = acts
            path.append(z)
        return np.stack(path)

    def improve(self, y, band, act, clock):
        """Return the network's command, nudged where this room's model says it helps."""
        cand = np.clip(act[:, :, None]+STEP*GRID.T[:, None, :], 0, 1)
        path = self.imagine(y, cand, clock)
        b = band[:, :, None]
        th, hh = (b[1]-b[0])/2, (b[3]-b[2])/2
        # Aim a little inside the band so that sensor error does not push it out.
        cost = 0
        for i in range(HORIZON):
            t, h, c = path[i]
            cost = cost+(np.maximum(0, np.abs(t-(b[0]+b[1])/2)/th-MARGIN)**2
                         + np.maximum(0, np.abs(h-(b[2]+b[3])/2)/hh-MARGIN)**2
                         + np.maximum(0, (c-b[4]+100)/300)**2)
        cost = cost/HORIZON+PEN*np.abs(cand-act[:, :, None]).sum(0)+.02*cand[2]+.005*cand[:2].sum(0)
        best = cost.argmin(1)
        new = cand[:, np.arange(self.n), best]
        trust = (self.err < self.ref).all(0) if self.gate else True
        return np.where(trust & (self.seen >= 72), new, act)     # six hours of listening first

    def commit(self, y, act, clock):
        sin, cos, light = clock
        self.last = (phi(y, act, self.act2, sin, cos, light), y.copy())
        self.act2 = act.copy()


def clock_of(tw):
    h = tw.hour()
    return np.sin(np.pi*h/12), np.cos(np.pi*h/12), tw.light()
