FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
COPY pyproject.toml ./
COPY agent agent
COPY app app
COPY contracts contracts
COPY data data
COPY evals evals
COPY models models
COPY playbook playbook
COPY postcheck postcheck
# Installed in place, because the sample contracts are read from the data folder.
RUN pip install -e . && useradd --create-home clauseai
USER clauseai
EXPOSE 8080
# One worker only: the queue of running reviews is kept in memory.
CMD ["sh", "-c", "uvicorn --factory app.main:from_env --host 0.0.0.0 --port ${PORT:-8080}"]
