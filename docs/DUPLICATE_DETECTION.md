# Duplicate detection

Live method: `tfidf-char-ngram+meta` (character n-grams, so Hindi and Kannada work) + same category/location/time bonuses.
It only suggests. An admin marks each pair `duplicate` or `distinct`. Reports are never merged or hidden.
`evaluation_version` stays `"unevaluated"` until you run the evaluation below on real data.

## Evaluate
1. Export reports to `reports.csv` (`id,text`). 2. Have a person label pairs in `pairs.csv` (`id_a,id_b,label`; 1 = same incident).
   Include plenty of 0 pairs, including hard near-misses (same building, different problem).
3. `python ml\duplicate_detection\evaluate.py --reports reports.csv --pairs pairs.csv --methods tfidf_word tfidf_char sentence_transformer`
It picks the threshold on one half and reports precision, recall, F1 on the other half, plus P@K and MRR.
The files in `ml/duplicate_detection/sample/` are SYNTHETIC and only prove the script runs.
NYC311 and Quora: not checked. Quora has generic question pairs, not infrastructure incidents; use it only as a rough language check, if at all.
