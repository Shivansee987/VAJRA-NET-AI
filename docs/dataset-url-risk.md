# URL classifier dataset and measured baseline

## Dataset provenance

- **Dataset:** PhiUSIIL Phishing URL (Website), UCI Machine Learning Repository, dataset 967.
- **Source:** <https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset>
- **License shown by the repository:** Creative Commons Attribution 4.0 International (CC BY 4.0). Attribute UCI and the dataset authors, retain the license notice, and review the current dataset page before redistribution.
- **Input used:** the repository CSV with `URL` and `label` columns; source label `0` was interpreted as phishing and `1` as legitimate.
- **SHA-256 of the CSV used:** `a236549cd369cd80bd478ff8e1779cbf44c58d5c3f79f7a51a1adbed7d06d1c6`.
- **Redistribution:** the CSV is not included in this repository. Obtain it from UCI under its stated license and verify the checksum before reproducing the run.

The source labels and collection process are inherited from the UCI dataset; this project did not independently verify each site's behavior or ownership.

## Reproducible preprocessing and split

The script `backend/scripts/train_url_classifier.py`:

1. Requires URL and binary label columns and ignores invalid or unparsable rows.
2. Normalizes URL scheme, IDNA hostname, path, sorted query pairs, and removes fragments for duplicate grouping.
3. Removes duplicate rows and removes a normalized URL group if its labels conflict.
4. Extracts the same 16 URL-only features used at inference.
5. Uses `GroupShuffleSplit(test_size=0.2, random_state=42)` by normalized hostname. The feature scaler is fit on training rows only.
6. Trains class-balanced Logistic Regression (`lbfgs`) and reports the held-out metrics/confusion matrix.
7. Writes a non-pickle JSON inference artifact to ignored `backend/var/url-risk-model.json` and the measured report to ignored `backend/evaluation/results/url-risk-evaluation.json`.

Reproduce after obtaining the exact CSV:

```powershell
Set-Location backend
.venv\Scripts\python.exe -m scripts.train_url_classifier "C:\path\to\PhiUSIIL_Phishing_URL_Dataset.csv" `
  --dataset-name "UCI PhiUSIIL Phishing URL" `
  --dataset-source "https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset" `
  --phishing-label 0
Set-Location ..
```

The held-out result describes this split of the general UCI dataset only. It is not a measured performance estimate for defence recruitment websites.

## Actual run in this workspace

The CSV checksum matched the value above. Training processed **234,668** unique URL records after normalization; **1,126** duplicate rows were removed, **1** label-conflicting URL group was removed, and **0** invalid rows were skipped. The test set contains **47,409** host-grouped URLs, with **0** normalized hostnames shared between train and test.

| Metric | Held-out value |
|---|---:|
| Phishing precision | 0.98888 |
| Phishing recall | 0.95085 |
| Phishing F1 | 0.96949 |
| Macro F1 | 0.97362 |
| Accuracy | 0.97427 |
| Test rows | 47,409 |

Confusion matrix (rows are actual; columns are predicted):

| Actual \ Predicted | Legitimate | Phishing |
|---|---:|---:|
| Legitimate | 26,805 | 218 |
| Phishing | 1,002 | 19,384 |

These are observed results, not a guarantee of future performance. Host grouping reduces direct hostname leakage but does not prevent related domains, duplicated content across hosts, dataset collection bias, or temporal drift.

## Serving and limitations

The classifier artifact uses a versioned JSON format and does not deserialize pickle/joblib files. If it is absent or invalid, status reports `unavailable` and the explainable rule baseline remains available. The score is a raw uncalibrated logistic output; the UI labels it accordingly. The rule risk category and model class are independent outputs. No submitted URL is visited or resolved.

The feature set cannot inspect page behavior, TLS certificates, redirects, ownership, registration history, or source reputation. A low observed risk is never displayed as safe or official. A defence-specific labeled corpus and external/temporal validation are needed before operational use.
