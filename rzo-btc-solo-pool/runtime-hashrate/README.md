# RZO 1.3.2 – precise and consistent hashrate presentation

WebUI-only overlay built from the immutable, canary-tested RZO 1.3.1 WebUI image. The AP10 mining executable, device watcher, Core IPC, pool parameters and persisted statistics are unchanged.

- The pool dashboard coalesces status requests into one snapshot; the live 5-minute share-based estimate, 1-minute estimate and chart current value refresh together. Missing/incomplete statistics are shown as unavailable, not zero. No 1m/5m substitution.
- The sparkline uses timestamped server-side 1-minute samples only. The percentage compares the current 1-minute estimate with a real point close to 60 seconds before it, and prints the actual separation. It never uses an arbitrary browser refresh interval.
- The main chart draws actual 5-minute estimates on the four selected time ranges, includes true zeros, leaves gaps blank, reports the time-weighted average of covered sample intervals and explicitly displays time coverage and last server sample. The live summary is the same 5-minute value as the top card, not a delayed stored 30-second sample. Average/min/max come only from recorded points, not from invented history.
- Effective hashrate from shares is a statistical estimate, not the physical ASIC hash clock. Short windows naturally fluctuate. The current backend history storage interval and retention are unchanged.
- The precise static source digests are validated before patching. The candidate must pass Node tests, syntax checks, a synthetic headless-browser dashboard test, and isolated live canary before release.

The browser regression test uses deterministic synthetic API responses. No production miner data is sent to CI; the live acceptance test runs separately on the user's own Umbrel.
