"""Evaluate a peck classifier, holding out each recording group.

Two models: nearest centroid ("centroid", the default) and L2-regularised
logistic regression ("logistic") whose alert threshold is tuned only on
groups other than the held-out one (nested leave-one-group-out).

Reports the study protocol metrics: class counts, confusion matrix,
per-class recall and false alerts per monitored hour, with optional
group-bootstrap intervals for the alert label.
"""
import argparse
import csv
import sys

import numpy as np

REQUIRED = ("sha256", "group", "label")
# Classifier features written by monitor.py in this repository; always present.
FEATURES = ("rms", "crossings_per_second", "clipped_fraction")
# Acquisition settings that must match across clips, or the features of
# different clips are not comparable.
SETTINGS = ("sample_rate",)
# Columns that describe a clip rather than measure it; never used as features.
METADATA = REQUIRED + SETTINGS + ("dc_offset", "duration_s", "source", "start_seconds", "_source")


class InputError(Exception):
    """Raised for problems in the supplied CSV files."""


def load_rows(filenames):
    """Read labeled rows from feature CSVs written by the same monitor."""
    rows = []
    seen = {}
    header = header_file = None
    for filename in filenames:
        with open(filename, newline="", encoding="utf-8-sig") as stream:
            reader = csv.DictReader(stream)
            columns = reader.fieldnames or []
            missing = [c for c in REQUIRED if c not in columns]
            if missing:
                raise InputError(
                    f"{filename} is missing column(s) {', '.join(missing)}; "
                    "use CSV files written by monitor.py")
            missing = [c for c in FEATURES if c not in columns]
            if missing:
                raise InputError(
                    f"{filename} is not a chicken sound feature CSV: it lacks {', '.join(missing)}. "
                    "It may come from another species' monitor.")
            if header is None:
                header, header_file = columns, filename
            elif set(columns) != set(header):
                raise InputError(
                    f"{filename} has columns {', '.join(columns)} but {header_file} has "
                    f"{', '.join(header)}. This evaluator takes chicken sound CSVs written by this repository's monitor.py only.")
            for line, row in enumerate(reader, start=2):
                if not (row["label"] or "").strip():
                    continue
                if row["sha256"] in seen:
                    raise InputError(
                        f"Recording {row['sha256']} appears in both {seen[row['sha256']]} and "
                        f"{filename} line {line}")
                seen[row["sha256"]] = f"{filename} line {line}"
                row["_source"] = f"{filename} line {line}"
                rows.append(row)
    if not rows:
        raise InputError("Supply labeled feature CSV files")
    return rows


def _number(row, column):
    try:
        value = float(row[column])
    except (TypeError, ValueError):
        raise InputError(f"{row['_source']}: {column} is not a number: {row[column]!r}") from None
    if not np.isfinite(value):
        raise InputError(f"{row['_source']}: {column} is not finite: {row[column]!r}")
    return value


def feature_names(rows, wanted=None):
    """Feature columns to use: 'basic' (default), 'all', or a comma-separated list."""
    available = [c for c in rows[0] if c not in METADATA]
    if wanted in (None, "", "basic"):
        return list(FEATURES)
    if wanted == "all":
        return available
    names = [n.strip() for n in wanted.split(",") if n.strip()]
    unknown = [n for n in names if n not in available]
    if unknown:
        raise InputError(f"Unknown feature(s) {', '.join(unknown)}; available: {', '.join(available)}")
    return names


def prepare(rows, wanted=None):
    """Return feature names, feature matrix, labels, groups and durations."""
    features = feature_names(rows, wanted)
    for setting in SETTINGS:
        if setting in rows[0]:
            values = sorted({_number(row, setting) for row in rows})
            if len(values) > 1:
                raise InputError(
                    f"Clips were recorded at different {setting} values "
                    f"({', '.join(f'{v:g}' for v in values)}); features are not comparable. "
                    "Evaluate one acquisition setting at a time.")
    x = np.array([[_number(row, k) for k in features] for row in rows])
    y = np.array([row["label"].strip() for row in rows])
    groups = np.array([row["group"] for row in rows])
    durations = None
    if "duration_s" in rows[0]:
        durations = np.array([_number(row, "duration_s") for row in rows])
    return features, x, y, groups, durations


def fit_centroid(x, y, classes):
    """Nearest-centroid model: class means and per-feature scale."""
    scale = x.std(axis=0)
    scale[scale == 0] = 1
    return np.array([x[y == c].mean(axis=0) for c in classes]), scale


def predict_centroid(model, x, classes):
    centers, scale = model
    distance = np.sum(((x[:, None, :] - centers[None]) / scale) ** 2, axis=2)
    return np.asarray(classes)[np.argmin(distance, axis=1)]


def fit_logistic(x, positive, strength=1.0, rounds=50):
    """Logistic regression on standardised features, fitted by Newton's method."""
    mean, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale == 0] = 1
    z = np.column_stack([np.ones(len(x)), (x - mean) / scale])
    target = positive.astype(float)
    weights = np.zeros(z.shape[1])
    penalty = np.full(z.shape[1], strength)
    penalty[0] = 0
    for _ in range(rounds):
        p = 1 / (1 + np.exp(-np.clip(z @ weights, -30, 30)))
        gradient = z.T @ (p - target) + penalty * weights
        hessian = (z.T * (p * (1 - p))) @ z + np.diag(penalty + 1e-9)
        step = np.linalg.solve(hessian, gradient)
        weights -= step
        if np.abs(step).max() < 1e-8:
            break
    return mean, scale, weights


def probability(model, x):
    mean, scale, weights = model
    return 1 / (1 + np.exp(-np.clip(weights[0] + ((x - mean) / scale) @ weights[1:], -30, 30)))


def best_threshold(scores, positive):
    """Threshold that maximises balanced recall of positive against the rest."""
    candidates = np.unique(np.quantile(scores, np.linspace(0.01, 0.99, 99)))
    balanced = [(np.mean(scores[positive] >= t) + np.mean(scores[~positive] < t)) / 2 for t in candidates]
    return float(candidates[int(np.argmax(balanced))])


def tuned_logistic(x, positive, groups):
    """Fit on all rows; pick the threshold from out-of-group predictions only."""
    scores = np.empty(len(x))
    for group in np.unique(groups):
        inner = groups != group
        scores[~inner] = probability(fit_logistic(x[inner], positive[inner]), x[~inner])
    return fit_logistic(x, positive), best_threshold(scores, positive)


def _check_groups(y, groups):
    classes = np.unique(y)
    if len(classes) < 2 or any(len(set(groups[y == c])) < 2 for c in classes):
        raise InputError("Each of at least two labels must occur in two independent groups")
    return classes


def cross_validate(x, y, groups):
    """Leave-one-group-out nearest centroid. Returns predicted labels."""
    classes = _check_groups(y, groups)
    predicted = np.empty(len(y), dtype=object)
    for group in np.unique(groups):
        train = groups != group
        model = fit_centroid(x[train], y[train], classes)
        predicted[~train] = predict_centroid(model, x[~train], classes)
    return predicted.astype(str)


def cross_validate_logistic(x, y, groups, alert):
    """Leave-one-group-out logistic regression for two labels.

    The threshold for each held-out group is tuned on the other groups only.
    Returns predicted labels and the thresholds used.
    """
    classes = _check_groups(y, groups)
    if len(classes) != 2:
        raise InputError("The logistic model needs exactly two labels")
    other = [c for c in classes if c != alert][0]
    predicted = np.empty(len(y), dtype=object)
    thresholds = []
    for group in np.unique(groups):
        train = groups != group
        model, threshold = tuned_logistic(x[train], y[train] == alert, groups[train])
        thresholds.append(threshold)
        predicted[~train] = np.where(probability(model, x[~train]) >= threshold, alert, other)
    return predicted.astype(str), thresholds


def metrics(observed, predicted, durations=None):
    """Class counts, confusion matrix, per-class recall, false alerts per hour.

    A false alert for class c is a clip predicted as c whose observed label
    is different. The rate divides by the total duration of all evaluated
    clips, which is the monitored time.
    """
    classes = sorted(set(observed) | set(predicted))
    index = {c: i for i, c in enumerate(classes)}
    confusion = np.zeros((len(classes), len(classes)), dtype=int)
    for o, p in zip(observed, predicted):
        confusion[index[o], index[p]] += 1
    counts = confusion.sum(axis=1)
    recall = {c: (confusion[i, i] / counts[i] if counts[i] else None) for c, i in index.items()}
    false_alerts = {c: int(confusion[:, i].sum() - confusion[i, i]) for c, i in index.items()}
    hours = None
    per_hour = None
    if durations is not None:
        hours = float(np.sum(durations)) / 3600
        if hours > 0:
            per_hour = {c: n / hours for c, n in false_alerts.items()}
    return {
        "classes": classes,
        "counts": {c: int(counts[i]) for c, i in index.items()},
        "confusion": confusion,
        "recall": recall,
        "false_alerts": false_alerts,
        "monitored_hours": hours,
        "false_alerts_per_hour": per_hour,
    }


def group_bootstrap(observed, predicted, durations, groups, alert, rounds, seed=0):
    """95% intervals for the alert label's recall and false alerts per hour.

    Resamples whole recording groups with replacement, so clips from one
    recording never count as independent evidence.
    """
    observed, predicted, groups = map(np.asarray, (observed, predicted, groups))
    rng = np.random.default_rng(seed)
    names = np.unique(groups)
    members = [np.flatnonzero(groups == g) for g in names]
    recalls, rates = [], []
    for _ in range(rounds):
        pick = np.concatenate([members[k] for k in rng.integers(len(names), size=len(names))])
        positive = observed[pick] == alert
        if positive.any():
            recalls.append(np.mean(predicted[pick][positive] == alert))
        if durations is not None:
            hours = durations[pick].sum() / 3600
            if hours > 0:
                rates.append(np.count_nonzero((predicted[pick] == alert) & ~positive) / hours)
    interval = lambda v: tuple(np.percentile(v, [2.5, 97.5])) if v else None
    return interval(recalls), interval(rates)


def format_report(result, n_groups):
    classes = result["classes"]
    lines = [f"Clips: {sum(result['counts'].values())} in {n_groups} held-out groups", ""]
    lines.append("Class counts (observed)")
    for c in classes:
        lines.append(f"  {c}: {result['counts'][c]}")
    lines.append("")
    lines.append("Confusion matrix (rows observed, columns predicted)")
    width = max(len(c) for c in classes + ["observed"])
    cell = max(max(len(c) for c in classes), 5)
    lines.append("  " + "observed".ljust(width) + "  " + "  ".join(c.rjust(cell) for c in classes))
    for i, c in enumerate(classes):
        cells = "  ".join(str(v).rjust(cell) for v in result["confusion"][i])
        lines.append("  " + c.ljust(width) + "  " + cells)
    lines.append("")
    lines.append("Per-class recall")
    for c in classes:
        r = result["recall"][c]
        total = result["counts"][c]
        hit = result["confusion"][classes.index(c), classes.index(c)]
        lines.append(f"  {c}: " + ("n/a" if r is None else f"{r:.3f} ({hit}/{total})"))
    known = [r for r in result["recall"].values() if r is not None]
    if len(known) > 1:
        lines.append(f"  balanced: {np.mean(known):.3f}")
    lines.append("")
    if result["false_alerts_per_hour"] is None:
        lines.append("False alerts per monitored hour: n/a (CSV has no duration_s column; "
                     "re-run monitor.py to add it)")
        for c in classes:
            lines.append(f"  {c}: {result['false_alerts'][c]} false alerts")
    else:
        lines.append(f"False alerts per monitored hour ({result['monitored_hours']:.3f} h monitored)")
        for c in classes:
            lines.append(f"  {c}: {result['false_alerts_per_hour'][c]:.2f} "
                         f"({result['false_alerts'][c]} false alerts)")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("csv", nargs="+", help="Feature CSV files written by monitor.py")
    parser.add_argument("--predictions", metavar="FILE",
                        help="Also write per-clip held-out predictions to this CSV file")
    parser.add_argument("--features", default="basic",
                        help="'basic' (the original three, default), 'all' (every feature column, "
                             "e.g. from monitor.py --extended) or a comma-separated list")
    parser.add_argument("--model", choices=("centroid", "logistic"), default="centroid")
    parser.add_argument("--alert", help="Label that raises an alert; needed for --model logistic "
                                        "and for bootstrap intervals")
    parser.add_argument("--bootstrap", type=int, default=1000,
                        help="Group bootstrap rounds for the alert label (0 to skip)")
    args = parser.parse_args(argv)
    try:
        rows = load_rows(args.csv)
        features, x, y, groups, durations = prepare(rows, args.features)
        if args.alert is not None and args.alert not in set(y):
            raise InputError(f"Alert label {args.alert!r} is not among the labels {sorted(set(y))}")
        thresholds = []
        if args.model == "logistic":
            if args.alert is None:
                raise InputError("--model logistic needs --alert LABEL")
            predicted, thresholds = cross_validate_logistic(x, y, groups, args.alert)
        else:
            predicted = cross_validate(x, y, groups)
    except (InputError, OSError) as error:
        raise SystemExit(f"error: {error}") from None
    if args.predictions:
        with open(args.predictions, "w", newline="", encoding="utf-8") as stream:
            out = csv.writer(stream, lineterminator="\n")
            out.writerow(["held_out_group", "sha256", "observed", "predicted"])
            for row, observed, guess in zip(rows, y, predicted):
                out.writerow([row["group"], row["sha256"], observed, guess])
    if args.features not in (None, "", "basic") or args.model != "centroid":
        sys.stdout.write(f"Features: {', '.join(features)}\nModel: {args.model}"
                         + (f", alert threshold {min(thresholds):.2f}-{max(thresholds):.2f} "
                            "(tuned without the held-out group)" if thresholds else "") + "\n")
    sys.stdout.write(format_report(metrics(list(y), list(predicted), durations),
                                   len(np.unique(groups))))
    if args.alert is not None and args.bootstrap:
        recall, rate = group_bootstrap(y, predicted, durations, groups, args.alert, args.bootstrap)
        sys.stdout.write(f"\n95% group-bootstrap intervals for {args.alert} ({args.bootstrap} rounds)\n")
        if recall is not None:
            sys.stdout.write(f"  recall {recall[0]:.3f}-{recall[1]:.3f}\n")
        if rate is not None:
            sys.stdout.write(f"  false alerts per hour {rate[0]:.0f}-{rate[1]:.0f}\n")


if __name__ == "__main__":
    main()
