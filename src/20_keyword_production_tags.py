"""Step 20 (Act II check): how much of the rise in keyword similarity is production tags?

TMDB keywords mix two kinds of tags: what happens in a film ("dystopia", "spy",
"father daughter relationship") and how or from what it was produced ("sequel",
"based on comic", "duringcreditsstinger"). Only the first kind is about the
story. This script recomputes the mean keyword (Jaccard) similarity per decade,
as in step 15, with and without the production tags defined below, for all films
and without franchise films.

Production tags = every tag that starts with "based on", contains "stinger",
or is in PRODUCTION below.

Output: results/keyword_production_tags.tsv
Run from project/:  python3 src/20_keyword_production_tags.py
"""
import os
import numpy as np, pandas as pd, scipy.sparse as sp

PRODUCTION = {"sequel", "prequel", "remake", "reboot", "spin off", "live action remake",
              "3d animation", "woman director", "marvel cinematic universe (mcu)",
              "dc extended universe (dceu)", "shared universe"}


def is_production(tag):
    return tag.startswith("based on") or "stinger" in tag or tag in PRODUCTION


def mean_jaccard(tag_sets):
    """Mean Jaccard similarity over all pairs of films (films without tags score 0)."""
    vocab = {w: j for j, w in enumerate(sorted(set().union(*tag_sets)))}
    pairs = [(i, vocab[w]) for i, ks in enumerate(tag_sets) for w in ks]
    if not pairs:
        return np.nan
    r, c = zip(*pairs)
    X = sp.csr_matrix((np.ones(len(r)), (r, c)), shape=(len(tag_sets), len(vocab)))
    inter = (X @ X.T).toarray()
    n = np.asarray(X.sum(1)).ravel()
    union = n[:, None] + n[None, :] - inter
    S = np.divide(inter, union, out=np.zeros_like(inter), where=union > 0)
    return S[np.triu_indices_from(S, 1)].mean()


films = pd.read_csv("data/processed/films.tsv", sep="\t")
tags = films.keywords.fillna("").str.lower().str.split("|").apply(lambda k: {w for w in k if w})
story = tags.apply(lambda k: {w for w in k if not is_production(w)})
franchise = films.collection.notna()

rows = []
for dec, idx in films.groupby("decade").groups.items():
    nf = [i for i in idx if not franchise[i]]
    rows.append(dict(
        decade=dec,
        share_production_tagged=tags[idx].apply(lambda k: any(map(is_production, k))).mean(),
        share_duringcreditsstinger=tags[idx].apply(lambda k: "duringcreditsstinger" in k).mean(),
        all_tags_all_films=mean_jaccard(list(tags[idx])),
        all_tags_no_franchise=mean_jaccard(list(tags[nf])),
        story_tags_all_films=mean_jaccard(list(story[idx])),
        story_tags_no_franchise=mean_jaccard(list(story[nf]))))
res = pd.DataFrame(rows).set_index("decade")
sims = [c for c in res if "tags" in c]
rel = (res[sims] / res.loc[1980, sims] - 1).add_suffix("_change_vs_1980s")
res = res.join(rel)
os.makedirs("results", exist_ok=True)
res.to_csv("results/keyword_production_tags.tsv", sep="\t")
print(f"{sum(map(is_production, set().union(*tags)))} of {len(set().union(*tags))} distinct tags are production tags")
print(res.round(4).T.to_string())
