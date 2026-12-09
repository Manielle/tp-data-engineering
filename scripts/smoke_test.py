"""Recette automatique de la plateforme DE-LAB.

À lancer AVANT le jour 1, sur un poste représentatif des postes étudiants :

    docker compose up -d --build                       # ou --env-file .env.light
    docker compose exec airflow bash -c "python /opt/scripts/smoke_test.py"          # contrôles rapides (~1 min)
    docker compose exec airflow bash -c "python /opt/scripts/smoke_test.py --full"   # + pipeline de bout en bout (~10-25 min)

Chaque contrôle affiche OK / KO avec une piste de correction. Code retour 0 si tout est OK.
Le mode --full mesure aussi la durée des DAG : reportez-la dans le planning du TP 4.
"""
from __future__ import annotations

import os as _os, sys as _sys
if not _os.path.exists("/opt/airflow"):
    _sys.exit("Ce script se lance DANS le conteneur (réseau Docker et dépendances), pas sur le poste :\n"
              "    docker compose exec airflow bash -c \"python /opt/scripts/smoke_test.py [--full]\"")

import json
import os
import subprocess
import sys
import time
import urllib.parse

import requests

FULL = "--full" in sys.argv
W_CORES = int(os.getenv("SPARK_WORKER_CORES", "4"))
RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, hint: str = ""):
    def deco(fn):
        t0 = time.time()
        try:
            detail = fn() or ""
            RESULTS.append((name, True, f"{detail} ({time.time() - t0:.0f}s)"))
            print(f"  OK  {name} {detail}", flush=True)
        except Exception as exc:  # noqa: BLE001
            RESULTS.append((name, False, f"{exc} -> {hint}"))
            print(f"  KO  {name} : {exc}\n      piste : {hint}", flush=True)
        return fn
    return deco


def get(url: str, **kw):
    r = requests.get(url, timeout=10, **kw)
    r.raise_for_status()
    return r


def retry(fn, timeout=120, every=5):
    t0, last = time.time(), None
    while time.time() - t0 < timeout:
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(every)
    raise last


def promql(q: str) -> list:
    r = get("http://prometheus:9090/api/v1/query", params={"query": q}).json()
    return r["data"]["result"]


def airflow(*args: str) -> str:
    out = subprocess.run(["airflow", *args], capture_output=True, text=True, timeout=180)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip().splitlines()[-1] if out.stderr.strip() else "erreur CLI")
    return out.stdout


def run_state(dag_id: str, run_id: str) -> str:
    for args in (["dags", "list-runs", dag_id, "-o", "json"], ["dags", "list-runs", "-d", dag_id, "-o", "json"]):
        try:
            runs = json.loads(airflow(*args) or "[]")
            for r in runs:
                if r.get("run_id") == run_id:
                    return r.get("state", "")
            return "absent"
        except (RuntimeError, json.JSONDecodeError):
            continue
    raise RuntimeError("impossible de lire l'état des runs via la CLI")


def run_dag(dag_id: str, conf: dict, timeout_min: int) -> float:
    run_id = f"recette_{int(time.time())}"
    airflow("dags", "unpause", dag_id)
    airflow("dags", "trigger", dag_id, "-r", run_id, "-c", json.dumps(conf))
    t0 = time.time()
    while time.time() - t0 < timeout_min * 60:
        state = run_state(dag_id, run_id)
        if state == "success":
            return time.time() - t0
        if state == "failed":
            raise RuntimeError(f"run {run_id} en échec : ouvrir les logs dans l'UI Airflow")
        time.sleep(15)
    raise TimeoutError(f"run {run_id} non terminé après {timeout_min} min")


print("\n=== Recette DE-LAB : composants ===")


@check("API mock (20 000 clients)", "docker compose logs mock-api")
def _():
    n = get("http://mock-api:8000/health").json()["customers"]
    assert n > 20_000, n
    return f"{n} lignes"


@check("PostgreSQL source shop.products (500 produits)", "init.sql non joué : docker compose down -v puis up")
def _():
    from sqlalchemy import create_engine, text
    with create_engine(os.environ["SOURCE_DB_URL"]).connect() as c:
        n = c.execute(text("select count(*) from products")).scalar()
    assert n == 500, n
    return f"{n} produits"


@check("Spark master + worker enregistré", "docker compose logs spark-master spark-worker")
def _():
    j = retry(lambda: get("http://spark-master:8080/json/").json())
    alive = j.get("aliveworkers", len([w for w in j.get("workers", []) if w.get("state") == "ALIVE"]))
    assert alive >= 1, j
    assert j.get("cores") == W_CORES, f"cœurs={j.get('cores')} attendu {W_CORES}"
    return f"{alive} worker, {j.get('cores')} cœurs, {j.get('memory')} Mo"


@check("Spark History Server", "docker compose logs spark-history ; dossier data/spark-events")
def _():
    retry(lambda: get("http://spark-history:18080/api/v1/applications"), 60)
    return "ok"


@check("Métriques Spark master/worker (PrometheusServlet)", "vérifier config/spark/metrics.properties et SPARK_*_OPTS")
def _():
    m = get("http://spark-master:8080/metrics/master/prometheus").text
    w = get("http://spark-worker:8081/metrics/prometheus").text
    assert "aliveWorkers" in m, "aliveWorkers absent"
    assert "coresFree" in w, "coresFree absent"
    names = sorted({l.split("{")[0].split(" ")[0] for l in (m + w).splitlines()
                    if ("coresFree" in l or "waitingApps" in l) and not l.startswith("#")})
    return "noms : " + ", ".join(names)


@check("Airflow : métriques StatsD -> statsd-exporter", "AIRFLOW__METRICS__STATSD_* ; docker compose logs statsd-exporter")
def _():
    def fetch():
        t = get("http://statsd-exporter:9102/metrics").text
        if "airflow_" not in t:
            raise RuntimeError("aucune métrique airflow_ reçue")
        return t
    txt = retry(fetch, 90)
    n = len({l.split("{")[0].split(" ")[0] for l in txt.splitlines() if l.startswith("airflow_")})
    return f"{n} métriques airflow_*"


@check("Airflow : aucun DAG en erreur d'import", "airflow dags list-import-errors")
def _():
    out = airflow("dags", "list-import-errors", "-o", "json").strip()
    errs = json.loads(out) if out.startswith("[") else []
    assert not errs, errs
    dags = airflow("dags", "list", "-o", "json")
    ids = {d["dag_id"] for d in json.loads(dags)}
    expected = {"shopflow_00_generate_orders", "shopflow_pipeline", "lab_spark_profiles", "lab_spark_contention"}
    assert expected <= ids, f"manquants : {expected - ids}"
    return f"{len(ids)} DAG"


@check("Pool spark_pool (1 slot)", "airflow pools set spark_pool 1 '...'")
def _():
    pools = json.loads(airflow("pools", "list", "-o", "json"))
    p = [x for x in pools if x.get("pool") == "spark_pool"]
    assert p and int(p[0].get("slots")) == 1, pools
    return "ok"


@check("Pushgateway : écriture / lecture", "docker compose logs pushgateway")
def _():
    requests.put("http://pushgateway:9091/metrics/job/recette", data="recette_ok 1\n", timeout=5).raise_for_status()
    assert "recette_ok" in get("http://pushgateway:9091/metrics").text
    requests.delete("http://pushgateway:9091/metrics/job/recette", timeout=5)
    return "ok"


@check("Prometheus : cibles UP", "http://localhost:9090/targets")
def _():
    def up():
        t = get("http://prometheus:9090/api/v1/targets").json()["data"]["activeTargets"]
        status = {x["labels"]["job"]: x["health"] for x in t}
        must = ["prometheus", "airflow", "pushgateway", "spark-master", "spark-applications", "spark-worker"]
        down = [j for j in must if status.get(j) != "up"]
        if down:
            raise RuntimeError(f"DOWN : {down}")
        return status
    retry(up, 60)
    return "6 cibles permanentes UP"


@check("Prometheus : règles d'alerte chargées", "promtool check rules config/prometheus/alerts.yml")
def _():
    g = get("http://prometheus:9090/api/v1/rules").json()["data"]["groups"]
    n = sum(len(x["rules"]) for x in g)
    assert n >= 8, n
    return f"{n} règles"


@check("pgAdmin (facultatif)", "docker compose logs pgadmin")
def _():
    try:
        r = requests.get("http://pgadmin:80/misc/ping", timeout=10)
    except requests.exceptions.ConnectionError:
        return "non démarré (mode allégé ou COMPOSE_PROFILES sans pgadmin) : facultatif"
    r.raise_for_status()
    return "http://localhost:5480"


@check("Grafana : santé + 3 tableaux de bord provisionnés",
       "401 = mot de passe admin changé dans l'interface : docker compose exec grafana grafana cli admin reset-admin-password admin (ou GRAFANA_PASSWORD=...) ; sinon docker compose logs grafana")
def _():
    get("http://grafana:3000/api/health")
    r = get("http://grafana:3000/api/search", params={"query": ""}, auth=(os.getenv("GRAFANA_USER", "admin"), os.getenv("GRAFANA_PASSWORD", "admin"))).json()
    uids = {d.get("uid") for d in r}
    need = {"de-lab-airflow", "de-lab-spark", "de-lab-shopflow"}
    assert need <= uids, f"manquants : {need - uids}"
    return "ok"


if FULL:
    print("\n=== Recette DE-LAB : pipeline de bout en bout (long) ===")

    @check("DAG shopflow_00_generate_orders", "Spark UI :4040 pendant le run, logs de la tâche")
    def _():
        d = run_dag("shopflow_00_generate_orders", {}, 30)
        return f"durée {d / 60:.1f} min"

    @check("DAG shopflow_pipeline (profil equilibre)", "logs de la tâche en échec dans l'UI Airflow")
    def _():
        d = run_dag("shopflow_pipeline", {"profile": "equilibre", "hold_ui": 20}, 45)
        return f"durée {d / 60:.1f} min"

    @check("DAG lab_spark_profiles (4 profils) : durée à reporter dans le planning du TP 4",
           "un profil peut échouer : vérifier seulement que le DAG se termine")
    def _():
        run_id = f"recette_profils_{int(time.time())}"
        airflow("dags", "unpause", "lab_spark_profiles")
        airflow("dags", "trigger", "lab_spark_profiles", "-r", run_id)
        t0 = time.time()
        while time.time() - t0 < 60 * 60:
            st = run_state("lab_spark_profiles", run_id)
            if st in ("success", "failed"):
                return f"terminé ({st}) en {(time.time() - t0) / 60:.1f} min"
            time.sleep(20)
        raise TimeoutError("plus de 60 min : réduire ORDERS_ROWS ou passer en mode allégé")

    @check("Entrepôt dwh alimenté", "tâche load_dwh")
    def _():
        from sqlalchemy import create_engine, text
        out = []
        with create_engine(os.environ["DWH_DB_URL"]).connect() as c:
            for t in ("daily_revenue", "customer_value", "channel_mix",
                      "fact_sales", "dim_date", "dim_customer", "dim_product", "dim_channel"):
                n = c.execute(text(f'select count(*) from "{t}"')).scalar()
                assert n > 0, t
                out.append(f"{t}={n}")
            # intégrité référentielle de l'étoile : aucune clé orpheline dans le fait
            orphans = c.execute(text(
                "select count(*) from fact_sales f "
                "left join dim_product p using (product_key) "
                "left join dim_date d using (date_key) "
                "left join dim_customer c using (customer_key) "
                "where p.product_key is null or d.date_key is null or c.customer_key is null")).scalar()
            assert orphans == 0, f"{orphans} lignes de fait orphelines"
            out.append("étoile sans orphelin")
        return ", ".join(out)

    time.sleep(20)  # laisser Prometheus scraper

    for label, q, hint in [
        ("Airflow tagué : airflow_ti_finish{dag_id,task_id,state}", 'sum by (state) (airflow_ti_finish{dag_id="shopflow_pipeline"})',
         "STATSD_DATADOG_ENABLED / config/statsd/mapping.yml"),
        ("Airflow : durée des tâches", 'airflow_task_duration_count{dag_id="shopflow_pipeline"}', "mapping StatsD des timers"),
        ("Airflow : pool spark_pool", 'airflow_pool_open_slots{pool_name="spark_pool"}', "label pool_name"),
        ("Spark worker : coresFree", '{__name__=~"metrics_.*worker_coresFree.*"}', "PrometheusServlet worker"),
        ("Spark executors scrapés pendant le job", 'count_over_time({__name__=~"metrics_executor_activeTasks.*"}[30m])',
         "spark.ui.prometheus.enabled ; cible airflow:4040"),
        ("Métriques métier (Pushgateway)", "shopflow_spark_duration_seconds", "push depuis transform_orders.py"),
        ("Qualité poussée", "shopflow_quality_ratio_ok", "tâche quality_customers"),
        ("Résumé du run (callback de DAG)", "shopflow_run_success", "on_success_callback du DAG"),
    ]:
        @check(label, hint)
        def _(q=q):
            res = promql(q)
            assert res, "requête vide"
            return f"{len(res)} série(s)"

print("\n=== Bilan ===")
ko = [r for r in RESULTS if not r[1]]
print(f"{len(RESULTS) - len(ko)}/{len(RESULTS)} contrôles OK")
for name, _, detail in ko:
    print(f"  KO  {name} : {detail}")
if not FULL:
    print("\nRelancer avec --full pour tester le pipeline de bout en bout et mesurer les durées.")
sys.exit(1 if ko else 0)
