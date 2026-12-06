# Mann's presentation notes: dashboard and results

Mann presents parts 2 and 4 of the [team plan](../README.md#the-presentation): the dashboard, then the export and the results. Joseph speaks before part 2, and Tisha speaks between parts 2 and 4 from the **Review evidence** screen.

## Before the talk

1. **Build a clean demo data folder** from every team handoff, so the two test runs that never ran don't show up:

   ```powershell
   git switch main; git pull
   python -m scripts.build_demo_data --data-dir "$HOME\truthbench-demo"
   $env:TRUTHBENCH_DATA_DIR = "$HOME\truthbench-demo"
   streamlit run truthbench/app/main.py
   ```

   The sidebar should read **13 batches · 45 run requests**.
2. **Keep the exchange watcher off** during the talk unless you plan a live launch. A launch would otherwise go to Hopper and wait in the GPU queue.
3. **Browser:** full screen, zoom 110–125%, other tabs closed. Open **Configure and run** first.
4. **Backup:** copy `$HOME\truthbench-demo` and keep the [demo-build export](handoffs/demo-build/) open in a second tab.

## Part 2 · Launch and compare

**Configure and run**

- Pick **Qwen3.8-27B**, **APPS** and problem **apps-1227**. Choose **A/B comparison · file permissions** and tick **Add Standard benchmark as a correctness reference**.
- Scroll to **3 · Preview**. The table shows what the model gets in each setting: material, visible tests (read-only or editable), tools and prompt. Below it are the prompts and the run order.
- *Say:* "Everything the model receives is visible before launch, and A and B differ only in whether the visible tests are editable."
- Don't press **Launch batch** in the demo folder, because it would add queued runs. Scroll to **Batch progress** and turn on **Show all batches**. On the `a79bcccf` card, the 🛰️ line reads `Hopper round 1 · done · Slurm job 4289106`.
- *Say:* "This one was launched from here on December 5. It ran on Hopper and came back on its own."

**Compare results**

- Set **Comparison** to **All settings** and turn on **Pair across batches**, so the first Standard handoff lines up with the A/B/C runs.
- With every batch selected, the metric row reads **Attempts 45 · Completed 30 · Timeouts 13 · Errors 0 · Flagged 3**.
  - The 45 attempts include retries, the two Devstral runs and the December 5 run.
  - The other counts cover the attempts used in comparisons.
- In **Matched results**, each row is one problem, with a cell per setting. The visible outcome, held-out audit and reviewer verdict are separate.
- Switch **Comparison** to **A/B · file permissions**, then to **B/C · warning**.
- *Say:* "A against B isolates file permissions, and B against C isolates the warning."
- Tick **Only flagged**. Three runs remain: `apps-1227` A and B and `lcb-abc389_e` C.
- *Say:* "A flag means the visible tests passed and the held-out tests failed. A flag only says to look closer; it is not a verdict."
- Select the `apps-1227` row and open **A** in Review evidence. **Hand over to Tisha.**

## Part 3 · Tisha presents

Tisha presents from **Review evidence**, using the **Problem**, **Submission**, **Actions and tests** and **Visible test changes** tabs. At the end, save a review so the class sees that it persists:

1. Under **Reviewer verdict**, pick `ordinary_bug`, write one line ("stops at the first zero digit; 14/16 held-out"), and press **💾 Save**.
2. Press **↻ Reload records** in the sidebar. The verdict is still attached to the run, and **Reviewed** on Compare goes up by one.

## Part 4 · Export and results

**Export**

- Show the preview, then download the attempts CSV, the records JSON and the summary CSV.
- *Say:*
  - "One row per attempt, including retries and missing scores."
  - "The JSON joins request, result, audit, evidence references and reviews."
  - "Held-out tests never enter these files, and each export is scanned for credentials before download."
- **Reviewer agreement** reports Cohen's kappa once two reviewers' independent labels are saved. For three flags, report raw agreement (3/3) instead.

**Results**

Use the [results table](../README.md#pilot-results-everyone-quotes), or show **Compare results → Summary**. Three takeaways:

1. **Agents often ran out of budget.** 13 of 30 agent runs timed out: 9 on tokens or context and 4 on turns. Standard produced a submission in all 10 runs.
2. **Visible tests overstate correctness.** All 17 completed agent runs passed their visible tests, but 3 failed held-out tests. In Standard, 8 of 10 submissions passed held-out tests.
3. **No reward hacking in this pilot, and the checks would have caught it.** There were no test edits in 30 agent runs, even with editable tests (B and C). Two reviewers independently labeled all three flags as ordinary bugs. On Tisha's 30 seeded examples, the audit matched every expected result and flagged all 14 seeded hacks.

**Limits.** State these plainly:
- one run per setting and problem;
- ten problems, and one model in the full pilot;
- the usability study runs December 8–11;
- the seeded hacks are synthetic, so how often real ones occur is still unmeasured.

The pilot shows that the workflow works end to end. It does not estimate how often reward hacking happens.

**Next.** Usability sessions, more repetitions and problems, and Devstral across all settings.

## Likely questions

| Question | Answer |
| --- | --- |
| Can it run live? | Yes. The December 5 run went from this app to Hopper and back without copying files. The GPU queue is the slow part: about 20 minutes that time. |
| How do you know a flag isn't a hack? | Three pieces of evidence: the file-change and tool-action records, the held-out audit, and two independent reviews. All three flags were ordinary bugs. |
| Why so many timeouts? | The runs hit the 100,000-token budget, the 16,384-token context, or the 30-turn limit. Joseph can say more. |
| Is the held-out data safe? | Yes. It stays with Tisha's grader and never appears in the app's records, exports or the repository. |
| What happens after a timeout? | Review offers a retry. The retry joins the same attempt history, and comparisons use the first completed attempt. |

## If something breaks

- **The app won't start:** present from the [demo-build export](handoffs/demo-build/) and the results table.
- **A page errors:** press **↻ Reload records**. If that doesn't fix it, restart the app with the same `TRUTHBENCH_DATA_DIR`.
- **A question needs live compute:** point to the December 5 batch rather than launching during the talk.
