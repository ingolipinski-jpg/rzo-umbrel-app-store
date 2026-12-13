# Overlay the verified 1.0.5 runtime, retaining its Debian/Cap'n Proto libraries.
ARG RUNTIME_BASE=ghcr.io/ingolipinski-jpg/rzo-para-ipc-runtime:1.0.5@sha256:951776a0b73fbfb9cf04c93dd04f8815c0486cc4407b6da30380b883e1e4d78f
FROM ${RUNTIME_BASE}
COPY --chmod=755 app/para/para-ipc /usr/local/bin/para
COPY --chmod=755 app/native/librzo_mining_ipc.so /native/librzo_mining_ipc.so
COPY --chmod=755 runtime/rzo-hybrid-entrypoint /usr/local/bin/rzo-hybrid-entrypoint
ENV LD_LIBRARY_PATH=/native
CMD ["/bin/bash"]
