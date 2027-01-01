"""Apply the final measured tuning to the two transient banks."""

from craft import KIT, P, RATE, hz, load, np, read, save, sec, sg


def harmonic_fit(x, f, lo, hi):
    part = x[:, sec(lo) : sec(hi)]
    r = np.linspace(0.974, 1.026, 241)
    relative = 1200 * np.log2(r)
    w = part * np.hanning(part.shape[-1])
    curves = np.array(
        [
            np.sum(
                np.abs(sg.zoom_fft(w, [f * h * r[0], f * h * r[-1]], len(r), fs=RATE, endpoint=True)) ** 2,
                axis=0,
            )
            for h in (1, 2, 3, 4)
        ]
    )
    # Avoid mistaking an intentionally sharp mode for the fundamental.
    peaks = np.max(curves, axis=1)
    relative_power = (peaks / max(1e-10, np.max(peaks))) ** 0.48
    normed = curves / np.maximum(peaks[:, None], 1e-12)
    fit = np.average(normed, axis=0, weights=[1.8, 0.5, 0.18, 0.1] * relative_power)
    fine = relative[np.argmax(fit)]
    return fine, relative[np.argmax(curves[0])], relative_power[0]


def study(name):
    data = read(KIT / (name + ".duetmap"))
    results = []
    for z in data["zones"]:
        sr, x = load(KIT / z["file"])
        assert sr == RATE
        k = hz(z["root"])
        a = harmonic_fit(x, k, 0.018, 0.195)
        b = harmonic_fit(x, k, 0.058, 0.336)
        c = harmonic_fit(x, k, 0.157, 0.52)
        results.append([z["root"], z["velLo"], a[0], b[0], c[0], b[1], b[2]])
    res = np.array(results)
    print(name)
    for j in np.unique(res[:, 1]):
        sl = res[res[:, 1] == j]
        print(int(j), "early mid late fundamental strength", np.round(np.median(sl[:, 2:], axis=0), 2))
        print(" extremes", np.round(sl[np.argsort(-np.abs(sl[:, 3]))[:3]], 1).tolist())
    save(P / "qa" / f"{name} tune.json", res.tolist())


def apply(name):
    data = read(KIT / (name + ".duetmap"))
    rows = read(P / "qa" / f"{name} tune.json")
    assert len(data["zones"]) == len(rows)
    offsets = []
    for z, row in zip(data["zones"], rows):
        k, v, a, b, c, mid, conf = row
        assert z["root"] == k and z["velLo"] == v
        # Favor meat of the note. Keep part of the differences in keys and alternate takes.
        drift = np.average(
            [np.clip(a, -7, 12), np.clip(b, -9, 12), np.clip(c, -9, 12)], weights=[0.18, 0.53, 0.29]
        )
        if conf < 0.37:
            drift = 0.7 * drift + 0.3 * 4.2
        adjust = -0.839 * drift - 0.161 * 3.7
        z["tune"] = round(float(np.clip(adjust, -9, 5)), 1)
        offsets.append(z["tune"])
    save(KIT / (name + ".duetmap"), data)
    print(name, "corrections:", np.percentile(offsets, [0, 25, 50, 75, 100]))


if __name__ == "__main__":
    for model in ("Cameo", "Wiretap"):
        study(model)
        apply(model)
