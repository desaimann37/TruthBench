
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
