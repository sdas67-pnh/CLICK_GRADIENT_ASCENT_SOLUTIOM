"""Compare unsupervised methods for grouping the candidate specs (free, offline, scikit-learn only).

Question: is k-means the right tool for choosing 5 varied tasks, and can a person understand its groups?
Representations: TF-IDF of the whole spec (current) vs TF-IDF of the Behaviour section with words that appear in
more than half the specs removed (click's shared vocabulary).
Methods: k-means, agglomerative (cosine, average link), spectral (cosine affinity), HDBSCAN (finds its own number
of groups), NMF topics (each spec = mix of named topics).
Scores: silhouette (cosine; -1..1, > 0.25 means real structure), ARI vs the human categories (1 = same grouping,
0 = chance), stability (mean ARI over 20 seeds / leave-one-out), and top words per group (interpretability).

Usage: python scripts/ml_compare.py <root>   -> evidence/ml_compare.json and evidence/ml_compare.md
"""
import json
import re
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
from sklearn.cluster import HDBSCAN, AgglomerativeClustering, KMeans, SpectralClustering
from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.metrics.pairwise import cosine_similarity

K = 5


def behaviour(text: str) -> str:
    m = re.search(r"^#+\s*Behaviou?r.*?$(.*?)(?=^#+\s|\Z)", text, re.M | re.S | re.I)
    return m.group(1) if m else text


def vectorize(texts, focused):
    if focused:
        vec = TfidfVectorizer(stop_words="english", sublinear_tf=True, max_df=0.5, token_pattern=r"(?u)\b[a-zA-Z_]{3,}\b")
    else:
        vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
    X = vec.fit_transform(texts)
    return X.toarray(), np.array(vec.get_feature_names_out())


def top_terms(X, terms, idx, n=5):
    w = X[idx].mean(axis=0)
    return [str(t) for t in terms[np.argsort(-w)[:n]] if w[np.argsort(-w)[0]] > 0]


def cluster(method, X, seed=42):
    S = np.clip(cosine_similarity(X), 0, None)
    if method == "kmeans":
        return KMeans(K, n_init=10, random_state=seed).fit_predict(X)
    if method == "agglomerative":
        return AgglomerativeClustering(K, metric="cosine", linkage="average").fit_predict(X)
    if method == "spectral":
        return SpectralClustering(K, affinity="precomputed", random_state=seed, assign_labels="discretize").fit_predict(S)
    if method == "hdbscan":
        return HDBSCAN(min_cluster_size=2, metric="cosine", algorithm="brute").fit_predict(X)
    if method == "nmf":
        W = NMF(K, init="nndsvda", random_state=seed, max_iter=2000).fit_transform(X)
        return W.argmax(axis=1)
    raise ValueError(method)


def stability(method, X):
    """Mean pairwise ARI: across 20 seeds for seeded methods, leave-one-out for deterministic ones."""
    if method in ("kmeans", "spectral", "nmf"):
        runs = [cluster(method, X, s) for s in range(20)]
        return float(np.mean([adjusted_rand_score(a, b) for a, b in combinations(runs, 2)]))
    full = cluster(method, X)
    scores = []
    for drop in range(len(X)):
        keep = [i for i in range(len(X)) if i != drop]
        scores.append(adjusted_rand_score(full[keep], cluster(method, X[keep])))
    return float(np.mean(scores))


def main():
    root = Path(sys.argv[1])
    ids = sorted(p.name for p in (root / "candidates").iterdir() if (p / "feature.json").is_file())
    texts = [(root / "candidates" / t / "instruction.md").read_text(encoding="utf-8") for t in ids]
    cats = [json.loads((root / "candidates" / t / "feature.json").read_text(encoding="utf-8"))["category"] for t in ids]
    short = [t.replace("click-", "") for t in ids]
    out = {"candidates": dict(zip(short, cats)), "results": []}
    for rep, focused in (("tfidf_full_spec", False), ("tfidf_behaviour_focused", True)):
        X, terms = vectorize([behaviour(t) if focused else t for t in texts], focused)
        for method in ("kmeans", "agglomerative", "spectral", "hdbscan", "nmf"):
            lab = cluster(method, X)
            n_groups = len(set(lab) - {-1})
            sil = float(silhouette_score(X, lab, metric="cosine")) if 1 < len(set(lab)) < len(ids) else None
            groups = {}
            for g in sorted(set(lab)):
                idx = np.where(lab == g)[0]
                groups["noise" if g == -1 else f"g{g}"] = {"members": [short[i] for i in idx],
                                                          "categories": sorted({cats[i] for i in idx}),
                                                          "top_terms": top_terms(X, terms, idx)}
            out["results"].append({"representation": rep, "method": method, "groups_found": n_groups,
                                   "silhouette_cosine": None if sil is None else round(sil, 3),
                                   "ari_vs_categories": round(float(adjusted_rand_score(cats, lab)), 3),
                                   "stability_ari": round(stability(method, X), 3), "groups": groups})
    (root / "evidence" / "ml_compare.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8", newline="\n")
    L = ["| Representation | Method | Groups | Silhouette | ARI vs categories | Stability |", "|---|---|---|---|---|---|"]
    for r in out["results"]:
        L.append(f"| {r['representation']} | {r['method']} | {r['groups_found']} | {r['silhouette_cosine']} | "
                 f"{r['ari_vs_categories']} | {r['stability_ari']} |")
    print("\n".join(L))
    (root / "evidence" / "ml_compare.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
