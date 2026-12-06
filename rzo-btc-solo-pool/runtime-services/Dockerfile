ARG PYTHON_BASE=python:3.13-slim
FROM ${PYTHON_BASE}
COPY --chown=0:0 app/ipc-watcher/ /ipc-watcher/
COPY --chown=0:0 app/device-watcher/ /watcher/
COPY --chown=0:0 app/webui/ /app/
COPY --chown=0:0 widget/ /widget/
RUN chmod -R a+rX /ipc-watcher /watcher /app /widget
