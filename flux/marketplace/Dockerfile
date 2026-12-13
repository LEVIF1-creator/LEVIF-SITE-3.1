FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir gunicorn==23.0.0 && useradd --uid 10001 --create-home flux
COPY . /app
USER flux
ENV FLUX_CHECKOUT_OPEN=false
EXPOSE 8080
CMD ["sh","-c","python init_db.py && exec gunicorn --bind 0.0.0.0:8080 --workers 2 --access-logfile - server:application"]
