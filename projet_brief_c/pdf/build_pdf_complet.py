"""Génère le guide complet TP1 à TP5 + brief C + questions de soutenance."""
import sys
from datetime import date

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.fonts import addMapping
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

OUT = sys.argv[1]
import json as _json, os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
M = {m["application"]: m for m in _json.load(open(sys.argv[2], encoding="utf-8"))}
exec(open(_os.path.join(_HERE, "analyses.py"), encoding="utf-8").read())
F = "C:/Windows/Fonts/"
pdfmetrics.registerFont(TTFont("Arial", F + "arial.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Bold", F + "arialbd.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Italic", F + "ariali.ttf"))
pdfmetrics.registerFont(TTFont("Arial-BoldItalic", F + "arialbi.ttf"))
pdfmetrics.registerFont(TTFont("Consolas", F + "consola.ttf"))
pdfmetrics.registerFont(TTFont("Consolas-Bold", F + "consolab.ttf"))
addMapping("Arial", 0, 0, "Arial"); addMapping("Arial", 1, 0, "Arial-Bold")
addMapping("Arial", 0, 1, "Arial-Italic"); addMapping("Arial", 1, 1, "Arial-BoldItalic")
addMapping("Consolas", 0, 0, "Consolas"); addMapping("Consolas", 1, 0, "Consolas-Bold")
addMapping("Consolas", 0, 1, "Consolas"); addMapping("Consolas", 1, 1, "Consolas-Bold")

INK = colors.HexColor("#1f2933")
ACCENT = colors.HexColor("#1d4e89")
ACCENT2 = colors.HexColor("#2e7d5b")
MUTED = colors.HexColor("#5f6b7a")
CODE_BG = colors.HexColor("#f4f6f8")
CODE_BORDER = colors.HexColor("#d5dbe1")
NOTE_BG = colors.HexColor("#eef4fb")
WARN_BG = colors.HexColor("#fdf4e7")

S = {
    "title": ParagraphStyle("title", fontName="Arial-Bold", fontSize=26, leading=32, textColor=ACCENT,
                            alignment=TA_CENTER, spaceAfter=10),
    "subtitle": ParagraphStyle("subtitle", fontName="Arial", fontSize=13, leading=18, textColor=MUTED,
                               alignment=TA_CENTER, spaceAfter=6),
    "h1": ParagraphStyle("h1", keepWithNext=1, fontName="Arial-Bold", fontSize=19, leading=24, textColor=ACCENT,
                         spaceBefore=4, spaceAfter=10),
    "h2": ParagraphStyle("h2", keepWithNext=1, fontName="Arial-Bold", fontSize=14, leading=18, textColor=ACCENT,
                         spaceBefore=12, spaceAfter=6),
    "h3": ParagraphStyle("h3", keepWithNext=1, fontName="Arial-Bold", fontSize=11.5, leading=15, textColor=ACCENT2,
                         spaceBefore=9, spaceAfter=4),
    "body": ParagraphStyle("body", fontName="Arial", fontSize=10, leading=14.2, textColor=INK,
                           spaceAfter=5),
    "bullet": ParagraphStyle("bullet", fontName="Arial", fontSize=10, leading=14, textColor=INK,
                             leftIndent=14, bulletIndent=3, spaceAfter=2.5),
    "code": ParagraphStyle("code", fontName="Consolas", fontSize=7.9, leading=10.2, textColor=INK),
    "cell": ParagraphStyle("cell", fontName="Arial", fontSize=8.8, leading=11.5, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName="Arial-Bold", fontSize=8.8, leading=11.5, textColor=colors.white),
    "note": ParagraphStyle("note", fontName="Arial", fontSize=9.5, leading=13.5, textColor=INK),
    "toc": ParagraphStyle("toc", fontName="Arial", fontSize=11, leading=17, textColor=INK, leftIndent=10),
}

story = []


def esc(t: str) -> str:
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def P(text, style="body"):
    story.append(Paragraph(text, S[style]))


def H1(t): story.append(Paragraph(t, S["h1"]))
def H2(t): story.append(Paragraph(t, S["h2"]))
def H3(t): story.append(Paragraph(t, S["h3"]))


def BL(items):
    for it in items:
        story.append(Paragraph(it, S["bullet"], bulletText="•"))
    story.append(Spacer(1, 3))


def CODE(src: str, title: str | None = None):
    """Bloc de code sur fond gris, découpé en morceaux si trop long (pour pouvoir changer de page)."""
    lines = src.strip("\n").split("\n")
    chunks = [lines[i:i + 45] for i in range(0, len(lines), 45)]
    for n, chunk in enumerate(chunks):
        pre = Preformatted("\n".join(chunk), S["code"])
        rows = [[pre]]
        if title and n == 0:
            rows.insert(0, [Paragraph(f"<b>{esc(title)}</b>", ParagraphStyle(
                "ct", parent=S["cell"], fontName="Consolas-Bold", textColor=ACCENT))])
        t = Table(rows, colWidths=[17 * cm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), CODE_BG),
            ("BOX", (0, 0), (-1, -1), 0.6, CODE_BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        group = [t]
        # garder un titre (h2/h3) qui précède immédiatement le bloc sur la même page que le code
        while n == 0 and story and isinstance(story[-1], Paragraph) and \
                story[-1].style.name in ("h1", "h2", "h3"):
            group.insert(0, story.pop())
        story.append(KeepTogether(group))
    story.append(Spacer(1, 6))


def BOX(text, bg=NOTE_BG, border=ACCENT):
    t = Table([[Paragraph(text, S["note"])]], colWidths=[17 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("LINEBEFORE", (0, 0), (0, -1), 3, border),
        ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(t)
    story.append(Spacer(1, 7))


def TABLE(header, rows, widths):
    data = [[Paragraph(h, S["cellb"]) for h in header]]
    data += [[Paragraph(str(c), S["cell"]) for c in r] for r in rows]
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
        ("GRID", (0, 0), (-1, -1), 0.4, CODE_BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for i in range(1, len(data)):
        if i % 2 == 0:
            style.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f7f9fb")))
    t.setStyle(TableStyle(style))
    group = [t]
    while story and isinstance(story[-1], Paragraph) and story[-1].style.name in ("h1", "h2", "h3"):
        group.insert(0, story.pop())
    story.append(KeepTogether(group) if len(group) > 1 else t)
    story.append(Spacer(1, 8))


# =================================================================================== COUVERTURE
story.append(Spacer(1, 5 * cm))
P("DE-LAB · ShopFlow", "subtitle")
P("Pipeline de données ShopFlow<br/>TP 1 à 5 et projet FinOps", "title")
story.append(Spacer(1, 0.4 * cm))
P("Explication des TP, du code et des mesures, et questions de soutenance", "subtitle")
story.append(Spacer(1, 0.3 * cm))
P("M2 DIA · Module Data engineering · Jours 1 à 3", "subtitle")
story.append(Spacer(1, 4 * cm))
P(f"Document généré le {date.today().strftime('%d/%m/%Y')}", "subtitle")
story.append(PageBreak())

# =================================================================================== SOMMAIRE
H1("Sommaire")
for line in [
    "<b>1.</b> Vue d'ensemble : la plateforme et l'architecture médaillon",
    "<b>Repères du cours</b> : concepts, Airflow 3, ressources Spark, observabilité",
    "<b>2.</b> TP 1 : Collecte multi-sources robuste",
    "&nbsp;&nbsp;&nbsp;&nbsp;2.1 Concepts · 2.2 <font face='Consolas'>get_with_retry</font> · "
    "2.3 <font face='Consolas'>fetch_customers</font> · 2.4 <font face='Consolas'>extract_products</font>",
    "&nbsp;&nbsp;&nbsp;&nbsp;2.5 Écriture atomique · 2.6 Résultats · 2.7 Réponses de réflexion",
    "<b>3.</b> TP 2 : Qualité des données et conformité RGPD",
    "&nbsp;&nbsp;&nbsp;&nbsp;3.1 Concepts · 3.2 <font face='Consolas'>audit_customers</font> · "
    "3.3 <font face='Consolas'>clean_customers</font>",
    "&nbsp;&nbsp;&nbsp;&nbsp;3.4 <font face='Consolas'>pseudonymize_customers</font> · "
    "3.5 k-anonymat · 3.6 Résultats · 3.7 Réponses RGPD",
    "<b>4.</b> TP 3 : Orchestrer le pipeline avec Airflow",
    "<b>5.</b> TP 4 : Spark et gestion des ressources (mesures des 4 profils)",
    "<b>6.</b> TP 5 : Observabilité avec Prometheus et Grafana",
    "<b>7.</b> Le projet : brief C, pilotage FinOps",
    "<b>8.</b> Questions possibles en soutenance (orchestration, observabilité, Spark, RGPD)",
    "<b>9.</b> Fiche catalogue <font face='Consolas'>silver/customers</font>",
    "<b>10.</b> Aide-mémoire : commandes pour rejouer les TP",
]:
    P(line, "toc")
story.append(PageBreak())

# =================================================================================== 1. VUE D'ENSEMBLE
H1("1. Vue d'ensemble")
P("ShopFlow est une entreprise de e-commerce fictive qui alimente chaque jour un entrepôt de "
  "données à partir de <b>trois sources</b> aux contraintes très différentes. Les TP 1 et 2 "
  "couvrent les deux premières étapes du pipeline : <b>collecter</b> les données brutes de façon "
  "fiable, puis les <b>contrôler, corriger et protéger</b> avant de les rendre disponibles.")
TABLE(["Source", "Accès", "Contraintes", "Traitée dans"], [
    ["CRM clients", "API REST <font face='Consolas'>http://mock-api:8000</font>",
     "OAuth2, pagination, 429 (rate limit), 500 aléatoires", "TP1 partie A, TP2"],
    ["Catalogue produits", "PostgreSQL <font face='Consolas'>shop.products</font>",
     "Extraction incrémentale sur <font face='Consolas'>updated_at</font>", "TP1 partie B"],
    ["Commandes", "Fichiers CSV dans <font face='Consolas'>data/bronze/orders</font>",
     "Volumétrie (millions de lignes), dépôt asynchrone", "Spark (TP4)"],
], [3.2, 4.4, 5.6, 3.8])

H2("L'architecture médaillon")
P("Les données sont rangées en trois couches dans <font face='Consolas'>/opt/data</font> "
  "(voir <font face='Consolas'>dags/shopflow_lib/paths.py</font>) :")
TABLE(["Couche", "Contenu", "Règle"], [
    ["<b>Bronze</b>", "Données brutes, telles que reçues, partitionnées par date "
     "(<font face='Consolas'>dt=2026-12-07</font>)", "On n'y modifie jamais rien : c'est la preuve de ce "
     "qu'on a reçu, et on peut tout recalculer à partir d'elle."],
    ["<b>Silver</b>", "Données nettoyées, dédoublonnées, conformes, pseudonymisées",
     "Aucune donnée personnelle directe (vérifié par <font face='Consolas'>check_no_pii</font>)."],
    ["<b>Gold</b>", "Agrégats et modèle en étoile prêts pour la BI / l'IA", "Construit par Spark (TP4)."],
], [2.2, 7, 7.8])
BOX("<b>Fil conducteur.</b> TP1 = écrire en <b>bronze</b> de façon robuste (l'API peut échouer, la base "
    "grossit, un fichier ne doit jamais être à moitié écrit). TP2 = passer de bronze à <b>silver</b> "
    "en mesurant la qualité, en corrigeant, et en appliquant le RGPD.")

H2("Les fichiers concernés")
TABLE(["Fichier", "Rôle"], [
    ["<font face='Consolas'>dags/shopflow_lib/extract.py</font>", "TP1 : extraction API + PostgreSQL, écriture bronze"],
    ["<font face='Consolas'>dags/shopflow_lib/quality.py</font>", "TP2 : audit qualité, nettoyage, pseudonymisation, k-anonymat"],
    ["<font face='Consolas'>dags/shopflow_lib/paths.py</font>", "Chemins du lac de données (bronze / silver / gold / reports)"],
    ["<font face='Consolas'>dags/shopflow_pipeline.py</font>", "DAG Airflow qui orchestre ces fonctions (TP3)"],
    ["<font face='Consolas'>docker/mock-api/server.py</font>", "L'API CRM simulée (pannes, rate limit, données sales)"],
    ["<font face='Consolas'>config/postgres/init.sql</font>", "Création de <font face='Consolas'>shop.products</font> "
     "et de <font face='Consolas'>shop_simulate_updates(n)</font>"],
], [6.5, 10.5])
story.append(PageBreak())

exec(open(_os.path.join(_HERE, "pdf_cours.py"), encoding="utf-8").read())
# =================================================================================== 2. TP1
H1("2. TP 1 : Collecte multi-sources robuste")
P("<b>Compétence visée :</b> C1.7 (agréger différentes sources de données). "
  "<b>Fichier :</b> <font face='Consolas'>dags/shopflow_lib/extract.py</font>.")
P("Objectif : consommer une <b>API OAuth2 paginée</b> en gérant les erreurs <b>429</b> et <b>5xx</b> "
  "(relances avec attente), extraire <b>PostgreSQL de façon incrémentale</b>, et écrire en bronze de "
  "façon <b>atomique</b>.")

H2("2.1 Les concepts à comprendre")
H3("OAuth2 « client_credentials »")
P("C'est le flux OAuth2 entre deux machines (pas d'utilisateur humain). Le programme envoie son "
  "<font face='Consolas'>client_id</font> et son <font face='Consolas'>client_secret</font> à "
  "<font face='Consolas'>POST /oauth/token</font> et reçoit un <b>jeton d'accès</b> (Bearer token) "
  "valable peu de temps (300 s ici). Chaque appel suivant porte l'en-tête "
  "<font face='Consolas'>Authorization: Bearer &lt;jeton&gt;</font>. Quand le jeton expire, l'API répond "
  "<b>401</b> : il faut en redemander un.")
P("La fonction fournie <font face='Consolas'>get_token</font> fait cet échange :")
CODE('''
def get_token(session, base_url, client_id, client_secret) -> str:
    resp = session.post(f"{base_url}/oauth/token", timeout=10, data={
        "grant_type": "client_credentials", "client_id": client_id, "client_secret": client_secret})
    resp.raise_for_status()               # lève une exception si l'API refuse (401, 400...)
    return resp.json()["access_token"]
''')
H3("Pagination")
P("L'API ne renvoie pas 20 000 clients d'un coup : elle les découpe en <b>pages</b> de "
  "<font face='Consolas'>page_size</font> lignes. Chaque réponse contient les données "
  "(<font face='Consolas'>data</font>) et un champ <font face='Consolas'>next</font> qui donne l'adresse "
  "de la page suivante, ou <font face='Consolas'>null</font> à la dernière page :")
CODE('''
{"data": [...500 clients...], "page": 1, "page_size": 500, "total_pages": 41,
 "total": 20100, "next": "/customers?page=2&page_size=500"}
''')
H3("Codes HTTP et stratégie de relance")
TABLE(["Code", "Signification", "Bonne réaction"], [
    ["200", "Succès", "Lire le JSON"],
    ["401", "Non autorisé (jeton expiré / invalide)", "Redemander un jeton <b>une fois</b>, puis réessayer"],
    ["429", "Too Many Requests : vous appelez trop vite", "Attendre la durée de l'en-tête "
     "<font face='Consolas'>Retry-After</font> (le serveur dit lui-même quand revenir)"],
    ["5xx", "Erreur côté serveur, souvent passagère", "Relancer avec un <b>backoff exponentiel + jitter</b>"],
    ["autre 4xx", "Requête invalide (400, 403, 404...)", "Échouer tout de suite : réessayer ne changera rien"],
], [1.6, 6.4, 9])
H3("Backoff exponentiel avec jitter")
P("Après un échec, on attend avant de réessayer, et on attend <b>de plus en plus longtemps</b> : "
  "0,5 s, 1 s, 2 s, 4 s… (on double à chaque fois) avec un <b>plafond</b> de 30 s. Cela laisse au serveur "
  "le temps de se rétablir au lieu de le surcharger.")
P("Le <b>jitter</b> ajoute une part de hasard à l'attente. Sans lui, si 100 clients tombent en erreur "
  "au même instant, ils réessaient tous exactement au même instant et recréent la panne "
  "(<i>thundering herd</i>, « troupeau qui charge »). Avec le jitter, leurs relances s'étalent.")
H3("Extraction incrémentale et watermark")
P("Au lieu de relire toute la table à chaque exécution (<i>full load</i>), on ne lit que les lignes "
  "modifiées depuis la dernière fois. Le <b>watermark</b> (« ligne de flottaison ») est la plus grande "
  "valeur de <font face='Consolas'>updated_at</font> vue lors du passage précédent. Le DAG Airflow le "
  "mémorise dans la Variable <font face='Consolas'>products_watermark</font>.")
H3("Écriture atomique")
P("Une opération est <b>atomique</b> si elle se fait entièrement ou pas du tout. On écrit d'abord dans un "
  "fichier temporaire <font face='Consolas'>.tmp</font>, puis on le <b>renomme</b> : le renommage est "
  "instantané pour le système de fichiers, donc personne ne voit jamais un fichier à moitié écrit.")
# ---------------------------------------------------------------- 2.2 get_with_retry
H2("2.2 get_with_retry : un GET robuste")
P("C'est le cœur du TP1. La fonction reçoit la session HTTP, l'URL, les paramètres, un dictionnaire "
  "<font face='Consolas'>auth</font> qui contient le jeton courant, l'objet de statistiques, le nombre "
  "maximal de relances et une fonction <font face='Consolas'>refresh_token</font> pour obtenir un nouveau "
  "jeton. Elle tourne dans une boucle <font face='Consolas'>while True</font> jusqu'à réussir ou abandonner.")

H3("Bloc 1 : initialisation et appel HTTP")
CODE('''
refreshed = False          # on ne rafraîchit le jeton qu'une seule fois
attempt = 0                # nombre de relances déjà effectuées (429 + 5xx + erreurs réseau)
while True:
    stats.calls += 1
    try:
        resp = session.get(url, params=params, timeout=30,
                           headers={"Authorization": f"Bearer {auth['token']}"})
    except (requests.ConnectionError, requests.Timeout) as exc:
        # Erreur réseau transitoire : même traitement qu'un 5xx
        resp, status = None, None
        err = exc
    else:
        status = resp.status_code
''', "extract.py · get_with_retry (1/5)")
BL([
    "<font face='Consolas'>refreshed</font> évite une boucle infinie : si le jeton tout neuf est "
    "encore refusé, c'est que les identifiants sont faux, inutile de recommencer.",
    "<font face='Consolas'>attempt</font> compte les relances pour respecter "
    "<font face='Consolas'>max_retries</font> (6 par défaut).",
    "<font face='Consolas'>stats.calls += 1</font> : chaque tentative est un appel réel, on la compte "
    "(ces compteurs partent ensuite vers Prometheus, TP5).",
    "<font face='Consolas'>timeout=30</font> : sans timeout, un serveur qui ne répond pas bloquerait le "
    "programme pour toujours.",
    "Le jeton est lu dans <font face='Consolas'>auth['token']</font> <b>à chaque tour</b> : après un "
    "refresh, le tour suivant utilise donc le nouveau jeton.",
    "Une coupure réseau ou un timeout ne renvoie pas de réponse : on met "
    "<font face='Consolas'>status = None</font> et on garde l'exception dans "
    "<font face='Consolas'>err</font> pour la traiter comme une erreur passagère.",
])

H3("Bloc 2 : succès et jeton expiré (200, 401)")
CODE('''
    if status == 200:
        return resp.json()

    if status == 401:
        if refresh_token is None or refreshed:
            resp.raise_for_status()
        log.info("401 sur %s : rafraîchissement du jeton", url)
        auth["token"] = refresh_token()
        stats.token_refresh += 1
        refreshed = True
        continue
''', "extract.py · get_with_retry (2/5)")
BL([
    "<b>200</b> : on renvoie directement le JSON décodé.",
    "<b>401</b> : on appelle <font face='Consolas'>refresh_token()</font> et on écrit le nouveau jeton "
    "<b>dans le dictionnaire partagé</b> <font face='Consolas'>auth</font>. Comme "
    "<font face='Consolas'>fetch_customers</font> passe le même dictionnaire à chaque page, les pages "
    "suivantes profitent aussi du nouveau jeton.",
    "<font face='Consolas'>continue</font> relance immédiatement, sans attendre et sans consommer une "
    "relance : un jeton expiré n'est pas une panne.",
    "Deuxième 401 consécutif, ou pas de fonction de refresh : "
    "<font face='Consolas'>raise_for_status()</font> lève une exception <font face='Consolas'>HTTPError</font>.",
])

H3("Bloc 3 : erreur du client (autres 4xx)")
CODE('''
    if status is not None and 400 <= status < 500 and status != 429:
        log.error("Erreur client %s sur %s : %s", status, url, resp.text[:200])
        resp.raise_for_status()
''', "extract.py · get_with_retry (3/5)")
P("Un 400, 403 ou 404 signifie que <b>notre requête</b> est mauvaise (mauvais paramètre, mauvaise URL, "
  "droits insuffisants). Réessayer donnerait le même résultat : on échoue tout de suite en journalisant "
  "le début de la réponse pour faciliter le diagnostic. Le 429 est exclu car c'est un cas particulier "
  "qui, lui, se résout en attendant.")

H3("Bloc 4 : budget de relances")
CODE('''
    if attempt >= max_retries:
        if resp is not None:
            resp.raise_for_status()
        raise err
    attempt += 1
''', "extract.py · get_with_retry (4/5)")
P("On arrive ici uniquement pour un 429, un 5xx ou une erreur réseau. Si on a déjà fait "
  "<font face='Consolas'>max_retries</font> relances, on abandonne en levant l'erreur (HTTP s'il y a une "
  "réponse, sinon l'exception réseau). Ne jamais relancer indéfiniment : une panne durable doit faire "
  "échouer la tâche, pour qu'Airflow la signale et la relance plus tard.")

H3("Bloc 5 : calcul de l'attente (429 ou backoff)")
CODE('''
    if status == 429:
        stats.retries_429 += 1
        retry_after = resp.headers.get("Retry-After", "1")
        try:
            wait = float(retry_after)
        except ValueError:   # Retry-After peut aussi être une date HTTP : on reste prudent
            wait = 1.0
        log.warning("429 (rate limit) : attente %.1fs (relance %d/%d)", wait, attempt, max_retries)
    else:
        stats.retries_5xx += 1
        # backoff exponentiel 0,5 s, 1 s, 2 s... plafonné à 30 s, + "full jitter"
        base = min(30.0, 0.5 * 2 ** (attempt - 1))
        wait = random.uniform(base / 2, base)
        log.warning("%s sur %s : backoff %.2fs (relance %d/%d)",
                    status or type(err).__name__, url, wait, attempt, max_retries)
    time.sleep(wait)
''', "extract.py · get_with_retry (5/5)")
BL([
    "<b>429</b> : le serveur indique lui-même le délai dans <font face='Consolas'>Retry-After</font> "
    "(1 s pour l'API simulée). On le respecte. La norme HTTP autorise aussi une date à la place d'un "
    "nombre : dans ce cas, on attend 1 s par prudence.",
    "<b>5xx / réseau</b> : <font face='Consolas'>0.5 * 2 ** (attempt - 1)</font> donne 0,5 ; 1 ; 2 ; 4 ; "
    "8 ; 16 s pour les relances 1 à 6, et <font face='Consolas'>min(30.0, ...)</font> plafonne à 30 s.",
    "<font face='Consolas'>random.uniform(base / 2, base)</font> est le <b>jitter</b> : au lieu d'attendre "
    "exactement 2 s, on attend entre 1 et 2 s au hasard.",
    "Les compteurs <font face='Consolas'>retries_429</font> et <font face='Consolas'>retries_5xx</font> "
    "permettent de superviser la santé de l'API.",
    "Après <font face='Consolas'>time.sleep(wait)</font>, la boucle reprend au début et retente l'appel.",
])
BOX("<b>À retenir.</b> On classe les erreurs en deux familles : <b>transitoires</b> (429, 5xx, réseau : "
    "on réessaie en attendant) et <b>définitives</b> (autres 4xx : on échoue tout de suite). Le 401 est "
    "un cas à part : on change de jeton, une seule fois.")
# ---------------------------------------------------------------- 2.3 fetch_customers
H2("2.3 fetch_customers : la boucle de pagination")
CODE('''
def fetch_customers(base_url, client_id, client_secret, page_size=500, updated_since=None):
    stats = ApiStats()
    rows: list[dict] = []
    with requests.Session() as session:
        refresh = lambda: get_token(session, base_url, client_id, client_secret)
        auth = {"token": refresh()}
        url: str | None = f"{base_url}/customers"
        params: dict = {"page": 1, "page_size": page_size}
        while url is not None:
            # updated_since n'est pas recopié dans `next` par l'API : on le repasse à chaque page
            if updated_since:
                params["updated_since"] = updated_since
            payload = get_with_retry(session, url, params, auth, stats, refresh_token=refresh)
            rows.extend(payload["data"])
            log.info("page %s/%s : %s lignes (cumul %s)", payload.get("page"),
                     payload.get("total_pages"), len(payload["data"]), len(rows))
            nxt = payload.get("next")
            # `next` est un chemin relatif contenant déjà page et page_size
            url = f"{base_url}{nxt}" if nxt else None
            params = {}
    return rows, stats
''', "extract.py · fetch_customers")
BL([
    "<font face='Consolas'>requests.Session()</font> réutilise la même connexion TCP pour toutes les pages : "
    "c'est plus rapide qu'ouvrir une connexion par appel. Le <font face='Consolas'>with</font> la ferme "
    "proprement à la fin, même en cas d'erreur.",
    "<font face='Consolas'>refresh</font> est une petite fonction (lambda) qui redemande un jeton. On la "
    "passe à <font face='Consolas'>get_with_retry</font>, qui l'appelle sur un 401.",
    "<font face='Consolas'>auth = {\"token\": ...}</font> est un <b>dictionnaire</b> (objet modifiable) : "
    "quand <font face='Consolas'>get_with_retry</font> y remplace le jeton, le changement est visible ici "
    "aussi. Une simple chaîne de caractères ne le permettrait pas.",
    "La première page est demandée avec <font face='Consolas'>page=1&amp;page_size=500</font>.",
    "<font face='Consolas'>rows.extend(payload[\"data\"])</font> ajoute les clients de la page à la liste totale.",
    "L'API renvoie <font face='Consolas'>next</font> sous forme de chemin <b>relatif</b> "
    "(<font face='Consolas'>/customers?page=2&amp;page_size=500</font>) : on le colle derrière "
    "<font face='Consolas'>base_url</font>. Comme ce chemin contient déjà page et page_size, on vide "
    "<font face='Consolas'>params</font> pour ne pas les envoyer en double.",
    "La boucle s'arrête quand <font face='Consolas'>next</font> vaut <font face='Consolas'>None</font> "
    "(dernière page).",
])
BOX("<b>Piège repéré.</b> En lisant <font face='Consolas'>docker/mock-api/server.py</font>, on voit que le lien "
    "<font face='Consolas'>next</font> ne recopie <b>pas</b> le filtre <font face='Consolas'>updated_since</font>. "
    "Si on suivait <font face='Consolas'>next</font> naïvement, seule la page 1 serait filtrée et les pages "
    "suivantes ramèneraient toute la base. On remet donc le filtre à chaque tour de boucle.", WARN_BG,
    colors.HexColor("#c77c1a"))

# ---------------------------------------------------------------- 2.4 extract_products
H2("2.4 extract_products : extraction incrémentale PostgreSQL")
CODE('''
def extract_products(engine, watermark: str | None) -> pd.DataFrame:
    from sqlalchemy import text

    cols = "product_id, name, category, unit_price, active, updated_at"
    if watermark is None:
        # Full load
        query = text(f"SELECT {cols} FROM products ORDER BY updated_at, product_id")
        params: dict = {}
    else:
        # Incrémental : valeur passée en paramètre lié, jamais concaténée dans le SQL
        query = text(f"SELECT {cols} FROM products "
                     "WHERE updated_at > CAST(:watermark AS TIMESTAMP) "
                     "ORDER BY updated_at, product_id")
        params = {"watermark": str(watermark)}

    with engine.connect() as conn:
        df = pd.read_sql(query, conn, params=params)
    log.info("%s produits extraits (watermark=%s)", len(df), watermark)
    df["unit_price"] = df["unit_price"].astype(float)
    return df
''', "extract.py · extract_products")
BL([
    "<b>Sans watermark</b> (premier passage) : <i>full load</i>, on lit toute la table.",
    "<b>Avec watermark</b> : seulement <font face='Consolas'>updated_at &gt; :watermark</font>, c'est-à-dire "
    "les produits créés ou modifiés depuis le dernier passage.",
    "<font face='Consolas'>:watermark</font> est un <b>paramètre lié</b> : SQLAlchemy envoie la valeur à "
    "PostgreSQL <b>séparément</b> du texte SQL. La valeur ne peut donc jamais être interprétée comme du "
    "code SQL : c'est la protection contre l'<b>injection SQL</b>.",
    "Le f-string <font face='Consolas'>{cols}</font> est sans danger : il ne contient qu'une constante écrite "
    "dans le code, jamais une donnée venant de l'extérieur.",
    "<font face='Consolas'>CAST(... AS TIMESTAMP)</font> convertit explicitement le texte en date, ce qui "
    "fait aussi échouer proprement toute valeur qui n'est pas une date.",
    "<font face='Consolas'>ORDER BY updated_at, product_id</font> donne un ordre stable et reproductible.",
    "<font face='Consolas'>with engine.connect()</font> rend la connexion au pool à la fin.",
    "<font face='Consolas'>unit_price</font> est un <font face='Consolas'>NUMERIC</font> en base, lu comme "
    "<font face='Consolas'>Decimal</font> en Python : on le convertit en <font face='Consolas'>float</font> "
    "pour Parquet et Spark.",
])
CODE('''
# DANGEREUX : ne jamais faire ça
text(f"SELECT * FROM products WHERE updated_at > '{watermark}'")
# si watermark = "2020-01-01'; DROP TABLE products;--" -> la table est supprimée
''', "Contre-exemple : injection SQL")
P("Côté DAG, après l'extraction, le nouveau watermark est le maximum de "
  "<font face='Consolas'>updated_at</font> des lignes lues "
  "(<font face='Consolas'>shopflow_pipeline.py</font>, ligne 132), enregistré seulement si la suite du "
  "traitement réussit.")

# ---------------------------------------------------------------- 2.5 atomic
H2("2.5 Écriture atomique en bronze")
CODE('''
def save_json(rows: list[dict], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)   # crée bronze/customers/dt=.../
    tmp = path.with_suffix(".tmp")                    # customers.tmp à côté de customers.json
    tmp.write_text(json.dumps(rows, ensure_ascii=False))
    tmp.replace(path)                                 # renommage atomique
    return path

def save_parquet(df: pd.DataFrame, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    df.to_parquet(tmp, index=False, coerce_timestamps="us", allow_truncated_timestamps=True)
    tmp.replace(path)
    return path
''', "extract.py · fonctions fournies")
BL([
    "Le fichier est écrit en entier sous un nom temporaire, puis <font face='Consolas'>replace()</font> le "
    "renomme. Sur un même système de fichiers, ce renommage est <b>atomique</b> : un lecteur voit soit "
    "l'ancien fichier, soit le nouveau complet, jamais un fichier tronqué.",
    "Si le programme plante pendant l'écriture, il ne reste qu'un <font face='Consolas'>.tmp</font> orphelin ; "
    "le fichier final, lui, n'est pas corrompu.",
    "Réexécuter la tâche réécrit le même fichier de la même partition : l'écriture est <b>idempotente</b>.",
    "<font face='Consolas'>coerce_timestamps=\"us\"</font> : pandas écrit par défaut les dates en "
    "nanosecondes, que Spark ne sait pas lire. On force les microsecondes.",
    "<font face='Consolas'>ensure_ascii=False</font> garde les accents lisibles (« Léa » au lieu de "
    "<font face='Consolas'>L\\u00e9a</font>).",
])
# ---------------------------------------------------------------- 2.6 résultats
H2("2.6 Résultats obtenus")
TABLE(["Source", "Volume collecté", "Durée", "Appels / relances"], [
    ["API CRM (customers)", "20 100 lignes, 41 pages de 500", "≈ 9 s",
     "43 appels : 41 pages + 1 relance 429 + 1 relance 500 ; 0 refresh de jeton"],
    ["PostgreSQL, full load", "500 produits", "&lt; 1 s", "—"],
    ["PostgreSQL, incrémental", "0 ligne, puis 20 après <font face='Consolas'>shop_simulate_updates(20)</font>",
     "&lt; 1 s", "—"],
], [4, 5, 1.8, 6.2])
BL([
    "<b>Combien de clients attendre ?</b> <font face='Consolas'>/health</font> annonce 20 100, mais ce "
    "total inclut <b>100 doublons exacts</b> (un client sur 200 renvoyé deux fois). Il y a donc "
    "<b>20 000 clients uniques</b> : la déduplication se fait en silver (TP2).",
    "<b>Relancer 10 fois la commande curl</b> : certaines réponses sont des 429 (environ 10 %) ou des 500 "
    "(environ 3 %). C'est voulu : l'API simule un service réel instable.",
    "<b>Test d'injection</b> : un watermark piégé "
    "(<font face='Consolas'>\"2020-01-01; DROP TABLE products;--\"</font>) est rejeté par PostgreSQL "
    "comme timestamp invalide, sans être exécuté.",
])

H2("2.7 Réponses aux questions de réflexion (partie C)")
H3("1. Pourquoi écrire un .tmp avant de renommer ?")
P("Pour l'<b>atomicité</b> (voir 2.5). Sans cela, un lecteur (Spark, la tâche Airflow suivante) "
  "pourrait lire un fichier à moitié écrit et produire des résultats faux sans aucune erreur visible.")
H3("2. Full load ou incrémental ?")
TABLE(["", "Full load", "Incrémental"], [
    ["Avantages", "Simple ; toujours cohérent avec la source ; voit les suppressions",
     "Léger et rapide ; charge faible sur la source ; adapté aux grosses tables"],
    ["Risques", "Coûteux en volume et en temps ; charge la base source",
     "Dépend d'un <font face='Consolas'>updated_at</font> fiable et toujours mis à jour ; "
     "<b>ne voit pas les suppressions</b>"],
], [2.6, 7.2, 7.2])
P("<b>Ligne supprimée dans la source :</b> une extraction incrémentale ne lit que les lignes "
  "<i>présentes</i> et modifiées, donc la suppression passe inaperçue et la ligne reste en aval. "
  "Solutions : <b>suppression logique</b> (colonne <font face='Consolas'>active = false</font>, qui met "
  "à jour <font face='Consolas'>updated_at</font>), <b>CDC</b> (Change Data Capture, ex. Debezium, qui lit "
  "le journal de la base), ou un <b>full load périodique</b> de réconciliation.")
P("<b>Limite du <font face='Consolas'>&gt;</font> strict :</b> si une ligne est modifiée avec exactement le "
  "même <font face='Consolas'>updated_at</font> que le watermark, elle peut être manquée. Variante plus sûre : "
  "<font face='Consolas'>&gt;=</font> puis dédoublonnage, ce que fait <font face='Consolas'>merge_products</font> "
  "en silver.")
H3("3. Où ne pas écrire client_secret ?")
BL([
    "<b>Jamais</b> dans le code, dans git, dans les logs, dans une URL, ni dans le nom d'un fichier.",
    "Le stocker dans une <b>variable d'environnement</b>, une <b>Connection Airflow</b> ou un "
    "<b>gestionnaire de secrets</b> (HashiCorp Vault, AWS Secrets Manager, Azure Key Vault…).",
    "Remarque : la fonction <font face='Consolas'>_main</font> fournie contient encore le secret en dur : "
    "c'est justement le contre-exemple à corriger.",
])
H3("4. Quand utiliser Apache NiFi plutôt qu'un script Python ?")
P("NiFi est un outil graphique de gestion de <b>flux continus</b> : nombreuses sources hétérogènes, "
  "routage, transformations légères, <b>traçabilité</b> de chaque donnée (provenance) et "
  "<b>contre-pression</b> intégrée (ralentir les sources quand la destination sature). Il convient "
  "quand les flux sont nombreux et doivent être gérés par des non-développeurs. Un script Python reste "
  "préférable pour une logique métier précise, testée unitairement et versionnée dans git.")
story.append(PageBreak())

# =================================================================================== 3. TP2
H1("3. TP 2 : Qualité des données et conformité RGPD")
P("<b>Compétences visées :</b> C1.7 (respect du RGPD), C1.8 (anomalies, valeurs manquantes). "
  "<b>Fichier :</b> <font face='Consolas'>dags/shopflow_lib/quality.py</font>.")
P("Objectif : <b>mesurer</b> la qualité des clients bruts, les <b>corriger</b>, puis les <b>protéger</b> "
  "(minimisation, pseudonymisation, généralisation) avant de les écrire en silver, et savoir produire un "
  "extrait <b>anonyme</b> partageable.")

H2("3.1 Les concepts à comprendre")
H3("Les dimensions de la qualité")
TABLE(["Dimension", "Question posée", "Exemple sur les clients"], [
    ["Complétude", "La valeur est-elle renseignée ?", "<font face='Consolas'>email</font> non nul"],
    ["Unicité", "Chaque entité apparaît-elle une seule fois ?", "<font face='Consolas'>customer_id</font> unique"],
    ["Validité", "La valeur respecte-t-elle le format attendu ?", "email conforme à une regex, pays dans la liste"],
    ["Exactitude", "La valeur est-elle vraisemblable ?", "âge entre 15 et 110 ans"],
    ["Cohérence", "Les colonnes sont-elles compatibles entre elles ?", "inscription après la naissance"],
    ["Fraîcheur", "La donnée est-elle récente ?", "fiche mise à jour depuis moins d'un an"],
], [3, 6.5, 7.5])
H3("Le framework Suite et le paramètre mostly")
P("Le fichier fournit une classe <font face='Consolas'>Suite</font> qui imite <b>Great Expectations</b>. "
  "Chaque méthode <font face='Consolas'>expect_...</font> calcule un masque booléen (vrai = ligne "
  "correcte) et enregistre un <font face='Consolas'>Result</font> : ratio de lignes correctes, nombre "
  "d'anomalies et un échantillon de 5 valeurs fautives.")
P("<font face='Consolas'>mostly</font> est le <b>seuil de tolérance</b> : "
  "<font face='Consolas'>mostly=0.98</font> signifie « le contrôle passe si au moins 98 % des lignes sont "
  "correctes ». <font face='Consolas'>1.0</font> = aucune tolérance.")
CODE('''
def _record(self, name, col, ok_mask, mostly):
    ratio = float(ok_mask.mean())                 # part des lignes correctes (True = 1)
    bad = self.df.loc[~ok_mask, col]              # ~ inverse le masque : lignes fautives
    self.results.append(Result(name, col, ratio >= mostly, round(ratio, 5), mostly,
                               int((~ok_mask).sum()), bad.head(5).astype(str).tolist()))
    return self                                   # permet d'enchaîner .expect_a().expect_b()
''', "quality.py · Suite._record (fourni)")
P("Comme chaque méthode renvoie <font face='Consolas'>self</font>, on peut <b>enchaîner</b> les appels "
  "(<i>fluent interface</i>), ce qu'utilise <font face='Consolas'>audit_customers</font>.")
H3("Vocabulaire RGPD")
TABLE(["Terme", "Définition"], [
    ["Identifiant direct", "Désigne une personne à lui seul : nom + prénom, email, téléphone."],
    ["Quasi-identifiant", "Inoffensif seul, identifiant une fois croisé avec d'autres : pays, âge, "
     "ville, date d'inscription. (87 % des Américains sont identifiables par code postal + sexe + date "
     "de naissance.)"],
    ["Minimisation", "Ne garder que les données nécessaires à la finalité (art. 5.1.c du RGPD)."],
    ["Pseudonymisation", "Remplacer l'identifiant par un code (hash) : réversible pour qui détient le "
     "secret, donc <b>toujours une donnée personnelle</b>."],
    ["Généralisation", "Rendre une valeur moins précise : date de naissance → tranche d'âge."],
    ["Anonymisation", "Rendre la ré-identification impossible, de façon irréversible : la donnée sort "
     "du champ du RGPD."],
    ["k-anonymat", "Chaque combinaison de quasi-identifiants est partagée par au moins k personnes."],
], [3.6, 13.4])
# ---------------------------------------------------------------- 3.2 audit
H2("3.2 audit_customers : mesurer sans corriger")
CODE('''
def audit_customers(df: pd.DataFrame) -> Suite:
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
            .expect_not_null("customer_id")                          # complétude (clé) BLOQUANT
            .expect_unique("customer_id")                            # unicité
            .expect_match_regex("customer_id", r"^C\\d{6}$")          # validité du format de clé
            .expect_not_null("email", mostly=0.97)                   # complétude
            .expect_match_regex("email", EMAIL_RE, mostly=0.98)      # validité
            .expect_in_set("country", COUNTRIES, mostly=0.98)        # validité
            .expect_valid_past_date("birth_date", mostly=0.97)       # validité
            .expect_valid_past_date("signup_date")
            .expect_between("_age", low=15, high=110, mostly=0.97)   # exactitude
            .expect_between("_signup_minus_birth_days", low=0, mostly=0.97)  # cohérence
            .expect_between("_days_since_update", low=0, high=365, mostly=0.95))  # fraîcheur
''', "quality.py · audit_customers")
BL([
    "<font face='Consolas'>pd.to_datetime(..., errors=\"coerce\")</font> : une date impossible comme "
    "<font face='Consolas'>2031-02-30</font> devient <font face='Consolas'>NaT</font> (date manquante) au "
    "lieu de faire planter le programme.",
    "<font face='Consolas'>df.assign(...)</font> crée une <b>copie</b> avec des colonnes calculées (âge, écart "
    "inscription/naissance, ancienneté de mise à jour). Le préfixe <font face='Consolas'>_</font> signale "
    "qu'elles ne servent qu'à l'audit. Le DataFrame d'origine n'est pas modifié : un audit <b>mesure</b>, "
    "il ne corrige pas.",
    "Ces colonnes dérivées permettent de réutiliser <font face='Consolas'>expect_between</font> pour des "
    "contrôles d'exactitude, de cohérence et de fraîcheur sans modifier la classe "
    "<font face='Consolas'>Suite</font>.",
    "<b>L'ordre compte</b> : dans <font face='Consolas'>shopflow_pipeline.py</font>, le DAG fait "
    "<font face='Consolas'>if not suite.results[0].success: raise AirflowFailException</font>. La première "
    "expectation est donc le contrôle <b>bloquant</b>. On y place « <font face='Consolas'>customer_id</font> "
    "non nul » : sans identifiant, impossible de relier un client à ses commandes, la source est cassée.",
])
H3("Justification des seuils mostly")
TABLE(["Seuil", "Où", "Pourquoi"], [
    ["1.0", "<font face='Consolas'>customer_id</font>, <font face='Consolas'>signup_date</font>",
     "Clé et date système : aucune anomalie n'est acceptable."],
    ["0.97–0.98", "email, pays, date de naissance, âge, cohérence",
     "Anomalies attendues (≈ 1 % par type) et <b>corrigeables</b> en silver. Le seuil sert d'alarme : "
     "au-delà de 2-3 %, la source a probablement changé (bug, nouveau format) et il faut enquêter."],
    ["0.95", "fraîcheur", "Une fiche peut légitimement ne pas changer pendant un an."],
], [2.2, 5.8, 9])

# ---------------------------------------------------------------- 3.3 clean
H2("3.3 clean_customers : corriger")
CODE('''
def clean_customers(df: pd.DataFrame) -> pd.DataFrame:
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
''', "quality.py · clean_customers")
BL([
    "<font face='Consolas'>df.copy()</font> : on ne modifie jamais les données reçues en paramètre "
    "(le bronze reste intact).",
    "<b>Dédoublonnage</b> : on trie par client puis par date de mise à jour croissante, et "
    "<font face='Consolas'>drop_duplicates(keep=\"last\")</font> garde la <b>dernière</b> ligne de chaque "
    "client, donc la version la plus récente. <font face='Consolas'>na_position=\"first\"</font> place les "
    "dates inconnues en premier pour qu'elles ne soient jamais retenues face à une date connue.",
    "<b>Pays</b> : <font face='Consolas'>strip()</font> enlève les espaces, <font face='Consolas'>upper()</font> "
    "met en majuscules (<font face='Consolas'>\"it \"</font> → <font face='Consolas'>\"IT\"</font>). "
    "<font face='Consolas'>.where(condition, None)</font> garde la valeur si la condition est vraie, "
    "sinon met NULL.",
    "<b>Email</b> : normalisé en minuscules (important aussi pour que le hash soit stable), puis mis à NULL "
    "s'il ne respecte pas la regex. <font face='Consolas'>na=False</font> traite les emails déjà manquants "
    "comme non conformes.",
    "<b>Dates</b> : impossibles (devenues <font face='Consolas'>NaT</font>) ou dans le futur → NULL. On les "
    "réécrit au format texte ISO <font face='Consolas'>AAAA-MM-JJ</font> pour garder le même format que le bronze.",
    "On ne <b>devine</b> jamais une valeur : une donnée fausse devient NULL plutôt qu'une valeur inventée.",
])
# ---------------------------------------------------------------- 3.4 pseudonymize
H2("3.4 pseudonymize_customers : minimiser, pseudonymiser, généraliser")
H3("Classement et traitement de chaque colonne")
TABLE(["Colonne", "Classe", "Traitement", "Résultat en silver"], [
    ["first_name, last_name", "Identifiant direct", "Supprimer", "—"],
    ["email", "Identifiant direct", "Pseudonymiser", "<font face='Consolas'>email_hash</font> (SHA-256 salé)"],
    ["phone", "Identifiant direct", "Supprimer", "—"],
    ["city", "Quasi-identifiant", "Supprimer", "—"],
    ["birth_date", "Quasi-identifiant", "Généraliser", "<font face='Consolas'>age_band</font>"],
    ["signup_date", "Quasi-identifiant", "Généraliser", "<font face='Consolas'>signup_month</font>"],
    ["country", "Quasi-identifiant (faible)", "Conserver", "<font face='Consolas'>country</font>"],
    ["customer_id", "Pseudonyme interne", "Conserver (jointures)", "<font face='Consolas'>customer_id</font>"],
    ["consent_marketing", "Préférence personnelle", "Conserver", "<font face='Consolas'>consent_marketing</font>"],
    ["updated_at", "Technique", "Conserver", "<font face='Consolas'>updated_at</font>"],
], [3.8, 3.8, 3.8, 5.6])
CODE('''
def pseudonymize_customers(df: pd.DataFrame, salt: str) -> pd.DataFrame:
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
        "customer_id": df["customer_id"].astype(str),
        "email_hash": df["email"].map(_hash),
        "country": df["country"],
        "age_band": age_band.astype(str),
        "signup_month": signup.dt.strftime("%Y-%m").where(signup.notna(), None),
        "consent_marketing": df["consent_marketing"].astype(bool),
        "updated_at": pd.to_datetime(df["updated_at"], errors="coerce"),
    })
    return out.reset_index(drop=True)
''', "quality.py · pseudonymize_customers")
BL([
    "<b>Garde-fou sur le sel</b> : sans sel, le hash serait attaquable (voir 3.7). On refuse donc de "
    "continuer plutôt que de produire silencieusement un hash faible.",
    "<font face='Consolas'>_hash</font> : on concatène sel + email normalisé, on encode en octets, on "
    "calcule le SHA-256 et on le renvoie en hexadécimal (64 caractères). Même email + même sel → même "
    "hash : on peut donc toujours <b>joindre</b> deux sources par email sans jamais voir l'email.",
    "<b>Âge</b> : nombre de jours depuis la naissance divisé par 365,25 (années bissextiles comprises), "
    "division entière <font face='Consolas'>//</font> pour avoir un âge entier.",
    "<font face='Consolas'>pd.cut</font> range chaque âge dans un intervalle : "
    "<font face='Consolas'>right=False</font> fait des intervalles [25, 35[, donc 34 ans → "
    "<font face='Consolas'>25-34</font> et 35 ans → <font face='Consolas'>35-44</font>. Date de naissance "
    "inconnue → <font face='Consolas'>\"inconnu\"</font> (le job Spark utilise la même valeur).",
    "<font face='Consolas'>signup_month</font> : la date d'inscription réduite à "
    "<font face='Consolas'>AAAA-MM</font>.",
    "On construit un <b>nouveau</b> DataFrame qui ne contient que les colonnes autorisées : c'est une "
    "<b>liste blanche</b>. Plus sûr qu'une liste noire : si l'API ajoute demain une colonne "
    "<font face='Consolas'>address</font>, elle ne passera pas en silver par accident.",
    "Les noms de colonnes correspondent à ce qu'attend le job Spark "
    "(<font face='Consolas'>jobs/transform_orders.py</font> : <font face='Consolas'>customer_id, "
    "country, age_band, signup_month, consent_marketing</font>).",
])
P("Enfin, <font face='Consolas'>check_no_pii</font> (fourni) vérifie qu'aucune colonne interdite ne "
  "subsiste et cherche un email en clair dans les 200 premières lignes. Dans le DAG, il est appelé juste "
  "avant l'écriture en silver.")
# ---------------------------------------------------------------- 3.5 k-anonymat
H2("3.5 k-anonymat : anonymiser pour partager")
P("Le service marketing veut envoyer un extrait à une agence externe. Le hash de l'email ne suffit pas : "
  "avec le sel, ou en croisant les quasi-identifiants avec une autre source (LinkedIn, fichier d'un "
  "partenaire…), on peut retrouver une personne. Le <b>k-anonymat</b> mesure ce risque : on regroupe les "
  "lignes qui ont exactement les mêmes quasi-identifiants (une <b>classe d'équivalence</b>). Si une classe "
  "contient moins de k personnes, ces personnes sont isolables.")
CODE('''
def k_anonymity(df: pd.DataFrame, quasi_ids: list[str], k: int = 5) -> dict:
    n = len(df)
    if n == 0:
        return {...}  # jeu vide : trivialement k-anonyme
    # dropna=False : une valeur manquante forme aussi une classe (elle peut isoler quelqu'un)
    sizes = df.groupby(quasi_ids, dropna=False, observed=True).size()
    small = sizes[sizes < k]
    rows_at_risk = int(small.sum())
    return {
        "quasi_ids": quasi_ids, "k": k, "rows": n,
        "n_classes": int(len(sizes)),
        "min_class_size": int(sizes.min()),
        "classes_below_k": int(len(small)),
        "rows_at_risk": rows_at_risk,
        "pct_rows_at_risk": round(100 * rows_at_risk / n, 2),
        "is_k_anonymous": bool(sizes.min() >= k),
    }
''', "quality.py · k_anonymity")
BL([
    "<font face='Consolas'>groupby(quasi_ids).size()</font> compte le nombre de lignes de chaque classe "
    "(ex. FR / 25-34 / 2024-03 → 17 personnes).",
    "<font face='Consolas'>dropna=False</font> : par défaut, pandas ignore les groupes contenant un NULL. "
    "Or « pays inconnu » est aussi une valeur qui peut isoler quelqu'un : on la compte.",
    "<font face='Consolas'>min_class_size</font> est le vrai « k » du jeu : le jeu est k-anonyme si la plus "
    "petite classe a au moins k lignes.",
    "<font face='Consolas'>rows_at_risk</font> : nombre de personnes situées dans une classe trop petite.",
])
CODE('''
_NOT_SHAREABLE = {"customer_id", "email_hash", "updated_at", "email", "first_name", "last_name",
                  "phone", "birth_date", "city", "signup_date"}

def anonymize_for_sharing(df: pd.DataFrame, quasi_ids: list[str], k: int = 5) -> pd.DataFrame:
    out = df.drop(columns=[c for c in df.columns if c in _NOT_SHAREABLE])
    sizes = out.groupby(quasi_ids, dropna=False, observed=True)[quasi_ids[0]].transform("size")
    out = out[sizes >= k].reset_index(drop=True)
    log.info("anonymize_for_sharing : %s -> %s lignes (k=%s, %s supprimées)",
             len(df), len(out), k, len(df) - len(out))
    return out
''', "quality.py · anonymize_for_sharing")
BL([
    "On retire tout identifiant, pseudonyme (<font face='Consolas'>customer_id</font>, "
    "<font face='Consolas'>email_hash</font>) et horodatage précis (<font face='Consolas'>updated_at</font> "
    "à la minute près serait presque unique par client).",
    "<font face='Consolas'>transform(\"size\")</font> : contrairement à <font face='Consolas'>size()</font> "
    "qui renvoie une ligne par classe, <font face='Consolas'>transform</font> renvoie la taille de la "
    "classe <b>en face de chaque ligne</b>. On peut alors filtrer les lignes directement.",
    "On supprime les lignes des classes de moins de k personnes (<b>suppression</b>). La "
    "<b>généralisation</b> (mois → année) se fait <b>avant</b>, en amont, pour perdre le moins de lignes "
    "possible.",
])

# ---------------------------------------------------------------- 3.6 résultats
H2("3.6 Résultats obtenus")
H3("Audit du bronze (20 100 lignes)")
TABLE(["Contrôle", "Seuil", "Anomalies", "Ratio OK", "Statut"], [
    ["customer_id non nul", "1.0", "0", "100 %", "OK · <b>bloquant</b>"],
    ["customer_id unique", "1.0", "200 lignes (100 doublons)", "99,0 %", "<b>KO</b> → corrigé"],
    ["customer_id format C######", "1.0", "0", "100 %", "OK"],
    ["email non nul", "0.97", "206", "98,98 %", "OK"],
    ["email format valide", "0.98", "204 (<font face='Consolas'>_at_</font>)", "98,99 %", "OK"],
    ["pays dans la liste", "0.98", "91 (<font face='Consolas'>\"it \"</font>)", "99,55 %", "OK"],
    ["date de naissance passée et valide", "0.97", "191", "99,05 %", "OK"],
    ["âge entre 15 et 110", "0.97", "191", "99,05 %", "OK"],
    ["inscription après naissance", "0.97", "191", "99,05 %", "OK"],
    ["mise à jour &lt; 365 jours", "0.95", "0", "100 %", "OK"],
], [5.8, 1.6, 4.4, 2.2, 3])
H3("Audit des données nettoyées (20 000 lignes) : tous les contrôles passent")
P("Doublons supprimés, pays normalisés, emails invalides et dates impossibles passés à NULL. "
  "Les emails NULL se cumulent (manquants + invalides) : 2 % de NULL, ratio 0,9796, au-dessus du seuil "
  "de 0,97.")
H3("k-anonymat (k = 5) sur les 20 000 clients")
TABLE(["Quasi-identifiants", "Classes", "Plus petite classe", "Lignes à risque"], [
    ["pays + tranche d'âge", "49", "12", "0 (0 %)"],
    ["pays + tranche d'âge + <b>mois</b> d'inscription", "1 498", "<b>1</b>", "<b>578 (2,89 %)</b>"],
    ["pays + tranche d'âge + <b>année</b> d'inscription", "146", "2", "12 (0,06 %)"],
], [7.6, 2.2, 3.4, 3.8])
BL([
    "C'est le <b>mois d'inscription</b> qui isole des clients : certains sont seuls dans leur combinaison.",
    "En généralisant le mois en année, puis avec <font face='Consolas'>anonymize_for_sharing</font> : "
    "<b>20 000 → 19 988 lignes</b> (12 perdues) et l'extrait est bien 5-anonyme.",
    "Sans généraliser : 20 000 → 19 422 lignes (578 perdues).",
    "<b>Compromis utilité / risque</b> : on perd en précision (l'année au lieu du mois), mais presque aucune "
    "ligne, et le risque de ré-identification devient très faible. Plus on généralise, plus le risque "
    "baisse, mais plus la donnée perd de valeur analytique.",
])
# ---------------------------------------------------------------- 3.7 RGPD
H2("3.7 Réponses aux questions RGPD")
H3("Pourquoi saler le hash de l'email ? Où stocker le sel ?")
P("Un email est une donnée <b>devinable</b> : un attaquant peut hacher une liste de millions d'emails "
  "connus (fuites de données) et comparer avec nos hash. C'est une <b>attaque par dictionnaire</b> "
  "(ou par <i>rainbow table</i>). Le <b>sel</b> est une valeur secrète ajoutée avant le hachage : sans le "
  "connaître, l'attaquant ne peut pas recalculer nos hash. Le sel est stocké dans la Variable Airflow "
  "<font face='Consolas'>pseudo_salt</font>, idéalement adossée à un gestionnaire de secrets (Vault…), "
  "accessible au seul compte de service, <b>jamais</b> dans le code ni dans git.")
H3("Pseudonymisé ou anonymisé ?")
P("Une donnée <b>pseudonymisée reste une donnée personnelle</b> (considérant 26 du RGPD) : avec le sel, ou "
  "en croisant les quasi-identifiants, on peut remonter à la personne. Toutes les obligations du RGPD "
  "s'appliquent. Une donnée <b>réellement anonymisée</b> (ré-identification impossible, de façon "
  "irréversible) sort du champ du RGPD. Le k-anonymat est un moyen d'y tendre, sans être une garantie "
  "absolue.")
H3("consent_marketing = False et modèle de recommandation")
P("Une recommandation personnalisée est un usage marketing : les clients sans consentement doivent être "
  "<b>exclus</b> de l'entraînement et de la diffusion. Conséquence : le modèle apprend sur une population "
  "qui n'est pas représentative de tous les clients (<b>biais de sélection</b>), et le volume "
  "d'entraînement diminue (≈ 40 % des clients ici). Le projet intégré impose explicitement ce filtre.")
H3("DPO et RSSI : qui sont-ils, quand les impliquer ?")
TABLE(["Rôle", "Mission", "Quand l'impliquer"], [
    ["<b>DPO</b> (Délégué à la protection des données)",
     "Veille à la conformité RGPD : registre des traitements, bases légales, durées de conservation, "
     "analyses d'impact (AIPD), droits des personnes.",
     "<b>Dès la conception</b> (<i>privacy by design</i>), avant toute collecte ; puis à chaque nouvel "
     "usage ou partage externe."],
    ["<b>RSSI</b> (Responsable de la sécurité des systèmes d'information)",
     "Protège les systèmes : gestion des accès, des secrets, chiffrement, journalisation, réponse aux incidents.",
     "<b>Au cadrage technique</b> (architecture, stockage des secrets, droits d'accès) et lors des audits "
     "de sécurité."],
], [4.4, 6.8, 5.8])

exec(open(_os.path.join(_HERE, "pdf_extra.py"), encoding="utf-8").read())
story.append(PageBreak())
# =================================================================================== 9. CATALOGUE
H1("9. Fiche catalogue : silver/customers")
P("Version complète dans <font face='Consolas'>docs/catalogue_silver_customers.md</font>.")
TABLE(["Rubrique", "Valeur"], [
    ["Nom", "<font face='Consolas'>silver.customers</font> (<font face='Consolas'>/opt/data/silver/customers.parquet</font>)"],
    ["Source", "API CRM <font face='Consolas'>GET /customers</font> → bronze "
     "<font face='Consolas'>bronze/customers/dt=AAAA-MM-JJ/customers.json</font>"],
    ["Producteur", "DAG <font face='Consolas'>shopflow_pipeline</font>, tâche "
     "<font face='Consolas'>quality_customers</font>"],
    ["Propriétaire", "Direction relation client (data owner) ; équipe data engineering (data steward)"],
    ["Fréquence", "Quotidienne, rechargement complet"],
    ["Volume", "≈ 20 000 lignes, une par client"],
    ["Colonnes", "<font face='Consolas'>customer_id, email_hash, country, age_band, signup_month, "
     "consent_marketing, updated_at</font>"],
    ["Statut RGPD", "Pseudonymisé : toujours une donnée personnelle"],
    ["Bases légales", "Contrat (art. 6.1.b) pour le suivi des ventes ; intérêt légitime (6.1.f) pour "
     "l'analytique agrégée ; consentement (6.1.a) pour le marketing"],
    ["Conservation", "Relation commerciale + 3 ans après le dernier contact (recommandation CNIL)"],
    ["Accès", "Lecture : équipes data / BI. Écriture : compte de service Airflow. Sel : compte de service uniquement"],
    ["Partage externe", "Uniquement via <font face='Consolas'>anonymize_for_sharing</font> (k ≥ 5), après "
     "validation du DPO"],
], [3.6, 13.4])

# =================================================================================== 5. AIDE-MÉMOIRE
H1("10. Aide-mémoire : rejouer les TP")
CODE('''
# Démarrer la plateforme
docker compose up -d --build

# TP1 : extraction API (clients) puis PostgreSQL (produits) -> bronze
docker compose exec airflow bash -c "cd /opt/airflow/dags && python -m shopflow_lib.extract customers"
docker compose exec airflow bash -c "cd /opt/airflow/dags && python -m shopflow_lib.extract products"

# TP1 : simuler des modifications côté source (pour tester l'incrémental)
docker compose exec postgres psql -U shop -d shop -c "SELECT shop_simulate_updates(20);"

# TP2 : audit + nettoyage + pseudonymisation (date = partition bronze à lire)
docker compose exec airflow bash -c "cd /opt/airflow/dags && python -m shopflow_lib.quality 2026-12-07"

# Rapports qualité JSON
docker compose exec airflow ls /opt/data/reports

# TP3 : interroger le modèle en étoile (PowerShell)
Get-Content sql/etoile.sql | docker compose exec -T postgres psql -U dwh -d dwh

# TP4 : relever les mesures des profils depuis le History Server
python projet_brief_c/mesures_profils.py

# TP5 : (re)créer le tableau de bord et l'alerte FinOps dans Grafana
python projet_brief_c/build_dashboard_finops.py
python projet_brief_c/build_alert_finops.py
''', "Commandes")


def footer(canvas, doc):
    if doc.page == 1:
        return
    canvas.saveState()
    canvas.setFont("Arial", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(2 * cm, 1.2 * cm, "DE-LAB · Pipeline ShopFlow : TP 1 à 5 et brief FinOps")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"{doc.page}")
    canvas.setStrokeColor(CODE_BORDER)
    canvas.line(2 * cm, 1.55 * cm, A4[0] - 2 * cm, 1.55 * cm)
    canvas.restoreState()


doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
                        bottomMargin=2 * cm, title="DE-LAB : TP 1 à 5 et brief FinOps",
                        author="DE-LAB", subject="Collecte, qualité, RGPD, Airflow, Spark, observabilité, FinOps")
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print("OK", OUT)
