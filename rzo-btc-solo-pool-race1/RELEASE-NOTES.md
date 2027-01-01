# RZO BTC Solo Pool Race 1 · 1.4.0-rc3 Preview

- Retain real `mining.subscribe` user-agent in the active session; bounded and printable metadata, authenticated connection API only. No raw socket watcher or extra privileges.
- Fix direct live hashrate status contract, Umbrel widget `refresh` and personal miner/client API compatibility.
- Same app ID, directory, payout handling, ports 42068/42069 and WebUI 2020. No automatic data migration or changes to the mining/share-validation path.
- 536 Rust tests and isolated release regtest passed (two distinct real Stratum agents, two native IPC-accepted regtest blocks, invalid/stale shares rejected and disconnect/reconnect).
- Preview: mainnet validation still ongoing.
