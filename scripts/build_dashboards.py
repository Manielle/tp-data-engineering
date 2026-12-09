"""Génère les tableaux de bord Grafana (« dashboards as code »).

    python scripts/build_dashboards.py      -> config/grafana/dashboards/*.json

Avantage pédagogique : les requêtes PromQL sont lisibles ici, versionnées dans Git,
et un tableau de bord se reconstruit à l'identique sur n'importe quel environnement.
"""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "config" / "grafana" / "dashboards"
DS = {"type": "prometheus", "uid": "prometheus"}


class Board:
    def __init__(self, uid: str, title: str, description: str, tags: list[str]):
        self.uid, self.title, self.description, self.tags = uid, title, description, tags
        self.panels: list[dict] = []
        self.x = self.y = 0
        self.row_h = 0
        self.next_id = 1

    def _place(self, w: int, h: int) -> dict:
        if self.x + w > 24:
            self.x, self.y = 0, self.y + self.row_h
            self.row_h = 0
        pos = {"x": self.x, "y": self.y, "w": w, "h": h}
        self.x += w
        self.row_h = max(self.row_h, h)
        return pos

    def row(self, title: str) -> "Board":
        if self.x:
            self.x, self.y, self.row_h = 0, self.y + self.row_h, 0
        self.panels.append({"id": self.next_id, "type": "row", "title": title, "collapsed": False,
                            "gridPos": {"x": 0, "y": self.y, "w": 24, "h": 1}, "panels": []})
        self.next_id += 1
        self.y += 1
        return self

    def panel(self, kind: str, title: str, targets: list[tuple[str, str]], unit: str = "short",
              w: int = 12, h: int = 8, description: str = "", decimals: int | None = None,
              thresholds: list[tuple[float | None, str]] | None = None, options: dict | None = None,
              custom: dict | None = None) -> "Board":
        defaults: dict = {"unit": unit}
        if decimals is not None:
            defaults["decimals"] = decimals
        if thresholds:
            defaults["thresholds"] = {"mode": "absolute", "steps": [
                {"value": v, "color": c} for v, c in thresholds]}
            defaults["color"] = {"mode": "thresholds"}
        if custom:
            defaults["custom"] = custom
        self.panels.append({
            "id": self.next_id, "type": kind, "title": title, "description": description,
            "datasource": DS, "gridPos": self._place(w, h),
            "targets": [{"refId": chr(65 + i), "datasource": DS, "expr": expr, "legendFormat": legend,
                         "range": True, "instant": False}
                        for i, (expr, legend) in enumerate(targets)],
            "fieldConfig": {"defaults": defaults, "overrides": []},
            "options": options or {},
        })
        self.next_id += 1
        return self

    def stat(self, title, expr, legend="", unit="short", w=6, h=5, **kw):
        opts = {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
                "colorMode": "background", "graphMode": "area", "textMode": "auto"}
        return self.panel("stat", title, [(expr, legend)], unit, w, h, options=opts, **kw)

    def ts(self, title, targets, unit="short", w=12, h=8, stacked=False, **kw):
        custom = {"drawStyle": "line", "lineWidth": 2, "fillOpacity": 15, "showPoints": "never",
                  "stacking": {"mode": "normal" if stacked else "none", "group": "A"}}
        opts = {"legend": {"displayMode": "list", "placement": "bottom", "showLegend": True},
                "tooltip": {"mode": "multi", "sort": "desc"}}
        return self.panel("timeseries", title, targets, unit, w, h, options=opts, custom=custom, **kw)

    def bars(self, title, expr, legend, unit="short", w=12, h=8, **kw):
        opts = {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
                "orientation": "horizontal", "displayMode": "gradient", "showUnfilled": True}
        return self.panel("bargauge", title, [(expr, legend)], unit, w, h, options=opts, **kw)

    def table(self, title, columns: list[tuple[str, str]], w=24, h=8, **kw):
        """Tableau "une ligne par profil" : une requête instantanée par colonne, fusionnées."""
        self.panel("table", title, [(expr, "") for expr, _ in columns], "short", w, h,
                   options={"showHeader": True}, **kw)
        for t in self.panels[-1]["targets"]:
            t.update({"format": "table", "instant": True, "range": False})
        rename = {f"Value #{chr(65 + i)}": label for i, (_, label) in enumerate(columns)}
        self.panels[-1]["transformations"] = [
            {"id": "merge", "options": {}},
            {"id": "organize", "options": {"excludeByName": {"Time": True}, "renameByName": rename}},
        ]
        return self

    def to_json(self) -> dict:
        return {
            "uid": self.uid, "title": self.title, "description": self.description, "tags": self.tags,
            "editable": True, "schemaVersion": 39, "version": 1, "refresh": "5s",
            "time": {"from": "now-30m", "to": "now"}, "timezone": "browser",
            "graphTooltip": 1, "panels": self.panels, "templating": {"list": []},
            "annotations": {"list": []}, "links": [],
        }


GREEN, ORANGE, RED, BLUE = "green", "orange", "red", "blue"


def airflow_board() -> Board:
    b = Board("de-lab-airflow", "Airflow – Santé de l'orchestrateur",
              "Métriques StatsD d'Airflow converties par statsd-exporter", ["de-lab", "airflow"])
    b.row("Vue d'ensemble")
    b.stat("Tâches réussies (1 h)", "sum(increase(airflow_ti_successes[1h]))",
           thresholds=[(None, BLUE)])
    b.stat("Tâches en échec (1 h)", "sum(increase(airflow_ti_failures[1h]))",
           thresholds=[(None, GREEN), (1, RED)])
    b.stat("Tâches en cours (executor)", "max(airflow_executor_running_tasks)",
           thresholds=[(None, BLUE)])
    b.stat("Heartbeat scheduler / min", "sum(rate(airflow_scheduler_heartbeat[1m])) * 60",
           thresholds=[(None, RED), (1, GREEN)], decimals=0,
           description="0 = scheduler arrêté ou bloqué : alerte critique en production")
    b.row("Gestion des ressources : executor & pools")
    b.ts("Slots de l'executor", [("max(airflow_executor_open_slots)", "libres"),
                                 ("max(airflow_executor_running_tasks)", "occupés"),
                                 ("max(airflow_executor_queued_tasks)", "en file d'attente")],
         description="parallelism = libres + occupés. Une file qui grossit = sous-capacité.")
    b.ts("Pool spark_pool", [("max(airflow_pool_running_slots{pool_name=\"spark_pool\"})", "running"),
                             ("max(airflow_pool_queued_slots{pool_name=\"spark_pool\"})", "queued"),
                             ("max(airflow_pool_open_slots{pool_name=\"spark_pool\"})", "open")],
         description="Le pool limite le nombre de jobs Spark simultanés lancés par Airflow.")
    b.row("Durées")
    b.ts("Durée des tâches ShopFlow (médiane glissante)",
         [("max by (task_id) (airflow_task_duration{dag_id=\"shopflow_pipeline\", quantile=\"0.5\"})",
           "{{task_id}}")], unit="s")
    b.ts("Durée des DAG runs réussis",
         [("max by (dag_id) (airflow_dagrun_duration_success{quantile=\"0.5\"})", "{{dag_id}}")],
         unit="s")
    b.ts("Fins de tâches par état (taux / min)",
         [("sum by (state) (rate(airflow_ti_finish{dag_id=~\"shopflow.*|lab.*\"}[2m])) * 60", "{{state}}")],
         w=24, stacked=True)
    return b


def spark_board() -> Board:
    b = Board("de-lab-spark", "Spark – Ressources du cluster",
              "PrometheusServlet (master/worker/driver) + endpoint executors", ["de-lab", "spark"])
    b.row("Capacité du cluster (worker)")
    b.stat("Cœurs utilisés", "max({__name__=~\"metrics_.*worker_coresUsed.*\"})",
           thresholds=[(None, GREEN), (3, ORANGE), (4, RED)])
    b.stat("Cœurs libres", "max({__name__=~\"metrics_.*worker_coresFree.*\"})",
           thresholds=[(None, RED), (1, ORANGE), (2, GREEN)])
    b.stat("Applications en attente", "max({__name__=~\"metrics_.*master_waitingApps.*\"})",
           thresholds=[(None, GREEN), (1, RED)],
           description="> 0 : une application a demandé plus de cœurs que disponibles -> contention")
    b.stat("Applications actives", "max({__name__=~\"metrics_.*master_apps.*\"})",
           thresholds=[(None, BLUE)])
    b.ts("Cœurs du worker", [("max({__name__=~\"metrics_.*worker_coresUsed.*\"})", "utilisés"),
                             ("max({__name__=~\"metrics_.*worker_coresFree.*\"})", "libres")],
         stacked=True)
    b.ts("Mémoire du worker (allouée aux executors)",
         [("max({__name__=~\"metrics_.*worker_memUsed_MB.*\"}) * 1024 * 1024", "allouée"),
          ("max({__name__=~\"metrics_.*worker_memFree_MB.*\"}) * 1024 * 1024", "libre")],
         unit="bytes", stacked=True,
         description="Mémoire RÉSERVÉE par les executors (spark.executor.memory), pas consommée.")
    b.row("Executors de l'application en cours (driver :4040 / :4041)")
    b.ts("Tâches actives par executor",
         [("sum by (application_name, executor_id) (metrics_executor_activeTasks{executor_id!=\"driver\"})",
           "{{application_name}} / exec {{executor_id}}")])
    b.ts("Mémoire de stockage utilisée / max",
         [("sum by (executor_id) (metrics_executor_memoryUsed_bytes{executor_id!=\"driver\"})", "utilisée exec {{executor_id}}"),
          ("sum by (executor_id) (metrics_executor_maxMemory_bytes{executor_id!=\"driver\"})", "max exec {{executor_id}}")],
         unit="bytes", description="Mémoire de STOCKAGE (cache). Le spill se lit dans le Spark UI (onglet Stages).")
    b.ts("Temps passé en GC (part du temps)",
         [("sum by (executor_id) (rate(metrics_executor_totalGCTime_seconds_total{executor_id!=\"driver\"}[30s]))",
           "exec {{executor_id}}")], unit="percentunit",
         thresholds=[(None, GREEN), (0.1, RED)],
         description="> 10 % : la JVM passe son temps à libérer de la mémoire -> executor sous-dimensionné")
    b.ts("Débit de shuffle (lecture / écriture)",
         [("sum(rate(metrics_executor_totalShuffleRead_bytes_total[30s]))", "lecture"),
          ("sum(rate(metrics_executor_totalShuffleWrite_bytes_total[30s]))", "écriture")],
         unit="Bps")
    b.ts("Débit de lecture en entrée",
         [("sum by (application_name) (rate(metrics_executor_totalInputBytes_bytes_total[30s]))",
           "{{application_name}}")], unit="Bps")
    b.ts("Heap JVM du driver",
         [("max by (instance) ({__name__=~\"metrics_.*driver_jvm_heap_used.*\"})", "utilisée {{instance}}"),
          ("max by (instance) ({__name__=~\"metrics_.*driver_jvm_heap_max.*\"})", "max {{instance}}")],
         unit="bytes")
    b.row("Conteneurs (optionnel : docker compose --profile containers up -d)")
    b.ts("CPU par conteneur",
         [("sum by (name) (rate(container_cpu_usage_seconds_total{name=~\"de-lab.*\"}[30s]))", "{{name}}")],
         unit="short", description="1 = un cœur entièrement utilisé")
    b.ts("Mémoire par conteneur (working set)",
         [("sum by (name) (container_memory_working_set_bytes{name=~\"de-lab.*\"})", "{{name}}")],
         unit="bytes")
    return b


def business_board() -> Board:
    b = Board("de-lab-shopflow", "ShopFlow – Pipeline, qualité & coûts",
              "Métriques métier poussées par le pipeline (Pushgateway)", ["de-lab", "shopflow"])
    b.row("Dernier run")
    b.stat("Dernier run OK ?", "max(shopflow_run_success)", thresholds=[(None, RED), (1, GREEN)])
    b.stat("Âge des données gold", "time() - max(shopflow_spark_last_success_timestamp_seconds)",
           unit="s", thresholds=[(None, GREEN), (93600, RED)],
           description="Fraîcheur (SLA) : rouge au-delà de 26 h")
    b.stat("Lignes lues (Spark)", "max(shopflow_spark_rows_read{profile=\"equilibre\"})",
           thresholds=[(None, BLUE)])
    b.stat("Lignes rejetées (Spark)", "max(shopflow_spark_rows_rejected{profile=\"equilibre\"})",
           thresholds=[(None, GREEN), (100000, ORANGE)])
    b.row("Gestion des ressources : comparaison des profils (TP 4)")
    b.bars("Durée du job par profil", "max by (profile) (shopflow_spark_duration_seconds)", "{{profile}}",
           unit="s", thresholds=[(None, GREEN), (120, ORANGE), (300, RED)])
    b.bars("Cœurs-secondes consommés (coût) par profil",
           "max by (profile) (shopflow_spark_duration_seconds * shopflow_spark_cores_max)", "{{profile}}",
           unit="short", thresholds=[(None, GREEN), (400, ORANGE), (1000, RED)],
           description="Approximation FinOps : durée x cœurs réservés. Rapide n'est pas toujours économique.")
    b.table("Configuration et résultats par profil", [
        ("max by (profile) (shopflow_spark_cores_max)", "cœurs max"),
        ("max by (profile) (shopflow_spark_executor_cores)", "cœurs / executor"),
        ("max by (profile) (shopflow_spark_executor_memory_mb)", "mémoire / executor (Mo)"),
        ("max by (profile) (shopflow_spark_shuffle_partitions)", "shuffle partitions"),
        ("max by (profile) (shopflow_spark_duration_seconds)", "durée (s)"),
    ], w=24, h=7)
    b.row("Collecte & qualité")
    b.ts("Appels API et relances", [("max(shopflow_api_calls)", "appels"),
                                    ("max(shopflow_api_retries_429)", "429 (rate limit)"),
                                    ("max(shopflow_api_retries_5xx)", "5xx")])
    b.bars("Qualité : % de lignes conformes par contrôle",
           "min by (dataset, check) (shopflow_quality_ratio_ok)", "{{dataset}} · {{check}}",
           unit="percentunit", thresholds=[(None, RED), (0.95, ORANGE), (0.99, GREEN)], h=10)
    b.ts("Lignes chargées dans l'entrepôt",
         [("max({__name__=~\"shopflow_rows_.*\", job=\"shopflow_load\"}) by (__name__)", "{{__name__}}")], w=24)
    return b


def ml_board() -> Board:
    b = Board("de-lab-ml-serving", "ML – Serving du modèle churn",
              "API de prédiction (FastAPI) + serveur MLflow", ["de-lab", "ml"])
    b.row("Service")
    b.stat("Version du modèle servie", "max(churn_model_version)", thresholds=[(None, BLUE)], decimals=0)
    b.stat("Prédictions (1 h)", "sum(increase(churn_predictions_total{status=\"ok\"}[1h]))",
           thresholds=[(None, BLUE)], decimals=0)
    b.stat("Erreurs (1 h)", "sum(increase(churn_predictions_total{status!=\"ok\"}[1h]))",
           thresholds=[(None, GREEN), (1, ORANGE), (20, RED)], decimals=0)
    b.stat("Latence p95", "histogram_quantile(0.95, sum by (le) (rate(churn_prediction_latency_seconds_bucket[5m])))",
           unit="s", thresholds=[(None, GREEN), (0.25, ORANGE), (0.5, RED)])
    b.ts("Requêtes par statut (par minute)",
         [("sum by (status) (rate(churn_predictions_total[2m])) * 60", "{{status}}")], stacked=True)
    b.ts("Latence p50 / p95", [
        ("histogram_quantile(0.5, sum by (le) (rate(churn_prediction_latency_seconds_bucket[5m])))", "p50"),
        ("histogram_quantile(0.95, sum by (le) (rate(churn_prediction_latency_seconds_bucket[5m])))", "p95")],
         unit="s")
    b.row("Données servies (dérive)")
    b.ts("Score moyen servi", [("sum(rate(churn_score_sum[10m])) / sum(rate(churn_score_count[10m]))", "score moyen")],
         unit="percentunit", description="À comparer au taux de churn d'entraînement (~30 %)")
    b.bars("Distribution des scores (cumul)", "sum by (le) (churn_score_bucket)", "≤ {{le}}")
    b.ts("Features manquantes (online store)", [("sum(rate(churn_missing_features_total[5m])) * 60", "par minute")])
    b.ts("Requêtes reçues par le serveur MLflow",
         [("sum by (status) (rate({__name__=~\"mlflow_http_request.*_count\"}[5m]))", "{{status}}")],
         description="Métriques exposées par mlflow server --expose-prometheus")
    return b


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for board in (airflow_board(), spark_board(), business_board(), ml_board()):
        path = OUT / f"{board.uid}.json"
        path.write_text(json.dumps(board.to_json(), ensure_ascii=False, indent=2))
        print(f"{path.relative_to(OUT.parents[2])} : {len(board.panels)} panneaux")
