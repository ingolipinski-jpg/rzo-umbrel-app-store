# RZO BTC Solo Pool Race 1 – 1.4.0-rc2 (preview)

Independent Umbrel app. Para 0.5.4 with direct SV1 per-miner jobs, one share-validation path and native Bitcoin Core 32 Mining IPC; no SV2 bridge. The existing RZO app remains installed and its data is not touched. Standard mining ports 42069/42068, WebUI 2020: stop the other pool before starting Race 1 on the same host. Only one pool can bind these ports at a time. No router changes required.

Core must be fully synchronized mainnet, version 32.x and native IPC enabled. New-chain-tip jobs immediate; same-tip fee refresh threshold 20,000 sat with minimum 20 seconds. Current fee rule is read-only. No claim of increased proof-of-work luck.

Local source/regtest: 534 Rust unit tests, two native Regtest blocks with correct independent payouts, invalid/stale shares rejected, WebUI worker status and widget regression passed. Live RC1 tested on one GER2 with valid shares and no rejects in the observed period. CI rebuilds from the exact published source patch and tests before pushing the Race 1 runtime. This is a release candidate, not a long-term stability guarantee. Original app is the rollback path.
