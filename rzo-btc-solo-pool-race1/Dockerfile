FROM rust:1.95.0-slim-trixie@sha256:e14e87345b4d5964ddcc3491d27ee046a0f23820f340c3c1e24da6880141f7c0 AS build
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates build-essential pkg-config libssl-dev capnproto libcapnp-dev clang && rm -rf /var/lib/apt/lists/*
WORKDIR /src
RUN git clone --no-checkout https://github.com/parasitepool/para.git . && git checkout --detach b1cb6975eb57d530faf879222f38ed67b7fcc387
COPY source/rzo-direct.patch /tmp/rzo-direct.patch
COPY source/native_ipc.rs /tmp/native_ipc.rs
RUN git apply --check /tmp/rzo-direct.patch && git apply /tmp/rzo-direct.patch && cp /tmp/native_ipc.rs src/native_ipc.rs
RUN cargo test --lib --locked && cargo build --release --locked && sha256sum target/release/para > /tmp/release.sha256
FROM python:3.13-slim-trixie@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
COPY --from=build --chmod=0755 /src/target/release/para /usr/local/bin/para
COPY runtime/ /opt/rzo/runtime/
COPY --from=build /tmp/release.sha256 /opt/rzo/runtime/release.sha256
COPY webui/ /opt/rzo/webui/
COPY LICENSE-Para /opt/rzo/LICENSE-Para
USER 1000:1000
ENTRYPOINT ["python3","-B","-u","/opt/rzo/runtime/pool.py"]
