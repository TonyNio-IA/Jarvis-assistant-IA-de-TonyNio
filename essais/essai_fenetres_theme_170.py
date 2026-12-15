# -*- coding: utf-8 -*-
"""Lot UI 4 : les fenêtres « rapports » (accord, problème, idée, questionnaire, premiers pas, mail, agenda) prennent le
thème Graphite quand il est choisi, et gardent exactement leurs couleurs d'origine sinon. Sans ouvrir de fenêtre."""
import os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_reglages_ui as R
import jarvis_rapports_ui as U
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if detail and not cond else "")


origine = (U.FOND, U.PANNEAU, U.PANNEAU2, U.TEXTE, U.DISCRET)
R._nom_theme = lambda: "graphite"
U._poser_theme()
verifier("Graphite : fonds et textes des réglages", (U.FOND, U.PANNEAU2, U.TEXTE) == ("#0b0f14", "#18212c", "#e6edf5"))
verifier("Graphite : mêmes couleurs que les réglages en Graphite",
         (U.FOND, U.PANNEAU, U.PANNEAU2, U.TEXTE, U.DISCRET) == tuple(R.GRAPHITE[k] for k in ("FOND", "PANNEAU", "PANNEAU2", "TEXTE", "DISCRET")))
for autre in ("vice city", "océan", "galaxie"):
    R._nom_theme = lambda a=autre: a
    U._poser_theme()
    verifier(f"{autre} : couleurs d'origine, inchangées", (U.FOND, U.PANNEAU, U.PANNEAU2, U.TEXTE, U.DISCRET) == origine)
R._nom_theme = lambda: (_ for _ in ()).throw(OSError("essai"))
U._poser_theme()
verifier("thème illisible : couleurs d'origine (pas d'erreur)", (U.FOND, U.TEXTE) == origine[:1] + origine[3:4])
src = open(U.__file__, encoding="utf-8").read()
verifier("chaque fenêtre de la famille pose le thème en s'ouvrant", "    _poser_theme()\n" in src[src.index("def _fenetre("):][:200])
print(f"\n{len(BONS)} réussis, {len(RATES)} ratés.")
sys.stdout.flush()
os._exit(1 if RATES else 0)
