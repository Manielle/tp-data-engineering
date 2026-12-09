"""Jour 1 (après-midi) — Qualité, conformité RGPD, pseudonymisation.

On implémente ici un mini-framework "à la Great Expectations" (même vocabulaire :
expectation, `mostly`, suite, rapport) pour rester léger dans le conteneur.
La correspondance avec Great Expectations est donnée dans le support de cours.

Exécution hors Airflow :
  docker compose exec airflow bash -c "cd /opt/airflow/dags && python -m shopflow_lib.quality 2026-12-07"
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import sys
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from shopflow_lib import paths

log = logging.getLogger(__name__)

EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$"
COUNTRIES = {"FR", "BE", "CH", "DE", "ES", "IT", "LU"}


# ============================================================================ Expectations
@dataclass
class Result:
    expectation: str
    column: str
    success: bool
    ratio_ok: float
    mostly: float
    unexpected: int
    sample: list = field(default_factory=list)


class Suite:
    """Suite d'expectations exécutée sur un DataFrame pandas."""

    def __init__(self, df: pd.DataFrame, dataset: str) -> None:
        self.df, self.dataset, self.results = df, dataset, []

    def _record(self, name: str, col: str, ok_mask: pd.Series, mostly: float) -> "Suite":
        n = len(ok_mask)
        ratio = float(ok_mask.mean()) if n else 1.0
        bad = self.df.loc[~ok_mask, col] if col in self.df else pd.Series(dtype=object)
        self.results.append(Result(name, col, ratio >= mostly, round(ratio, 5), mostly,
                                   int((~ok_mask).sum()), bad.head(5).astype(str).tolist()))
        return self

    # --- dimensions de la qualité : complétude, unicité, validité, exactitude, cohérence
    def expect_not_null(self, col: str, mostly: float = 1.0) -> "Suite":
        return self._record("not_null", col, self.df[col].notna(), mostly)

    def expect_unique(self, col: str) -> "Suite":
        return self._record("unique", col, ~self.df[col].duplicated(keep=False), 1.0)

    def expect_match_regex(self, col: str, pattern: str, mostly: float = 1.0) -> "Suite":
        s = self.df[col]
        return self._record("match_regex", col, s.isna() | s.astype(str).str.match(pattern), mostly)

    def expect_in_set(self, col: str, values: set, mostly: float = 1.0) -> "Suite":
        return self._record("in_set", col, self.df[col].isin(values), mostly)

    def expect_between(self, col: str, low=None, high=None, mostly: float = 1.0) -> "Suite":
        s = pd.to_numeric(self.df[col], errors="coerce")
        ok = s.notna()
        if low is not None:
            ok &= s >= low
        if high is not None:
            ok &= s <= high
        return self._record("between", col, ok, mostly)

    def expect_valid_past_date(self, col: str, mostly: float = 1.0) -> "Suite":
        d = pd.to_datetime(self.df[col], errors="coerce")
        return self._record("valid_past_date", col, d.notna() & (d <= pd.Timestamp.today()), mostly)

    # --- restitution
    @property
    def success(self) -> bool:
        return all(r.success for r in self.results)

    def report(self) -> dict:
        return {"dataset": self.dataset, "rows": len(self.df), "success": self.success,
                "results": [asdict(r) for r in self.results]}

    def save(self, run_date: str) -> Path:
        out = paths.REPORTS / f"quality_{self.dataset}_{run_date}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(self.report(), ensure_ascii=False, indent=2))
        return out


# ============================================================================ Clients
def audit_customers(df: pd.DataFrame) -> Suite:
    """Audit du BRUT (bronze) : on mesure, on ne corrige pas encore.

    ORDRE IMPORTANT : le DAG considère la 1re expectation comme BLOQUANTE
    (sans identifiant, aucune jointure possible avec les commandes -> source cassée).
    Seuils `mostly` : 1.0 pour les clés (aucune tolérance), ~0.97-0.98 pour les attributs
    corrigeables en silver (on accepte quelques % d'anomalies, on alerte au-delà).
    """
    today = pd.Timestamp.today().normalize()
    birth = pd.to_datetime(df["birth_date"], errors="coerce")
    signup = pd.to_datetime(df["signup_date"], errors="coerce")
    updated = pd.to_datetime(df["updated_at"], errors="coerce")
    # colonnes dérivées, uniquement pour l'audit (le df d'origine n'est pas modifié)
    audited = df.assign(
        _age=((today - birth).dt.days / 365.25).round(1),
        _signup_minus_birth_days=(signup - birth).dt.days,
        _days_since_update=(today - updated).dt.days,
    )
    return (Suite(audited, "customers_bronze")
            # Complétude (clé) — BLOQUANT
            .expect_not_null("customer_id")
            # Unicité (clé) : les doublons sont corrigeables en silver
            .expect_unique("customer_id")
            # Validité du format de clé
            .expect_match_regex("customer_id", r"^C\d{6}$")
            # Complétude d'un attribut
            .expect_not_null("email", mostly=0.97)
            # Validité
            .expect_match_regex("email", EMAIL_RE, mostly=0.98)
            .expect_in_set("country", COUNTRIES, mostly=0.98)
            .expect_valid_past_date("birth_date", mostly=0.97)
            .expect_valid_past_date("signup_date")
            # Exactitude / vraisemblance : un client a entre 15 et 110 ans
            .expect_between("_age", low=15, high=110, mostly=0.97)
            # Cohérence inter-colonnes : inscription après la naissance
            .expect_between("_signup_minus_birth_days", low=0, mostly=0.97)
            # Fraîcheur : fiche mise à jour il y a moins d'un an
            .expect_between("_days_since_update", low=0, high=365, mostly=0.95))


def clean_customers(df: pd.DataFrame) -> pd.DataFrame:
    """Correction : dédoublonnage, normalisation, valeurs impossibles -> NULL."""
    df = df.copy()
    today = pd.Timestamp.today().normalize()

    # 1) Clé : lignes sans identifiant inexploitables, puis dédoublonnage (version la plus récente)
    df = df[df["customer_id"].notna()]
    df["_upd"] = pd.to_datetime(df["updated_at"], errors="coerce")
    df = (df.sort_values(["customer_id", "_upd"], na_position="first")
            .drop_duplicates("customer_id", keep="last")
            .drop(columns="_upd"))

    # 2) Pays : "fr " -> "FR" ; hors référentiel -> NULL
    country = df["country"].astype("string").str.strip().str.upper()
    df["country"] = country.where(country.isin(COUNTRIES), None)

    # 3) Email : normalisé en minuscules ; invalide -> NULL
    email = df["email"].astype("string").str.strip().str.lower()
    df["email"] = email.where(email.str.match(EMAIL_RE, na=False), None)

    # 4) Dates : impossibles (2031-02-30) ou futures -> NULL ; format ISO conservé
    for col in ("birth_date", "signup_date"):
        d = pd.to_datetime(df[col], errors="coerce")
        d = d.where(d <= today)
        df[col] = d.dt.strftime("%Y-%m-%d").where(d.notna(), None)

    df["consent_marketing"] = df["consent_marketing"].fillna(False).astype(bool)
    return df.reset_index(drop=True)


def pseudonymize_customers(df: pd.DataFrame, salt: str) -> pd.DataFrame:
    """RGPD : minimisation + pseudonymisation + généralisation.

    * nom, prénom, téléphone, ville : supprimés (inutiles pour l'usage analytique)
    * email : remplacé par un hash SHA-256 SALÉ (permet les jointures, pas la ré-identification
      directe ; le sel est un secret stocké dans une Variable Airflow, jamais dans le code)
    * date de naissance : généralisée en tranche d'âge
    ATTENTION : une donnée pseudonymisée reste une donnée personnelle au sens du RGPD.
    """
    if not salt:
        raise ValueError("Sel de pseudonymisation absent : refus de produire un hash non salé")
    today = pd.Timestamp.today().normalize()

    def _hash(email) -> str | None:
        if email is None or pd.isna(email):
            return None
        return hashlib.sha256(f"{salt}{str(email).strip().lower()}".encode()).hexdigest()

    birth = pd.to_datetime(df["birth_date"], errors="coerce")
    age = (today - birth).dt.days // 365.25
    bins = [0, 18, 25, 35, 45, 55, 65, 200]
    labels = ["<18", "18-24", "25-34", "35-44", "45-54", "55-64", "65+"]
    age_band = pd.cut(age, bins=bins, labels=labels, right=False).astype("string").fillna("inconnu")

    signup = pd.to_datetime(df["signup_date"], errors="coerce")

    out = pd.DataFrame({
        "customer_id": df["customer_id"].astype(str),       # identifiant technique interne (jointures)
        "email_hash": df["email"].map(_hash),                # pseudonymisé
        "country": df["country"],                            # quasi-identifiant peu discriminant
        "age_band": age_band.astype(str),                    # généralisé
        "signup_month": signup.dt.strftime("%Y-%m").where(signup.notna(), None),  # généralisé
        "consent_marketing": df["consent_marketing"].astype(bool),
        "updated_at": pd.to_datetime(df["updated_at"], errors="coerce"),
    })
    # first_name, last_name, phone, city, birth_date, email, signup_date : supprimés (minimisation)
    return out.reset_index(drop=True)


def check_no_pii(df: pd.DataFrame) -> None:
    """Garde-fou : échoue si une donnée directement identifiante subsiste en silver."""
    forbidden = {"first_name", "last_name", "email", "phone", "birth_date", "city"}
    leak = forbidden & set(df.columns)
    if leak:
        raise ValueError(f"Données personnelles non protégées en silver : {sorted(leak)}")
    sample = " ".join(map(str, df.head(200).to_numpy().ravel()))
    if re.search(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", sample):
        raise ValueError("Une adresse email en clair a été détectée en silver")


def k_anonymity(df: pd.DataFrame, quasi_ids: list[str], k: int = 5) -> dict:
    """Mesure la k-anonymat d'un jeu sur une liste de quasi-identifiants.

    Une ligne est « k-anonyme » si au moins k-1 autres lignes partagent exactement les mêmes
    valeurs de quasi-identifiants : on ne peut pas l'isoler en croisant ces colonnes avec une
    source externe. Retourne la taille de la plus petite classe et la part des lignes à risque.
    """
    n = len(df)
    if n == 0:
        return {"quasi_ids": quasi_ids, "k": k, "rows": 0, "n_classes": 0, "min_class_size": 0,
                "classes_below_k": 0, "rows_at_risk": 0, "pct_rows_at_risk": 0.0,
                "is_k_anonymous": True}
    # dropna=False : une valeur manquante forme aussi une classe (elle peut isoler quelqu'un)
    sizes = df.groupby(quasi_ids, dropna=False, observed=True).size()
    small = sizes[sizes < k]
    rows_at_risk = int(small.sum())
    return {
        "quasi_ids": quasi_ids,
        "k": k,
        "rows": n,
        "n_classes": int(len(sizes)),
        "min_class_size": int(sizes.min()),
        "classes_below_k": int(len(small)),
        "rows_at_risk": rows_at_risk,
        "pct_rows_at_risk": round(100 * rows_at_risk / n, 2),
        "is_k_anonymous": bool(sizes.min() >= k),
    }


# colonnes jamais partagées à l'extérieur : identifiants, pseudonymes, horodatages précis
_NOT_SHAREABLE = {"customer_id", "email_hash", "updated_at", "email", "first_name", "last_name",
                  "phone", "birth_date", "city", "signup_date"}


def anonymize_for_sharing(df: pd.DataFrame, quasi_ids: list[str], k: int = 5) -> pd.DataFrame:
    """Extrait partageable hors de l'entreprise : sans identifiant ni hash, puis
    suppression des classes de moins de k lignes (après généralisation en amont)."""
    out = df.drop(columns=[c for c in df.columns if c in _NOT_SHAREABLE])
    sizes = out.groupby(quasi_ids, dropna=False, observed=True)[quasi_ids[0]].transform("size")
    out = out[sizes >= k].reset_index(drop=True)
    log.info("anonymize_for_sharing : %s -> %s lignes (k=%s, %s supprimées)",
             len(df), len(out), k, len(df) - len(out))
    return out


# ============================================================================ Produits
def audit_products(df: pd.DataFrame) -> Suite:
    return (Suite(df, "products_bronze")
            .expect_not_null("product_id")
            .expect_unique("product_id")
            .expect_not_null("category", mostly=0.95)
            .expect_between("unit_price", low=0.01, mostly=0.98))


def merge_products(new: pd.DataFrame, current_path: Path) -> pd.DataFrame:
    """Upsert : on fusionne l'incrément avec l'état courant (idempotent)."""
    new = new.copy()
    new["category"] = new["category"].fillna("Inconnu").str.strip().str.capitalize()
    new = new[new["unit_price"] > 0]
    if current_path.exists():
        cur = pd.read_parquet(current_path)
        new = pd.concat([cur, new]).sort_values("updated_at").drop_duplicates("product_id", keep="last")
    return new.reset_index(drop=True)


# ============================================================================ CLI
def _main(argv: list[str]) -> None:
    logging.basicConfig(level=logging.INFO)
    run_date = argv[1] if len(argv) > 1 else date.today().isoformat()
    raw = pd.DataFrame(json.loads(paths.bronze_customers(run_date).read_text()))
    suite = audit_customers(raw)
    print(json.dumps(suite.report(), ensure_ascii=False, indent=2))
    silver = pseudonymize_customers(clean_customers(raw), salt="sel-de-demo")
    check_no_pii(silver)
    print(silver.head())


if __name__ == "__main__":
    _main(sys.argv)
