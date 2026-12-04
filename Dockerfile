FROM python:3.12-slim
WORKDIR /app
RUN groupadd --gid 10001 cohortplane && useradd --uid 10001 --gid cohortplane --create-home cohortplane
COPY pyproject.toml README.md ./
COPY src ./src
COPY scripts ./scripts
COPY examples ./examples
RUN pip install --no-cache-dir . && mkdir /state /node && chown cohortplane:cohortplane /state /node
USER cohortplane
EXPOSE 8787
CMD ["cohortplane", "serve", "--host", "0.0.0.0", "--db", "/state/control.db"]
