# -*- coding: utf-8 -*-
"""1.82 - rapports du 30/11/2026 après 16 h : brancher Gemini (mots mal entendus), « récoutez-moi-toi »,
« as-tu réussi à activer mon micro ? ». Rien n'est lancé (le guide est simulé)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_guide_ia as g, jarvis_corrections as co, jarvis_local as l, jarvis_commandes as c
lances = []
g.subprocess.Popen = lambda *a, **k: lances.append(a)
g._gemini_branche = lambda: False
bons = faux = 0


def v(nom, cond, detail=""):
    global bons, faux
    bons += bool(cond)
    faux += not cond
    print(("  ok   " if cond else "  NON  ") + nom + (f" | {detail}" if detail and not cond else ""))


GUIDE = ["Jarvis, est-ce que tu peux être lieu avec Zemini ?", "est-ce que tu peux être lié avec Gemini",
         "tu peux me relier à Gemini", "connecte-moi à Jemini", "jarvis branche venir gratuit", "branche une IA gratuite",
         "branche Gemini", "installe Gimini", "je voudrais brancher l'IA gratuite", "associe Gemini à Jarvis"]
for p in GUIDE:
    lances.clear()
    r = g.commande(p)
    v(f"guide Gemini : « {p} »", r and r.startswith("J'ouvre le guide") and lances, r)
for p in ["est-ce que Gemini est connecté", "Gemini est branché ?"]:
    lances.clear()
    r = g.commande(p)
    v(f"question, pas d'ouverture : « {p} »", r and r.startswith("Pas encore") and not lances, r)
for p in ["branche ChatGPT", "retire Gemini", "quel temps fait-il", "c'est gratuit ?", "la livraison est gratuite",
          "je me suis lié d'amitié", "mets la musique", "Gemini c'est quoi"]:
    lances.clear()
    r = g.commande(p)
    v(f"pas le guide : « {p} »", not lances and not (r or "").startswith("J'ouvre le guide"), r)

for avant, apres in [("récoutez-moi-toi.", "écoute-moi."), ("Jarvis, récoute-moi", "Jarvis, écoute-moi"),
                     ("récoute-moi", "écoute-moi")]:
    r = co.corriger(avant)
    v(f"correction « {avant} »", r == apres, r)
v("« écoute » ailleurs dans la phrase n'est pas touché", co.corriger("j'écoute la radio") == "j'écoute la radio")

for p in ["as-tu réussi à activté mon micro sur mon ordinateur?", "est-ce que mon micro marche", "mon micro fonctionne ?",
          "est-ce que le micro est bien branché", "tu as allumé mon micro ?"]:
    r = l.commande(c._propre(p), p)
    v(f"micro : « {p} »", r and "micro fonctionne" in r, r)
for p in ["mon micro ne marche pas", "est-ce que le micro-ondes marche", "quel micro tu utilises", "active mon micro",
          "coupe ton micro", "change de micro"]:
    r = l.commande(c._propre(p), p)
    v(f"micro, pas cette réponse : « {p} »", not (r and "micro fonctionne" in r), r)
print(f"{bons} / {bons + faux} essais réussis.")
sys.exit(1 if faux else 0)
