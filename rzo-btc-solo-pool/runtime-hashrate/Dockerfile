FROM ghcr.io/ingolipinski-jpg/rzo-para-ipc-runtime@sha256:b19d7c21a6767049b7d842a76d5c785089e376f152c88e7b6dfd3b2c111f07ce AS patch
USER root
COPY patch.py hashrate.js /build/
RUN python3 -B /build/patch.py /opt/rzo/webui /build/output
FROM ghcr.io/ingolipinski-jpg/rzo-para-ipc-runtime@sha256:b19d7c21a6767049b7d842a76d5c785089e376f152c88e7b6dfd3b2c111f07ce
COPY --from=patch --chmod=0644 /build/output/api.js /opt/rzo/webui/js/api.js
COPY --from=patch --chmod=0644 /build/output/v2.js /opt/rzo/webui/js/v2.js
COPY --from=patch --chmod=0644 /build/output/hashrate.js /opt/rzo/webui/js/hashrate.js
COPY --from=patch --chmod=0644 /build/output/index.html /opt/rzo/webui/index.html
COPY --from=patch --chmod=0644 /build/output/miner.html /opt/rzo/webui/miner.html
COPY --from=patch --chmod=0644 /build/output/sw.js /opt/rzo/webui/sw.js
