FROM python:3.13.18-slim-trixie

WORKDIR /app

# The CPU build of PyTorch first (avoids ~1.2GB of CUDA/nvidia packages)
RUN pip install --no-cache-dir torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# The embedding model goes into the image, at a fixed version. Running it then needs no download.
ENV EMBEDDING_MODEL=/models/all-MiniLM-L6-v2
RUN python -c "import os; from sentence_transformers import SentenceTransformer as S; \
S('sentence-transformers/all-MiniLM-L6-v2', revision='1110a243fdf4706b3f48f1d95db1a4f5529b4d41').save(os.environ['EMBEDDING_MODEL'])" \
    && rm -rf /root/.cache
ENV HF_HUB_OFFLINE=1

COPY main.py .
COPY agents/ agents/

RUN useradd --create-home --uid 1000 appuser
USER appuser

# So that print() shows up in `docker compose logs` at once
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
