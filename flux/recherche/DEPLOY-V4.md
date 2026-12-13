# FLUX TITAN V4 deployment
Build a fresh index from a checked-out revision:
```sh
python flux/recherche/sync_v3.py
python flux/recherche/load_v3.py --db /srv/flux/index.db
python flux/recherche/seo_v4.py
```
Run a production WSGI server (Gunicorn, installed separately) behind HTTPS:
```sh
FLUX_SEARCH_DB=/srv/flux/index.db gunicorn --chdir flux/recherche --bind 127.0.0.1:8080 --workers 2 server_v3:application
```
Proxy /api/flux/search to /search on the local server. Apply rate limits and request timeouts at the reverse proxy. Keep the existing static search available until endpoint smoke tests pass. Rebuild indexes in staging and publish the manifest only after all referenced segments exist. Submit the generated sitemap index to Search Console after deployment. No synthetic database may be deployed. No Stripe or Make changes.
