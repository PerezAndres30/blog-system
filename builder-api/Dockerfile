# Construir desde la RAÍZ del proyecto:  docker build -f builder-api/Dockerfile .
# Node.js 20+ es necesario para Astro 5 (el nodejs de Debian es 18.19 y no sirve).
FROM node:20-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-venv ca-certificates git \
    && rm -rf /var/lib/apt/lists/* && python3 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY builder-api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY builder-api/app ./app
# Proyecto Astro que se compila
COPY site /srv/site
RUN cd /srv/site && npm ci
# Landing (Next.js, exportación estática): el Builder reescribe lib/content.generated.json con el contenido del CMS y la compila
COPY landing /srv/landing
RUN cd /srv/landing && npm ci
# git: el Builder publica los sitios compilados en una rama de GitHub Pages
ENV SITE_DIR=/srv/site LANDING_DIR=/srv/landing
EXPOSE 8001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
