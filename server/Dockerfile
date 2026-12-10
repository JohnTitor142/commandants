FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
RUN useradd --create-home app && mkdir /data && chown app /data
# Base des comptes (SQLite) : /data est un volume Docker (voir docker-compose*.yml), elle survit aux redéploiements.
# Le dossier appartient à « app » dans l'image : un volume neuf en hérite, le serveur peut y écrire.
ENV DATA_DIR=/data
VOLUME /data
USER app
# UN SEUL worker : l'état de la partie vit en mémoire dans le processus.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8100", "--workers", "1"]
