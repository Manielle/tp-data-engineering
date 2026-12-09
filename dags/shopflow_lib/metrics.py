"""Publication de métriques "métier" vers le Prometheus Pushgateway.

Pourquoi un Pushgateway ? Prometheus fonctionne en mode PULL (il vient lire
des endpoints). Un job batch peut se terminer avant d'être "scrapé" : il
POUSSE donc ses métriques vers la Pushgateway, que Prometheus scrape ensuite.

Règle d'or : la supervision ne doit JAMAIS faire échouer le pipeline.
"""
from __future__ import annotations

import logging
import os
import time

log = logging.getLogger(__name__)


def push_metrics(job: str, values: dict[str, float], grouping: dict[str, str] | None = None,
                 doc: str = "Métrique ShopFlow") -> None:
    """Pousse un lot de jauges `shopflow_<nom>` pour un job donné."""
    try:
        from prometheus_client import CollectorRegistry, Gauge, push_to_gateway

        registry = CollectorRegistry()
        for name, value in values.items():
            g = Gauge(f"shopflow_{name}", doc, registry=registry)
            g.set(float(value))
        Gauge("shopflow_last_push_timestamp_seconds", "Horodatage du dernier push",
              registry=registry).set(time.time())
        push_to_gateway(os.getenv("PUSHGATEWAY_URL", "pushgateway:9091"), job=job,
                        registry=registry, grouping_key=grouping or {}, timeout=5)
        log.info("Métriques poussées (%s %s) : %s", job, grouping, values)
    except Exception as exc:  # noqa: BLE001 — volontaire : on n'interrompt pas le pipeline
        log.warning("Pushgateway indisponible, métriques ignorées : %s", exc)
