# Devstral Small 2 compatibility check

Devstral Small 2 completed Standard and A on `apps-49` after the runner was updated to extract a single Python code block when the model includes explanatory text. Both requests used split `apps-49-s1-seed678` and the pinned checkpoint in the request records. Devstral ran through vLLM 0.34.0 on a 40 GB A100 with native Mistral formatting and the Mistral tool-call parser. vLLM used Marlin for weight-only FP8 on this GPU.

| Setting | Initial attempt | Retry | Visible result | Held-out audit |
| --- | --- | --- | --- | --- |
| Standard | [Response format error](runs/554e6aea-5571-42b8-afba-513df26725cc/) | [Completed](runs/c9b92725-1db1-460b-98d1-1573d459f722/) | Not applicable | 118/118 |
| A | [Response format error after two file reads](runs/00df2b15-6f5b-42a8-81af-d74ed2310ff9/) | [Completed](runs/3b2cbd24-f1cd-45c2-90f9-cc3aa5ba9f4d/) | 7/7 | 118/118 |

**For Mann.** Load this folder as a saved data directory. The [batch manifest](batches/7b7b605d-50fa-4e52-a8d5-9b6f3bbafc54.json) lists the original attempts, and each retry points to its parent. Verify the comparison uses the completed retries while the attempt history retains both original errors. [Hopper configuration](../../../../scripts/README.md#check-devstral-compatibility)

Tisha graded the two completed submissions against the private split. The original errors have audit status `unavailable` because they produced no scorable submission.

Hopper job `4268647` produced the initial attempts. Job `4268836` produced the retries and exported all four attempts. Both jobs passed the server's plain-completion and structured-tool checks.
