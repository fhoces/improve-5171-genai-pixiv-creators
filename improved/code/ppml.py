"""Poisson regression with several sets of fixed effects and errors clustered by one id (equation 2 of the paper).

Plain steps (the method of the Stata command ppmlhdfe, Correia, Guimaraes and Zylkin 2020):
  1. drop rows alone in a fixed-effect group, and groups whose outcome is all zero, again and again until none is left;
  2. iteratively reweighted least squares: at each round, take the fixed effects out of the working outcome and of the
     regressors by alternating weighted means (weights = fitted means), then weighted least squares on what is left;
  3. clustered variance: bread x (sum over clusters of the summed scores, squared) x bread, scores = demeaned x times
     (y - fitted mean), times the small-sample factor chosen in settings.json.
"""
import numpy as np
from scipy.special import gammaln


def codes(values):
    _, inv = np.unique(np.asarray(values, dtype=str), return_inverse=True)
    return inv


def drop_rows(y, fes, singletons=True, separated=True):
    keep = np.ones(len(y), dtype=bool)
    while True:
        changed = False
        for g in fes:
            n = np.bincount(g[keep], minlength=g.max() + 1)
            tot = np.bincount(g[keep], weights=y[keep], minlength=g.max() + 1)
            bad = np.zeros(len(y), dtype=bool)
            if singletons:
                bad |= n[g] == 1
            if separated:
                bad |= tot[g] == 0
            bad &= keep
            if bad.any():
                keep &= ~bad
                changed = True
        if not changed:
            return keep


def demean(v, fes, w, tol, maxit=10000):
    v = v.copy()
    sw = [np.bincount(g, weights=w, minlength=g.max() + 1) for g in fes]
    for _ in range(maxit):
        delta = 0.0
        for g, s in zip(fes, sw):
            m = np.bincount(g, weights=w * v, minlength=g.max() + 1) / s
            v -= m[g]
            delta = max(delta, np.abs(m).max())
        if delta < tol:
            return v
    raise RuntimeError("alternating projections did not converge")


def fepois(y, X, fes, cluster, small_sample="G_over_G1", singletons=True, separated=True, tol=1e-10, maxit=200):
    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float).reshape(len(y), -1)
    fes = [codes(f) for f in fes]
    cl = codes(cluster)
    keep = drop_rows(y, fes, singletons, separated)
    n_before = len(y)
    y, X, cl = y[keep], X[keep], cl[keep]
    fes = [codes(g[keep]) for g in fes]
    cl = codes(cl)

    mu = (y + y.mean()) / 2.0
    eta = np.log(mu)
    dev_old = np.inf
    beta = np.zeros(X.shape[1])
    for it in range(maxit):
        z = eta + (y - mu) / mu
        zt = demean(z, fes, mu, tol * 1e-2)
        Xt = np.column_stack([demean(X[:, j], fes, mu, tol * 1e-2) for j in range(X.shape[1])])
        A = Xt.T @ (mu[:, None] * Xt)
        beta = np.linalg.solve(A, Xt.T @ (mu * zt))
        e = zt - Xt @ beta
        eta = z - e
        mu = np.exp(eta)
        pos = y > 0
        dev = 2.0 * (np.sum(y[pos] * np.log(y[pos] / mu[pos])) - np.sum(y - mu))
        if abs(dev - dev_old) / max(dev, 0.1) < tol:
            break
        dev_old = dev
    else:
        raise RuntimeError("Poisson iterations did not converge")

    Xt = np.column_stack([demean(X[:, j], fes, mu, tol * 1e-2) for j in range(X.shape[1])])
    bread = np.linalg.inv(Xt.T @ (mu[:, None] * Xt))
    scores = Xt * (y - mu)[:, None]
    G = cl.max() + 1
    S = np.zeros((G, X.shape[1]))
    np.add.at(S, cl, scores)
    V = bread @ (S.T @ S) @ bread
    if small_sample == "G_over_G1":
        V *= G / (G - 1.0)
    elif small_sample != "none":
        raise SystemExit("small_sample: 'G_over_G1' or 'none'")
    lf = gammaln(y + 1.0).sum()
    ll = np.sum(y * eta - mu) - lf
    ybar = y.mean()
    ll0 = np.sum(y) * np.log(ybar) - len(y) * ybar - lf
    return {"beta": beta, "se": np.sqrt(np.diag(V)), "n": len(y), "n_before_drops": n_before,
            "clusters": int(G), "iterations": it + 1, "pseudo_r2": 1.0 - ll / ll0}
