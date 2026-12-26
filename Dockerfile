FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY github_repo_pipeline ./github_repo_pipeline
RUN pip install --no-cache-dir .
VOLUME /app/data
ENTRYPOINT ["python", "-m", "github_repo_pipeline"]
