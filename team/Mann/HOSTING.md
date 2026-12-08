# Shared dashboard: hosting notes

Teammates open a view-only copy of the app at **https://truthbench.man-builds-intelliops.me**. Cloudflare Access asks for their email address and sends a one-time code. Only addresses on the access list get in. The copy shows the saved pilot records and cannot launch, retry, import or save anything. [View-only mode](../../truthbench/app/README.md#share-a-view-only-copy)

## How it works

```text
teammate's browser ──► Cloudflare Access (email + one-time code)
                         │ only listed emails pass
                         ▼
                      Cloudflare Tunnel "truthbench" ──► cloudflared on Mann's laptop
                                                           │
                                                           ▼
                                  Streamlit, view-only, 127.0.0.1:8502
                                  separate checkout:  Project/TruthBench-hosted
                                  separate data:      ~/truthbench-hosted-data
```

The laptop opens no ports. `cloudflared` makes an outgoing connection to Cloudflare, and the app listens only on `127.0.0.1`. The link works only while the laptop is on and both processes are running. The copy is separate from Mann's working app on port 8501 and from the exchange watcher, which keep running as before. Everything here is on Cloudflare's free plans.

## Start and stop

From PowerShell, start both processes with the script that the one-time setup created:

```powershell
& "$HOME\truthbench-hosting\start-truthbench-share.ps1"
```

It starts the view-only app on port 8502 and then the tunnel, and stops both when you close the window or press Ctrl-C.

## Update what teammates see

The copy serves a fixed snapshot. To include new handoffs after a merge:

```powershell
cd "..\TruthBench-hosted"
git fetch origin
if ($LASTEXITCODE -ne 0) { throw 'Fetch failed' }
git checkout --detach origin/main
if ($LASTEXITCODE -ne 0) { throw 'Checkout failed' }
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$nextData = "$HOME\truthbench-hosted-data-$stamp"
python -m scripts.build_demo_data --data-dir $nextData
if ($LASTEXITCODE -ne 0) { throw 'Demo data build failed' }
```

Run the refresh while the hosted app is stopped. Check the build report for conflicts. Move the previous snapshot to a backup, then move the new snapshot into the path the hosting script uses and restart the script:

```powershell
if (Test-Path "$HOME\truthbench-hosted-data") {
    Move-Item -LiteralPath "$HOME\truthbench-hosted-data" -Destination "$HOME\truthbench-hosted-data-backup-$stamp" -ErrorAction Stop
}
Move-Item -LiteralPath $nextData -Destination "$HOME\truthbench-hosted-data" -ErrorAction Stop
& "$HOME\truthbench-hosting\start-truthbench-share.ps1"
```

## TA access check

1. Confirm the TA's exact sign-in email and whether the grading instructions require a live launch. Use this view-only site for checking saved runs, comparisons, evidence, and downloads.
2. Refresh the hosted checkout and demo data, then add the TA's email to the TruthBench Access policy below. Keep the app and tunnel running during the grading window.
3. Have the TA open the link in a fresh browser session and sign in with the email code. Ask them to open the `apps-1227` A/B comparison, the completed `apps-49` Hopper run with its 118/118 audit, and one saved Devstral run. Check a JSON or CSV download. The TA's sign-in and app availability are unverified until this check is complete.
4. If grading requires launching jobs or saving reviews, agree on an interactive test session and a separate working data directory before sharing a writable app. The view-only link cannot do either.

## Who can open it

Manage the list in the Cloudflare dashboard: **Zero Trust → Access controls → Applications → TruthBench**, then the **TruthBench team** policy. Add or remove email addresses under **Include → Emails**. Changes apply at the next sign-in. A sign-in lasts for the session duration set on the application. Keep this policy separate from the IntelliOps dashboard's onboarding policy, so teammates get access to TruthBench only.

## One-time setup (done December 5, 2026)

1. Signed in `cloudflared` to the Cloudflare account that holds `man-builds-intelliops.me` with `cloudflared tunnel login`.
2. Created the tunnel and its DNS name:
   - `cloudflared tunnel create truthbench`
   - `cloudflared tunnel route dns truthbench truthbench.man-builds-intelliops.me`
3. Created the Access application for the public hostname `truthbench.man-builds-intelliops.me`, with its own Allow policy for the team's email addresses and one-time PIN login.
4. Checked that unsigned requests to every path were redirected to the Cloudflare Access sign-in page before starting the tunnel. The paths were the page, Streamlit's health and stream endpoints, and static files; one request used a forged cookie. The check was repeated with the tunnel running. The app listens only on `127.0.0.1`, so it can't be reached directly on the local network.

The tunnel's credentials file and `cert.pem` stay in `~/.cloudflared` on the laptop. Never commit or share them.

## Troubleshooting

| You see | Cause and fix |
| --- | --- |
| Cloudflare error 1033 | The tunnel is not running. Start the script. |
| Cloudflare error 502 | The tunnel is up but the app is not. Check the app window for an error, then restart the script. |
| "That account does not have access" | The email address is not on the policy. Add it under **Policies**. |
| No one-time code arrives | Check spam. Codes expire quickly, so request a new one. |
