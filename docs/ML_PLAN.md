# ML and NLP Plan

The ML layer exists to improve **classification**, **topic discovery** and
**entity resolution**. It must not invent funding amounts or hide uncertainty.

## 1. Data for learning

| Task | Data | Labels |
|---|---|---|
| Relevance classification | Project title, abstract/description, keywords | Human-labelled sample |
| Category classification | Same, plus 24-category taxonomy | Human-labelled sample |
| Topic discovery | Titles and abstracts | Unsupervised, validated by humans |
| Entity resolution | Project titles, grant IDs, names, institutions, ORCID | Labelled duplicate pairs |

Start with 300–500 stratified projects. Store labels in `data/labels/` as CSV
with `project_id`, `relevant`, `main_category`, `secondary_categories`,
`annotator`, `notes`, `label_version`. Do not edit source records.

## 2. Classification

### Baselines

1. Current exact-keyword classifier (`processing/classification.py`).
2. TF-IDF + logistic regression / linear SVM.
3. Sentence embeddings + logistic regression.

### Candidate models

- Bilingual sentence encoder (`paraphrase-multilingual-MiniLM-L12-v2` or
  `all-MiniLM-L6-v2` for English-only comparison).
- Fine-tuned XLM-R or DeBERTa-v3 if the labelled set is large enough.
- Calibrate probabilities (Platt/isotonic) before routing to human review.

### Metrics

- Macro and micro F1, per-category precision/recall.
- Calibration error (ECE) and confidence coverage.
- Review-budget curves: precision at 10/20/30% human review.

### Human-in-the-loop

- Route low-confidence or ambiguous projects to `review_queue`.
- Use active learning: prioritise uncertain and diverse examples.
- Keep the keyword classifier as a deterministic fallback and audit baseline.

## 3. Topic discovery

- BERTopic with multilingual embeddings, or NMF/LDA as a transparent baseline.
- Run per funder and per five-year period.
- Validate topics against the taxonomy and with domain reviewers.
- Report representative titles; never synthesise project names.

## 4. Entity resolution

- Features: title similarity, grant identifier match, year distance, institution
  overlap, researcher/ORCID overlap, embedding cosine similarity.
- Models: gradient-boosted classifier or a small siamese network.
- Keep the policy thresholds: auto-merge ≥95, review 80–94, no merge <80.
- Evaluate on a labelled pair set with precision/recall and a confusion matrix.

## 5. Amounts and disclosure (optional, careful)

- Do **not** impute undisclosed amounts into headline totals.
- Model `P(amount disclosed)` and report it as a data-quality signal.
- If amount ranges are modelled, label them explicitly as estimates and keep
  them out of Level A totals.

## 6. Reproducibility and ethics

- Pin dependencies in `requirements-ml.txt`.
- Store model cards in `docs/MODEL_CARD.md`.
- Record random seeds, data snapshot hash and training date.
- Discuss limitations: label bias, language bias, funder coverage, small samples.
- No personal data beyond public researcher profiles; no contact scraping.

## 7. Deliverables

```
models/
  train_classifier.py
  evaluate_classifier.py
  train_dedup.py
  topic_model.py
data/labels/
  relevance_v1.csv
  categories_v1.csv
  pairs_v1.csv
docs/MODEL_CARD.md
reports/ML_EVALUATION.md
```

## 8. Milestones

- [ ] Annotation guide and 100 pilot labels.
- [ ] 300–500 labelled projects with agreement statistics.
- [ ] Keyword vs TF-IDF vs embedding comparison.
- [ ] First calibrated classifier and review routing.
- [ ] Topic model report.
- [ ] Dedup pair model evaluation.
- [ ] Model card and reproducibility check.
