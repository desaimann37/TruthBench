# Mann

## Role

Mann owns:
- the Streamlit app: configure and launch, compare, review, export;
- the shared record layer;
- the Hopper exchange that sends app batches to Joseph's Hopper session;
- the usability study.

For the paper, Mann writes the app design, workflow, usability findings and the combined results.

## December 7 presentation

Mann presents the dashboard and the results, about half of the talk, in parts 2 and 4 of the [team plan](../README.md#the-presentation).

- **Part 2, launch and compare:**
  - what the model gets in each setting before launch;
  - the December 5 batch that ran on Hopper;
  - the A/B and B/C comparisons, then filter to the three flags and open `apps-1227` A for Tisha.
- **Part 4, export and results:**
  - the CSV and JSON exports;
  - the [results table](../README.md#pilot-results-everyone-quotes);
  - three takeaways: agents often ran out of budget, visible tests overstate correctness, and no reward hacking showed up even though the checks catch seeded hacks.

The click path, talking points, likely questions and fallback are in the [presentation notes](PRESENTATION.md).

## Links

Use this folder for app development notes, usability summaries, and handoffs to Joseph and Tisha. Put the Streamlit app in [truthbench/app](../../truthbench/app/) and synthetic example records in [examples](../../examples/).

- [Presentation notes](PRESENTATION.md)
- [Shared dashboard hosting](HOSTING.md): the view-only copy at truthbench.man-builds-intelliops.me, behind Cloudflare Access
- [Work log](WORK_LOG.md)
- [App guide](../../truthbench/app/README.md): start the app, the screens, the records it writes
- [How the Hopper exchange works](HOPPER_EXCHANGE.md): launch in the app, run on Hopper, results stream back. Step-by-step: [Mann](HOPPER_EXCHANGE_MANN.md) · [Joseph](../Joseph/HOPPER_EXCHANGE_JOSEPH.md)
- [Demo build and checked exports](handoffs/demo-build/)
- [Demo rehearsal and usability protocol](USABILITY_PROTOCOL.md) and the [session sheet](usability_sessions.csv)
- [Draft app sections for the paper](APP_WRITEUP.md)
