"""Opt-in trusted NumPy backend; shared validation stays in kernels.execute."""

from cohortplane.node.kernels import NodeRefusal


def train(model, rows, epochs, learning_rate):
    try:
        import numpy as np
    except ImportError as exc:
        raise NodeRefusal("execution_failed") from exc
    x = np.asarray([r[1] for r in rows], dtype=np.float64)
    y = np.asarray([r[2] for r in rows], dtype=np.float64)
    weights = np.asarray(model["weights"], dtype=np.float64)
    bias = model["intercept"]
    rate = learning_rate / len(rows)
    for _ in range(epochs):
        z = x @ weights + bias
        # Stable sigmoid without evaluating an overflowing unused branch.
        probabilities = np.empty_like(z)
        positive = z >= 0
        probabilities[positive] = 1 / (1 + np.exp(-z[positive]))
        negative_exp = np.exp(z[~positive])
        probabilities[~positive] = negative_exp / (1 + negative_exp)
        error = probabilities - y
        weights = np.clip(weights - rate * (x.T @ error), -20, 20)
        bias = float(np.clip(bias - rate * error.sum(), -20, 20))
    return {"weights": weights.tolist(), "intercept": bias}
