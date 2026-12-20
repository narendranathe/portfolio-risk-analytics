"""A reproducible next-lag regression experiment. Requires Python 3 and NumPy only."""
from pathlib import Path
import json
import numpy as np

ROOT = Path(__file__).parent
H, LOOKBACK = 8, 8
SEED = 7103
rng = np.random.default_rng(SEED)


def data(n):
    """Independent trajectories, normalized around a 12-minute lag."""
    time = np.arange(-LOOKBACK + 1, 2)[None, :]
    lag = rng.uniform(3, 22, (n, 1))
    drift = rng.uniform(-2.3, 2.3, (n, 1))
    amplitude = rng.uniform(0, 4, (n, 1))
    phase = rng.uniform(0, 2 * np.pi, (n, 1))
    wave = amplitude * np.sin(phase + time * rng.uniform(.3, .8, (n, 1)))
    noise = rng.normal(0, .52, (n, LOOKBACK + 1))
    raw = np.round(np.clip(lag + drift*time + wave + noise, 0, 32), 1)
    return (raw[:, :-1] - 12) / 12, (raw[:, -1:] - 12) / 12


def sigmoid(x):
    return 1 / (1 + np.exp(-x))


def forward(x, params, reset=False):
    w, b, v, a = params
    h = c = np.zeros((len(x), H))
    states = []
    for row in x.T:
        if reset:
            h = c = np.zeros_like(h)
        z = np.column_stack((row, h))
        fi, ii, gi, oi = np.split(z @ w + b, 4, axis=1)
        f, i, g, o = sigmoid(fi), sigmoid(ii), np.tanh(gi), sigmoid(oi)
        prev = c
        c = f * prev + i * g
        h = o * np.tanh(c)
        states.append((z, f, i, g, o, prev, c, h))
    return h @ v + a, states


def gradients(x, y, params):
    w, b, v, _ = params
    pred, states = forward(x, params)
    dy = 2 * (pred - y) / len(x)
    dv = states[-1][-1].T @ dy
    da = dy.sum(0)
    dh, dc = dy @ v.T, 0
    dw, db = np.zeros_like(w), np.zeros_like(b)
    for z, f, i, g, o, prev, c, h in reversed(states):
        tanh = np.tanh(c)
        dc = dc + dh * o * (1 - tanh*tanh)
        dz = np.hstack((dc*prev*f*(1-f), dc*g*i*(1-i), dc*i*(1-g*g), dh*tanh*o*(1-o)))
        dw += z.T @ dz
        db += dz.sum(0)
        dh, dc = (dz @ w.T)[:, 1:], dc * f
    return dw, db, dv, da


def train(x, y, rng=rng):
    params = [rng.normal(0, .38, (H+1, 4*H)), np.zeros(4*H),
              rng.normal(0, .27, (H, 1)), np.zeros(1)]
    params[1][:H] = 1
    # Validate backpropagation using a finite difference from every parameter group.
    grads = gradients(x[:6], y[:6], params)
    for p, g in zip(params, grads):
        old = p.flat[0]
        p.flat[0] = old + 1e-5
        upper = ((forward(x[:6], params)[0]-y[:6])**2).mean()
        p.flat[0] = old - 1e-5
        lower = ((forward(x[:6], params)[0]-y[:6])**2).mean()
        p.flat[0] = old
        assert abs((upper-lower)/2e-5-g.flat[0]) < 1e-6
    m, u = [np.zeros_like(p) for p in params], [np.zeros_like(p) for p in params]
    t = 0
    for epoch in range(54):
        for indices in np.array_split(rng.permutation(len(x)), len(x)//64):
            t += 1
            step = .012 if epoch < 44 else .003
            for k, grad in enumerate(gradients(x[indices], y[indices], params)):
                m[k] = .9*m[k] + .1*grad
                u[k] = .999*u[k] + .001*grad*grad
                params[k] -= step * (m[k]/(1-.9**t)) / (np.sqrt(u[k]/(1-.999**t)) + 1e-8)
    return params


def main():
    x, y = data(4096)
    tx, ty = data(512)
    params = train(x, y)
    def predict(values, reset=False):
        return np.clip(12 + 12 * forward(values, params, reset)[0], 0, 32)
    # Ordinary least squares trained on the identical eight observations.
    linear = np.linalg.lstsq(np.column_stack((x, np.ones(len(x)))), y, rcond=None)[0]
    baselines = dict(lstm=predict(tx), last=12 + 12*tx[:, -1:],
                     linear=np.clip(12+12*(np.column_stack((tx, np.ones(len(tx)))) @ linear), 0, 32),
                     reset=predict(tx, True))
    metrics = {k: round(float(np.abs(v-(12+ty*12)).mean()), 5) for k,v in baselines.items()}
    demos = [[3, 4, 5, 7, 9, 10, 12, 14], [25, 24, 23, 21, 19, 18, 16, 14], [3, 3, 4, 4, 4, 3, 4, 14]]
    cases = []
    for label, seq in zip(['Rising', 'Falling', 'Spike'], demos):
        sample = (np.array([seq])-12)/12
        cases.append(dict(label=label, seq=seq, forecast=round(float(predict(sample)[0,0]), 8),
                          reset=round(float(predict(sample, True)[0,0]), 8)))
    model = dict(seed=SEED, width=H, train=len(x), test=len(tx), mae=metrics, demos=cases,
                 w=params[0].tolist(), b=params[1].tolist(), v=params[2].ravel().tolist(), bias=float(params[3][0]))
    (ROOT/'lstm.json').write_text(json.dumps(model, indent=1)+'\n')
    print(metrics, cases)


if __name__ == '__main__':
    main()
