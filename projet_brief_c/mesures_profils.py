"""Relève les mesures du TP 4 (partie B) depuis l'API REST du Spark History Server.

Usage (depuis le poste, History Server exposé sur :18080) :
    python projet_brief_c/mesures_profils.py [motif_nom_application]

Par défaut : les applications lab-* (DAG lab_spark_profiles) et shopflow-transform-*.
Pour chaque application, la plus récente de chaque nom :
  durée, nb de jobs, nb de tâches du plus gros stage, durée médiane d'une tâche de ce stage,
  spill mémoire / disque, temps de GC, cœurs, cœurs-secondes (coût FinOps).
"""
from __future__ import annotations

import json
import sys
import urllib.request

BASE = "http://localhost:18080/api/v1"


def get(path: str):
    with urllib.request.urlopen(f"{BASE}{path}", timeout=30) as r:
        return json.load(r)


def human_bytes(n: float) -> str:
    for unit in ("o", "Ko", "Mo", "Go"):
        if n < 1024:
            return f"{n:.0f} {unit}"
        n /= 1024
    return f"{n:.1f} To"


def measure(app: dict) -> dict:
    app_id = app["id"]
    attempt = app["attempts"][-1]
    duration_s = attempt["duration"] / 1000
    jobs = get(f"/applications/{app_id}/jobs")
    stages = [s for s in get(f"/applications/{app_id}/stages") if s["status"] == "COMPLETE"]
    execs = [e for e in get(f"/applications/{app_id}/allexecutors") if e["id"] != "driver"]

    biggest = max(stages, key=lambda s: s["numTasks"]) if stages else None
    median_ms = None
    if biggest:
        summ = get(f"/applications/{app_id}/stages/{biggest['stageId']}/{biggest['attemptId']}"
                   "/taskSummary?quantiles=0.5")
        median_ms = summ["executorRunTime"][0]

    cores = sum(e["totalCores"] for e in execs)
    # Durée de traitement = du premier job soumis à la fin du dernier job
    # (exclut le démarrage de la JVM et le --hold-ui, qui ne dépendent pas du profil)
    from datetime import datetime

    def ts(s: str) -> datetime:
        return datetime.strptime(s.replace("GMT", "+0000"), "%Y-%m-%dT%H:%M:%S.%f%z")

    done = [j for j in jobs if j.get("completionTime")]
    proc_s = ((max(ts(j["completionTime"]) for j in done) - min(ts(j["submissionTime"]) for j in done))
              .total_seconds() if done else duration_s)
    gc_s = sum(e["totalGCTime"] for e in execs) / 1000
    run_s = sum(e["totalDuration"] for e in execs) / 1000
    return {
        "application": app["name"],
        "duree_appli_s": round(duration_s, 1),
        "duree_traitement_s": round(proc_s, 1),
        "jobs": len(jobs),
        "stages": len(stages),
        "taches_plus_gros_stage": biggest["numTasks"] if biggest else 0,
        "mediane_tache_ms": round(median_ms) if median_ms is not None else None,
        "spill_memoire": human_bytes(sum(s["memoryBytesSpilled"] for s in stages)),
        "spill_disque": human_bytes(sum(s["diskBytesSpilled"] for s in stages)),
        "gc_s": round(gc_s, 1),
        "gc_pct_temps_taches": round(100 * gc_s / run_s, 1) if run_s else 0,
        "executors": len(execs),
        "coeurs": cores,
        "coeurs_secondes": round(cores * proc_s),
        "shuffle_read": human_bytes(sum(s["shuffleReadBytes"] for s in stages)),
        "shuffle_write": human_bytes(sum(s["shuffleWriteBytes"] for s in stages)),
    }


def main() -> None:
    """Sans --all : l'application la plus récente de chaque nom. Avec --all : toutes, avec leur id.

    Attention : le lab et le pipeline nomment tous deux leur application
    « shopflow-transform-<profil> ». Utiliser --all et l'heure de début pour les distinguer.
    """
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    keep_all = "--all" in sys.argv
    pattern = args[0] if args else None
    selected: dict[str, dict] = {}
    for app in get("/applications?status=completed"):        # triées de la plus récente à la plus ancienne
        name = app["name"]
        if pattern and pattern not in name:
            continue
        if not pattern and not (name.startswith("shopflow-transform") or name.startswith("contention")):
            continue
        selected.setdefault(app["id"] if keep_all else name, app)
    rows = []
    for app in selected.values():
        row = measure(app)
        row["app_id"] = app["id"]
        row["debut"] = app["attempts"][-1]["startTime"]
        rows.append(row)
    print(json.dumps(rows, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
