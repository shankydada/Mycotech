"""Run a trained network with nothing but NumPy (the Pi needs no PyTorch)."""
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent


def forward(layers, x):
    """x: (batch, features). tanh between layers, raw output at the end."""
    for i, (w, b) in enumerate(layers):
        x = x@w.T+b
        if i < len(layers)-1:
            x = np.tanh(x)
    return x


def load(name):
    d = json.loads((HERE/"weights"/f"{name}.json").read_text())
    if "layers" in d:
        d["layers"] = [(np.array(w), np.array(b)) for w, b in d["layers"]]
    return d


class Brain:
    """The learned policy. Observation in, fan / mist / cooler duty out."""

    def __init__(self, layers=None):
        self.layers = layers or load("controller")["layers"]

    def __call__(self, x):
        return np.clip((forward(self.layers, x.T).T+1)/2, 0, 1)
