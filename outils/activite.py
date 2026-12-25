"""Dessine la carte d'activité du profil à partir des données publiques de GitHub.

Usage : GITHUB_TOKEN=… python outils/activite.py oumar180 activite.svg
"""

import json
import os
import sys
import urllib.request
from collections import Counter
from html import escape

CREME, BLEU_GRIS, FOND, CASE, TRAIT = "#f6f1e7", "#a9bcdc", "#0b1426", "#13203a", "#2c4168"
BLEU, ORANGE = "#3d62a3", "#ffb454"
MOIS = "jan fév mar avr mai juin juil août sep oct nov déc".split()
REQUETE = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
      totalCount
      nodes { languages(first: 20) { edges { size node { name } } } }
    }
  }
}
"""


def lire(login: str) -> dict:
    corps = json.dumps({"query": REQUETE, "variables": {"login": login}}).encode()
    entetes = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"}
    demande = urllib.request.Request("https://api.github.com/graphql", corps, entetes)
    with urllib.request.urlopen(demande, timeout=30) as reponse:
        donnees = json.load(reponse)
    if donnees.get("errors"):
        sys.exit(f"GitHub a refusé la demande : {donnees['errors']}")
    return donnees["data"]["user"]


def serie_max(nombres: list[int]) -> int:
    meilleure = actuelle = 0
    for n in nombres:
        actuelle = actuelle + 1 if n else 0
        meilleure = max(meilleure, actuelle)
    return meilleure


def dessiner(user: dict) -> str:
    calendrier = user["contributionsCollection"]["contributionCalendar"]
    semaines = [s["contributionDays"] for s in calendrier["weeks"]]
    jours = [j["contributionCount"] for s in semaines for j in s]
    totaux = [sum(j["contributionCount"] for j in s) for s in semaines]
    langages = Counter()
    for depot in user["repositories"]["nodes"]:
        for e in depot["languages"]["edges"]:
            langages[e["node"]["name"]] += e["size"]

    total = calendrier["totalContributions"]
    chiffres = [
        (total, "contributions"),
        (sum(1 for n in jours if n), "jours actifs"),
        (serie_max(jours), "jours d’affilée"),
        (user["repositories"]["totalCount"], "projets publics"),
    ]
    corps = []
    for k, (valeur, nom) in enumerate(chiffres):
        x = 34 + k * 204
        texte = f"{valeur:,}".replace(",", "\u202f")
        corps.append(f'<text x="{x}" y="144" font-size="40" font-weight="700" fill="{CREME}">{texte}</text>')
        corps.append(f'<text x="{x}" y="172" font-size="18" fill="{BLEU_GRIS}">{nom}</text>')

    # Une barre par semaine : une courbe lissée inventerait de l'activité entre deux points.
    gauche, bas, hauteur, pas = 54, 354, 100, 408 / len(totaux)
    plus_haut = max(max(totaux), 1)
    precedent = None
    for k, (semaine, n) in enumerate(zip(semaines, totaux, strict=True)):
        x, h = gauche + k * pas, max(n / plus_haut * hauteur, 2)
        couleur = ORANGE if n == plus_haut else BLEU if n else TRAIT
        corps.append(
            f'<rect class="b" x="{x:.1f}" y="{bas - h:.1f}" width="{pas - 2:.1f}" height="{h:.1f}" '
            f'rx="1.5" fill="{couleur}" style="animation-delay:{k * 0.012:.2f}s"/>'
        )
        mois = int(semaine[0]["date"][5:7])
        if mois != precedent and mois % 3 == 1 and 0 < k < len(totaux) - 3:
            corps.append(f'<text x="{x:.1f}" y="378" font-size="15" fill="{BLEU_GRIS}">{MOIS[mois - 1]}</text>')
        precedent = mois

    somme = sum(langages.values()) or 1
    for k, (nom, taille) in enumerate(langages.most_common(4)):
        y, part = 250 + k * 34, taille / somme
        corps.append(f'<text x="526" y="{y}" font-size="17" fill="{CREME}">{escape(nom)}</text>')
        corps.append(f'<rect x="648" y="{y - 11}" width="100" height="10" rx="3" fill="{TRAIT}"/>')
        corps.append(f'<rect x="648" y="{y - 11}" width="{max(part * 100, 3):.1f}" height="10" rx="3" fill="{BLEU}"/>')
        corps.append(f'<text x="806" y="{y}" font-size="17" text-anchor="end" fill="{BLEU_GRIS}">{part:.0%}</text>')

    resume = ", ".join(f"{v} {n}" for v, n in chiffres)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 860 430" role="img" aria-label="Activité GitHub sur un an : {resume}">
<style>text{{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}}.b{{transform-box:fill-box;transform-origin:bottom;animation:u .7s cubic-bezier(.2,.8,.2,1) backwards}}@keyframes u{{from{{transform:scaleY(.04)}}}}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<rect x="1" y="1" width="858" height="428" rx="16" fill="{FOND}" stroke="{TRAIT}" stroke-width="2"/>
<text x="34" y="70" font-size="46" font-weight="700" fill="{CREME}">Activité</text><text x="826" y="66" font-size="24" text-anchor="end" fill="{ORANGE}">12 derniers mois</text>
<rect x="34" y="194" width="448" height="202" rx="12" fill="{CASE}" stroke="{TRAIT}" stroke-width="2"/><text x="54" y="222" font-size="17" fill="{BLEU_GRIS}">contributions par semaine</text>
<rect x="506" y="194" width="320" height="202" rx="12" fill="{CASE}" stroke="{TRAIT}" stroke-width="2"/><text x="526" y="222" font-size="17" fill="{BLEU_GRIS}">langages de mes projets</text>
{chr(10).join(corps)}
</svg>
"""


if __name__ == "__main__":
    svg = dessiner(lire(sys.argv[1]))
    with open(sys.argv[2], "w", encoding="utf-8") as fichier:
        fichier.write(svg)
