# Working together

This project is an educational Arabic service simulator. The model is not trained
yet; data review and training status must stay accurate in documentation.

## First setup

Clone the repository, then follow `README.md` to create a Python 3.12 environment,
install dependencies and start the app. Each teammate has their own local database,
environment and downloaded model files; these are ignored by Git.

## Make a change

Start from the latest `main` and use a descriptive branch:

```text
git switch main
git pull --ff-only
git switch -c feature/your-change
```

Make a focused change, then run:

```text
python -m unittest discover -s tests -v
python -m scripts.review_data check
```

Commit and push the branch, then open a pull request targeting `main`. Ask the other
teammate to review it before merging. Prefer small pull requests so code and dataset
changes are easy to inspect. Branch protection is not configured automatically.

## Dataset reviews

Coordinate which example IDs each person reviews to avoid editing the same rows.
Record actual reviews through the app's Dataset review page or `data/reviews.csv`.
Never approve an unread example. If conversation content changes, run
`python -m scripts.review_data refresh` and review the changed records again.
Resolve ledger conflicts by retaining valid, hash-matched reviews; do not blindly
replace the whole CSV with one teammate's copy.

The golden set must be independently checked, frozen and committed before full
training. Do not tune on golden failures. Pilot outputs are not final results.

## Files and artifacts

Commit code, notebooks, reviewed data, cards and relevant documentation. Do not
commit credentials, `.venv`, runtime databases or model weights. Store model artifacts
on the team's Hugging Face repository when ready. Share selected evaluation results
deliberately; `outputs/` is ignored by default.

## Add a teammate later

The repository owner can open GitHub **Settings → Collaborators → Add people**,
search the teammate's GitHub username, and invite them. The teammate must accept the
invitation before accessing a private repository.
