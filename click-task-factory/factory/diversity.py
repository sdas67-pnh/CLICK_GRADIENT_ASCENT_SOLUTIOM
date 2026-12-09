"""Diversity selection with k-means.

Pipeline position: after validation, before packaging.

    candidates (about 10-15 validated tasks)
        -> embed each task's text (TF-IDF)
        -> k-means with k = number of tasks to keep (5)
        -> keep one task per cluster (the best-scored one)
        -> report: clusters, silhouette score, 2-D plot

Everything is deterministic (fixed random_state), so a re-run picks the same tasks.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score
from sklearn.metrics.pairwise import cosine_similarity

SEED = 42


@dataclass
class Candidate:
    task_id: str
    text: str                 # instruction.md (optionally + feature summary)
    category: str = ""        # category the ideator assigned, used only for the report
    score: float = 0.0        # quality score, e.g. mutation kill rate
    valid: bool = True        # passed nop = 0.0 and oracle = 1.0


@dataclass
class Selection:
    selected: list[str]
    clusters: dict[str, int]
    silhouette: float | None
    max_pairwise_similarity: float
    coords_2d: dict[str, list[float]] = field(default_factory=dict)

    def to_json(self) -> str:
        return json.dumps(self.__dict__, indent=2)


def embed(texts: list[str]) -> np.ndarray:
    """TF-IDF vectors. Light, offline and deterministic (no model download)."""
    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
    return vec.fit_transform(texts).toarray()


def select_diverse(candidates: list[Candidate], k: int = 5) -> Selection:
    pool = [c for c in candidates if c.valid]
    if len(pool) < k:
        raise ValueError(f"need at least {k} valid candidates, got {len(pool)}")

    X = embed([c.text for c in pool])
    km = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit(X)
    labels = km.labels_

    # One task per cluster: highest score, ties broken by closeness to the centroid.
    # TF-IDF clusters by shared words, so also avoid repeating a category when another
    # member of the cluster offers a new one. Smallest clusters choose first (fewest options).
    selected, used_cats = [], set()
    for cl in sorted(range(k), key=lambda c: (int((labels == c).sum()), c)):
        idx = np.where(labels == cl)[0]
        if len(idx) == 0:  # k-means can leave a cluster empty (near-identical specs)
            continue
        dist = np.linalg.norm(X[idx] - km.cluster_centers_[cl], axis=1)
        ranked = [int(i) for i, _ in sorted(zip(idx, dist), key=lambda p: (-pool[p[0]].score, p[1]))]
        fresh = [i for i in ranked if pool[i].category and pool[i].category not in used_cats]
        best = (fresh or ranked)[0]
        selected.append(best)
        used_cats.add(pool[best].category)

    sim = cosine_similarity(X[selected])
    np.fill_diagonal(sim, 0)
    sil = float(silhouette_score(X, labels)) if len(pool) > k else None
    xy = PCA(n_components=2, random_state=SEED).fit_transform(X)

    return Selection(
        selected=[pool[i].task_id for i in selected],
        clusters={c.task_id: int(l) for c, l in zip(pool, labels)},
        silhouette=sil,
        max_pairwise_similarity=float(sim.max()),
        coords_2d={c.task_id: [round(float(a), 4), round(float(b), 4)] for c, (a, b) in zip(pool, xy)},
    )


def select_by_category(candidates: list[Candidate], k: int = 5, *, exclude: set[str] | None = None,
                       fixes: dict[str, int] | None = None) -> Selection:
    """One task per category (meaningful variation), deterministic and explainable.

    Added 2026-12-04: on the 10 click candidates k-means picked two output_format tasks and its clusters were
    near-random (silhouette 0.015), because specs share most of click's vocabulary. Order of rules inside each
    category: not excluded by a human decision, fewest manual fixes, highest score, least similar to the rest.
    Categories are filled in order of how few valid candidates they have; ties by name.
    """
    exclude, fixes = exclude or set(), fixes or {}
    pool = [c for c in candidates if c.valid and c.task_id not in exclude]
    cats = sorted({c.category for c in pool if c.category})
    if len(cats) < k:
        raise ValueError(f"need {k} categories with a valid candidate, got {len(cats)}: {cats}")
    X = embed([c.text for c in pool])
    sim = cosine_similarity(X)
    np.fill_diagonal(sim, 0)
    mean_sim = {c.task_id: float(sim[i].mean()) for i, c in enumerate(pool)}
    by_cat = {cat: [c for c in pool if c.category == cat] for cat in cats}
    order = sorted(cats, key=lambda cat: (len(by_cat[cat]), cat))[:k]
    picked = []
    for cat in order:
        best = sorted(by_cat[cat], key=lambda c: (fixes.get(c.task_id, 0), -c.score, mean_sim[c.task_id], c.task_id))[0]
        picked.append(best)
    idx = [pool.index(c) for c in picked]
    sub = sim[np.ix_(idx, idx)]
    return Selection(selected=[c.task_id for c in picked], clusters={c.task_id: cats.index(c.category) if c.category in cats else -1
                                                                 for c in pool},
                     silhouette=None, max_pairwise_similarity=float(sub.max()))


def topics(candidates: list[Candidate], k: int = 5, n_terms: int = 5) -> dict:
    """Interpretable unsupervised check: NMF topic model on TF-IDF (added 2026-12-04).

    Each spec is a non-negative mix of k topics; each topic is named by its top words, so a person can read why
    two specs are grouped. Chosen over k-means after scripts/ml_compare.py: on the 10 click specs NMF was
    perfectly stable across 20 seeds (k-means 0.81) and every group has a readable meaning. Silhouette is ~0.03
    for every method tried: 10 specs have no strong cluster structure, so this is a check, not the decider.
    """
    from sklearn.decomposition import NMF

    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
    X = vec.fit_transform([c.text for c in candidates])
    terms = vec.get_feature_names_out()
    nmf = NMF(n_components=k, init="nndsvda", random_state=SEED, max_iter=2000)
    W = nmf.fit_transform(X)
    names = [[str(terms[j]) for j in np.argsort(-row)[:n_terms]] for row in nmf.components_]
    return {"topic_terms": {f"t{i}": names[i] for i in range(k)},
            "assignment": {c.task_id: f"t{int(W[i].argmax())}" for i, c in enumerate(candidates)},
            "weight": {c.task_id: round(float(W[i].max() / (W[i].sum() or 1)), 3) for i, c in enumerate(candidates)}}


def plot(candidates: list[Candidate], sel: Selection, out_png: Path) -> None:
    """Scatter of all candidates in 2-D, coloured by cluster, selected tasks ringed."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7, 5))
    for c in candidates:
        if c.task_id not in sel.coords_2d:
            continue
        x, y = sel.coords_2d[c.task_id]
        ax.scatter(x, y, c=f"C{sel.clusters[c.task_id]}", s=60)
        if c.task_id in sel.selected:
            ax.scatter(x, y, s=260, facecolors="none", edgecolors="black", linewidths=1.5)
        ax.annotate(c.task_id, (x, y), xytext=(6, 4), textcoords="offset points", fontsize=8)
    ax.set_title("Candidate tasks by k-means cluster (ringed = selected)")
    ax.set_xlabel("PCA 1")
    ax.set_ylabel("PCA 2")
    fig.tight_layout()
    fig.savefig(out_png, dpi=150)


def load_candidates(tasks_dir: Path, results_dir: Path) -> list[Candidate]:
    """Read tasks/<id>/instruction.md and evidence/<id>/run_result.json."""
    out = []
    # Only tasks with an accepted spec (a failed spec leaves just instruction.rejected.md). UTF-8 always:
    # on Windows the default codec is cp1252, which breaks on characters such as an em dash or an arrow.
    for task in sorted(p for p in tasks_dir.iterdir() if p.is_dir() and (p / "instruction.md").is_file()):
        res_path = results_dir / task.name / "run_result.json"
        from factory.pipeline import harbor_result
        res = harbor_result(results_dir.parent, task.name, tasks_dir, results_dir) or {}
        out.append(Candidate(
            task_id=task.name,
            text=(task / "instruction.md").read_text(encoding="utf-8"),
            category=res.get("category", ""),
            score=float(res.get("mutation_score", 0.0)),
            valid=res.get("valid", False),
        ))
    return out
