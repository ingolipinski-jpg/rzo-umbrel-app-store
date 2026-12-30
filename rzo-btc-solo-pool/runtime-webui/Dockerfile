FROM ghcr.io/ingolipinski-jpg/rzo-para-ipc-runtime@sha256:220a63becbc594e9a43c15261cc04c8d0669a61f6812df3aada360cad6914864 AS patch
USER root
COPY watcher.py test_watcher.py /build/
COPY fixtures/ /build/fixtures/
RUN cd /build && python3 -B -m unittest -v test_watcher && python3 -B -c 'import pathlib,watcher; p=pathlib.Path("/opt/rzo/webui/server.py"); pathlib.Path("/build/server.py").write_text(watcher.patch_server(p.read_text()))'
FROM ghcr.io/ingolipinski-jpg/rzo-para-ipc-runtime@sha256:220a63becbc594e9a43c15261cc04c8d0669a61f6812df3aada360cad6914864
COPY --from=patch --chmod=0644 /build/server.py /opt/rzo/webui/server.py
COPY --from=patch --chmod=0644 /build/watcher.py /opt/rzo/sri-device-watcher.py
