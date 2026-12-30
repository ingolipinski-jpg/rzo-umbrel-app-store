# RZO WebUI: SRI device recognition

This WebUI-only overlay is built from the immutable, accepted RZO 1.3.0 AP10 runtime. It does not rebuild or change the mining executable, mining settings, widget, or Bitcoin Core. The patch stops if the exact tested WebUI 3.3.4 connected-miners function or startup anchor differs.

The Device-Watcher uses the authenticated SRI connections endpoint for active session identities. It probes devices only when they have distinct connection IDs, IPs, and worker/address combinations. Hardware is identified from read-only HTTP info and CGMiner version endpoints. Unverified or ambiguous sessions retain the worker-name fallback.

**Opt in:** Save a JSON array of your own explicitly trusted miner IPv4 addresses in the persistent WebUI data directory as `rzo-device-watcher-allowlist.json` (container path `/data/rzo-device-watcher-allowlist.json`). Example: `["10.80.10.201","10.80.10.204"]`. File ownership should be the WebUI user (UID/GID 1000), with mode 0600. Only exact RFC1918 addresses are accepted; no subnet, public, loopback or link-local targets. Missing, invalid or empty configuration disables hardware probing; no automatic subnet scanning. The running process refreshes the list without a restart.

Build with `docker build -t rzo-webui:local rzo-btc-solo-pool/runtime-webui`. A separate WebUI-only image is required in Compose; do not replace the base AP10 digest for pool, init-state or widget services.

The candidate workflow builds and validates the exact overlay and publishes only a commit-specific `webui-1.3.1-<commit>` tag. A published image digest and successful isolated live canary are prerequisites for updating the App Store manifest. The active 1.3.0 app and other image references stay untouched until then.
