#!/bin/bash
set -Eeuo pipefail
umask 077
D="${1:?test root required}"
P="$D"
IMAGE="${2:?built image required}"
B="$D/regtest-tools/bitcoin-32.1"
test -x "$B/libexec/bitcoin-node"
mkdir -p "$D/regtest"
RUN=$(mktemp -d "$D/regtest/run-XXXXXXXX")
mkdir "$RUN/core" "$RUN/pool" "$RUN/webui"
# Synthetic test directories only. Root in the Docker daemon mounts them.
sudo chown 1000:1000 "$RUN/core" "$RUN/pool" "$RUN/webui"
chmod 755 "$RUN"  # test-only directory
SUFFIX=$(basename "$RUN" | tr '[:upper:]' '[:lower:]')
NET="rzo-race1-ci-$SUFFIX"; CORE="$NET-core"; POOL="$NET-pool"; UI="$NET-ui"; WIDGET="$NET-widget"
# Use a dedicated internal Docker network, separate data and unique container names.
# No Umbrel app names, real node mounts, mining LAN ports or mainnet connections.
cleanup(){
    set +e
    for name in "$WIDGET" "$UI" "$POOL" "$CORE"; do
        if docker inspect "$name" >/dev/null 2>&1; then
            docker logs "$name" >"$RUN/${name##*-}.log" 2>&1
            docker stop -t 10 "$name" >/dev/null 2>&1
            docker rm "$name" >/dev/null 2>&1 || true
        fi
    done
    docker network rm "$NET" >/dev/null 2>&1 || true
}
trap cleanup EXIT
for port in 29569 29570 29571 29572; do
    if ss -ltn | awk '{print $4}' | grep -Eq ":$port$"; then echo "Test port $port already occupied; abort"; exit 1; fi
done
python3 -c 'import secrets; print(secrets.token_hex(32))' > "$RUN/api-token"
python3 -c 'import secrets; print(secrets.token_hex(32))' > "$RUN/admin-token"
chmod 644 "$RUN/api-token" "$RUN/admin-token"
docker network create --internal --label rzo.test-only=true "$NET" >/dev/null
COMMON=(--network "$NET" --user 1000:1000 --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp:mode=1777 --label rzo.test-only=true)
docker run -d --name "$CORE" "${COMMON[@]}" --network-alias core -v "$B:/opt/bitcoin:ro" -v "$RUN/core:/core" --entrypoint /opt/bitcoin/libexec/bitcoin-node "$IMAGE"     -regtest -datadir=/core -ipcbind=unix -networkactive=0 -listen=0 -dnsseed=0 -discover=0 -connect=0 -server=1 -rpcbind=0.0.0.0 -rpcallowip=0.0.0.0/0 -rpcport=29443 -fallbackfee=0.0002 -printtoconsole=1 >/dev/null
cli(){ docker exec "$CORE" /opt/bitcoin/bin/bitcoin-cli -regtest -datadir=/core -rpcport=29443 "$@"; }
# The GitHub runner is UID 1001, but the private Core data directory is UID 1000.
# Check the socket from the Core container, not from the unprivileged host.
core_ready=0
for i in $(seq 1 50); do
    if docker exec "$CORE" test -S /core/regtest/node.sock && [[ $(cli getblockcount 2>/dev/null || true) == 0 ]]; then
        core_ready=1; break
    fi
    sleep 1
done
if [[ "$core_ready" != 1 ]]; then
    echo "Core socket or RPC failed readiness (host UID $(id -u), container UID 1000)"
    docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$CORE"
    docker exec "$CORE" stat /core/regtest/node.sock || true
    docker logs --tail 30 "$CORE" 2>&1 || true
    exit 1
fi
echo "PASS isolated Core IPC socket and RPC readiness"
cli createwallet rzo-direct-test >/dev/null
ADDR=$(cli -rpcwallet=rzo-direct-test getnewaddress)
cli generatetoaddress 101 "$ADDR" >/dev/null
test "$(cli getblockcount)" = 101
docker run -d --name "$POOL" "${COMMON[@]}" --network-alias pool     -v "$RUN/core:/core-ro:ro" -v "$RUN/pool:/data" -e HOME=/data -e RZO_IPC_SOCKET=/core-ro/regtest/node.sock -e RUST_LOG=info --entrypoint /usr/local/bin/para "$IMAGE"     pool --chain regtest --address 0.0.0.0 --port 29569 --http-port 29570 --data-dir /data --bitcoin-data-dir /core-ro --bitcoin-rpc-host core --bitcoin-rpc-port 29443 --bitcoin-rpc-cookie-file /core-ro/regtest/.cookie --http-api-token "$(cat "$RUN/api-token")" --http-admin-token "$(cat "$RUN/admin-token")" --start-diff 0.0000000005 --min-diff 0.0000000005 --enonce1-size 4 --enonce2-size 8 --disable-bouncer >/dev/null
docker run -d --name "$UI" "${COMMON[@]}" --network-alias rzo-btc-solo-pool-race1_webui_1     -v "$RUN/webui:/data" -v "$RUN/pool:/pool-ro:ro" -v "$RUN/api-token:/secrets/api-token:ro" -v "$RUN/admin-token:/secrets/admin-token:ro" -e RZO_STATUS_TOKEN_FILE=/secrets/admin-token -e HOME=/data -e RZO_WEBUI_BIND=0.0.0.0 -e RZO_WEBUI_PORT=2020 -e RZO_WEBUI_DATA_DIR=/data -e RZO_POOL_DATA_DIR=/pool-ro -e RZO_BACKEND_BASE=http://pool:29570 -e RZO_BACKEND_TOKEN_FILE=/secrets/api-token -e RZO_STRATUM_HOST=pool -e RZO_SV1_PORT=29569 -e BITCOIN_HOST=core -e BITCOIN_RPC_PORT=29443 -e RZO_TEST_REGTEST=1 --entrypoint python3 "$IMAGE" -B -u /opt/rzo/webui/server.py >/dev/null
docker run -d --name "$WIDGET" "${COMMON[@]}" --network-alias widget --entrypoint python3 "$IMAGE" -B -u /opt/rzo/runtime/widget.py >/dev/null
ready=0
for i in $(seq 1 20); do
    if docker exec "$UI" python3 -c 'import json,urllib.request; assert json.load(urllib.request.urlopen("http://127.0.0.1:2020/api/pool/direct-ipc",timeout=3))["state"]=="confirmed"' >/dev/null 2>&1; then ready=1;break;fi
    sleep 1
done
test "$ready" = 1 || { echo "Direct IPC WebUI not ready in isolated network"; docker logs --tail 20 "$POOL" 2>&1 || true; docker logs --tail 20 "$UI" 2>&1 || true; exit 1; }
# Run the synthetic miners and HTTP client inside the same internal network.
# The CLI accesses only the isolated Core via the test cookie mounted read-only.
cat > "$RUN/bitcoin-cli" <<'EOF'
#!/bin/bash
shift 3
exec /opt/bitcoin/bin/bitcoin-cli -regtest -rpcconnect=core -datadir=/core-ro -rpcport=29443 "$@"
EOF
chmod 755 "$RUN/bitcoin-cli"
echo "$RUN"
docker run --rm "${COMMON[@]}" -v "$B:/opt/bitcoin:ro" -v "$RUN/core:/core-ro:ro" -v "$RUN/api-token:/secrets/api-token:ro" -v "$RUN/bitcoin-cli:/runner/bitcoin-cli:ro" -v "$D/regtest.py:/runner/regtest-integration.py:ro" -e RZO_TEST_POOL_HOST=pool -e RZO_TEST_UI_HOST=rzo-btc-solo-pool-race1_webui_1 -e RZO_TEST_WEBUI_PORT=2020 -e RZO_TEST_WIDGET_HOST=widget -e RZO_TEST_WIDGET_PORT=3000 -e RZO_TEST_API_TOKEN_FILE=/secrets/api-token --entrypoint python3 "$IMAGE" -B -u /runner/regtest-integration.py "$RUN" /runner/bitcoin-cli | tee "$RUN/results.txt"
grep -q DIRECT_IPC_REGTEST_PASS "$RUN/results.txt"
test "$(docker logs "$POOL" 2>&1 | grep -c 'Core native IPC accepted block')" = 2
! docker logs "$POOL" 2>&1 | grep -q 'Native submission unavailable'
printf 'CONTAINER_REGTEST_PASS\n' > "$P/container-status.txt"
printf '%s\n' "$RUN" > "$P/container-run.txt"
echo "CONTAINER_REGTEST_PASS; no production app touched"
