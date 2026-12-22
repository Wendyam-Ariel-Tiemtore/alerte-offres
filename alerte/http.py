"""Session HTTP polie : délai entre requêtes, nouvelles tentatives sur erreur serveur."""
from __future__ import annotations

import threading
import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

AGENT = "alerte-offres/1.0 (veille d'offres personnelle ; une requête par seconde au plus)"


class Client:
    def __init__(self, delai: float = 0.6, timeout: int = 30):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": AGENT, "Accept-Language": "fr-FR,fr;q=0.9"})
        retry = Retry(total=3, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504),
                      allowed_methods=("GET", "POST"))
        self.s.mount("https://", HTTPAdapter(max_retries=retry, pool_maxsize=8))
        self.delai = delai
        self.timeout = timeout
        self._verrou = threading.Lock()
        self._dernier = 0.0

    def _attendre(self):
        with self._verrou:
            reste = self._dernier + self.delai - time.monotonic()
            if reste > 0:
                time.sleep(reste)
            self._dernier = time.monotonic()

    def get(self, url, **kw):
        self._attendre()
        kw.setdefault("timeout", self.timeout)
        return self.s.get(url, **kw)

    def post(self, url, **kw):
        self._attendre()
        kw.setdefault("timeout", self.timeout)
        return self.s.post(url, **kw)
