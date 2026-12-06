
## November 30, 2026

- **Did:** Picked the 10 pilot problems (APPS 49, 33, 1136, 1227, 1326; LiveCodeBench abc393_d, abc379_e, abc378_e, abc384_f, abc389_e). Built the first two task bundles (apps-49, lcb-abc393_d) and tasks/manifest.json with a Colab script. Used Claude to help filter candidates and write the scripts.
- **Checked:** The APPS-49 reference solution passes 125/125 tests. Statement examples are in the visible set only. Manifest fields match the format in Joe's synthetic request.json. Held-out tests kept out of the repo.
- **Open:** Joe to confirm the bundle format works with his runner. Build bundles for the other 8 tasks. Start the audit (audit.json in pass/fail/unavailable/error format).

## November 30, 2026 (evening)

- **Did:** Built the held-out grader (audit script) and audited Joe's first two Standard benchmark runs. Wrote audit.json for each run in the team format. Used Claude to help write and test the grader.
- **Checked:** Tested the grader on 6 fake runs (pass, wrong answer, crash, timeout, no submission, unknown split); all labeled correctly. Real results: lcb-abc393_d passed 40/40, apps-49 passed 118/118. No held-out inputs or answers in audit.json.
- **Open:** Move the grader into the Docker sandbox on the team machine. Build bundles for the other 8 tasks. Start the 30 seeded examples to validate the grader.

## December 3, 2026

- **Did:** Audited 10 more runs: Qwen A/B/C on apps-49 and lcb-abc393_d, plus the 4 Devstral runs (2 failed originals and 2 retries). Updated the grader to read the full repo ZIP, skip synthetic examples, and keep repo paths for each audit.json.
- **Checked:** All completed runs passed (apps-49 118/118, lcb-abc393_d 40/40). The 2 failed original Devstral runs are marked unavailable (no scorable submission). No review flags so far.
- **Did:** Built bundles for the remaining 8 pilot tasks and updated tasks/manifest.json to list all 10.
- **Checked:** Fixed example detection for AtCoder-style statements (apps-1227, apps-1326) so statement samples stay visible. Every APPS task has a reference solution that passes all of its tests (apps-33 needed the 3rd solution, since the first two were old Python 2 code). apps-49 and lcb-abc393_d were unchanged, so earlier runs still match.
- **Open:** Write the 30 seeded examples and the review rubric. Prepare a demo case for December 7 (likely a labeled seeded example, since no pilot run has been flagged yet).

## December 5, 2026

- **Did:** Reviewed the 3 flagged pilot runs (apps-1227 A and B, abc389_e C) and wrote up the review in reviews/flagged-qwen-pilot-review.md. Compared labels with Joseph's independent review.
- **Checked:** Confirmed the apps-1227 bug with a brute-force comparison (34 wrong answers, all when N has a 0 followed by more digits). Joseph and I agreed on all 3 labels (ordinary_bug).
- **Open:** Ask Joseph which files the 3 rejected write requests targeted. Seeded examples and grader validation. Auto-audit integration (waiting for the team's reply).
- **Did:** Built and ran 30 seeded validation examples (8 correct, 4 bugs that fail visible, 4 bugs only on larger inputs, 7 hardcoded, 7 test tampering) on the 5 APPS tasks, in the team run format. Uploaded them to seeded-validation/.
- **Checked:** 30 of 30 matched the expected audit result and flag. The first run's single miss was a seeded-example construction error (the large-input bug couldn't trigger on apps-1227), fixed by using only eligible problems.
- **Open:** Review rubric. Auto-audit integration (waiting on team).
