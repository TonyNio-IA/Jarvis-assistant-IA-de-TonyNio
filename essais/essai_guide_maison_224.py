# -*- coding: utf-8 -*-
"""2.24 : guides en images (maison connectée, télés). Fenêtres réelles sur le bureau caché, aucun réseau, aucune association."""
import os, sys, tempfile, time
# Isoler les données avant l'import des réglages et de la configuration de la maison.
donnees = tempfile.mkdtemp(prefix="guide_maison_224_")
os.environ.update(JARVIS_DONNEES_ESSAI=donnees, JARVIS_ESSAI_DONNEES_VIERGES="1", LOCALAPPDATA=donnees)
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tkinter as tk
from tkinter import font as tkfont, messagebox
import jarvis_demandes1412 as D, jarvis_enfant, jarvis_extras, jarvis_guide_maison as G, jarvis_maison as M, jarvis_maison_ui as U, jarvis_profils, jarvis_theme_fenetre
ok, droit, boites, erreurs = [], {"enfant": False, "invite": False, "profil": "adulte"}, [], []


def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK    " if cond else "NON   ", nom, "" if cond else f"| {str(detail)[:400]}", flush=True)


def interdit(*a, **k): raise AssertionError("aucun appel à la maison pendant un guide")


for p in (patch.object(jarvis_enfant, "actif", lambda *a: droit["enfant"]), patch.object(jarvis_extras, "invite", lambda *a: droit["invite"]), patch.object(jarvis_profils, "actif", lambda *a: droit["profil"]),
          patch.object(M, "_verifier_contexte", lambda: None), patch.object(M, "appel", interdit), patch.object(messagebox, "showwarning", lambda *a, **k: boites.append(a)), patch.object(messagebox, "showinfo", lambda *a, **k: boites.append(a))):
    p.start()
# ---- la marche, sans fenêtre
for m, _nom in G.MARQUES:
    g = G.Guide("tele"); v(g.choix and not g.suivant(), f"télé : la marque d'abord ({m})")
    g.choisir(m); n = 1
    while g.suivant(): n += 1
    v(n == len(G.ETAPES[m]) >= 3 and g.derniere, f"   {m} : {n} étapes jusqu'au bout", n)
    while g.retour(): n -= 1
    v(g.choix and n == 0, "   et retour jusqu'au choix de la marque", n)
v(not G.Guide("tele").choisir("autre chose") and G.Guide("tele", "samsung").marque == "samsung" and G.Guide("maison").retour() is False, "marque inconnue refusée, marque dite acceptée")
v(all(e in G.ETAPES[m][0:] for m in ("samsung", "lg") for e in (G._RELIER, G._PHRASES)) and "pas l'allumer" in G.ETAPES["samsung"][3][1], "Samsung et LG : la limite de l'allumage est dite")

racine = tk.Tk(); racine.report_callback_exception = lambda *a: erreurs.append(str(a[1]))
racine.geometry("900x600"); T = jarvis_theme_fenetre.couleurs()


def tourner(s=0.05):
    fin = time.time() + s
    while time.time() < fin: racine.update(); time.sleep(0.01)


def tous(w): return [x for c in w.winfo_children() for x in (c, *tous(c))]
def boutons(w): return {b.cget("text"): b for b in tous(w) if b.winfo_class() == "Button" and b.winfo_ismapped()}


for echelle in (1.0, 1.5):
    ui = SimpleNamespace(tk=tk, racine=racine, px=lambda x, e=echelle: round(x * e))
    for sujet, marque in (("maison", None), *(("tele", m) for m, _ in G.MARQUES)):
        fen, coupes, vides = G.ouvrir(ui, sujet, marque), [], []
        while True:
            tourner(0.08); g = fen.guide
            c = next(x for x in tous(fen) if x.winfo_class() == "Canvas" and x.winfo_height() > 40)
            textes = [i for i in c.find_all() if c.type(i) == "text"]
            for i in textes:
                x1, y1, x2, y2 = c.bbox(i)
                if x1 < 0 or y1 < 0 or x2 > c.winfo_width() or y2 > c.winfo_height(): coupes.append((g.i, c.itemcget(i, "text")))
            if len(c.find_all()) < 5: vides.append(g.i)
            for w in tous(fen):
                if w.winfo_class() in ("Label", "Button") and w.winfo_ismapped() and (w.winfo_height() < w.winfo_reqheight() - 1 or w.winfo_width() < w.winfo_reqwidth() - 1 or w.winfo_rooty() + w.winfo_height() > fen.winfo_rooty() + fen.winfo_height()):
                    coupes.append((g.i, w.cget("text")[:50], w.winfo_height(), w.winfo_reqheight()))
            if g.derniere: break
            boutons(fen)["Suivant"].invoke()
        v(not coupes and not vides, f"échelle {echelle}, {marque or sujet} : {len(g.etapes)} étapes dessinées, rien de coupé", (coupes, vides))
        fen.fermer()
ui = SimpleNamespace(tk=tk, racine=racine, px=lambda x: x)
fen = G.ouvrir(ui, "tele"); tourner(); b = boutons(fen)
v(all(nom in b for _, nom in G.MARQUES) and "Suivant" not in b, "choix de la marque : un bouton par marque", list(b))
b["LG"].invoke(); tourner(); v(fen.guide.marque == "lg" and "Suivant" in boutons(fen) and "Retour" in boutons(fen), "clic sur LG : son guide", list(boutons(fen)))
seconde = G.ouvrir(ui, "maison"); tourner(); v(not fen.winfo_exists() and seconde.winfo_exists(), "un seul guide à la fois"); seconde.fermer()
# ---- la fin du guide ouvre l'outil qui existait déjà
appels = []
for marque, attendu in (("android", "associe la télé"), ("apple", "associe l'apple tv"), ("samsung", "connexion"), ("lg", "connexion"), ("autre", "connexion"), (None, "connexion")):
    appels.clear(); fen = G.ouvrir(ui, "tele" if marque else "maison", marque)
    with patch.object(G, "_association", lambda q: appels.append(q) or "J'ouvre."), patch.object(U, "ouvrir", lambda u: appels.append("connexion")):
        while fen.guide.suivant(): pass
        fen.montrer(); tourner(); boutons(fen)[fen.guide.conclusion()[0]].invoke(); tourner()
    v(appels == [attendu] and not fen.winfo_exists(), f"fin du guide {marque or 'maison'} : {attendu}", appels)
import jarvis_tele
v(all(jarvis_tele._ASSOCIER.search(G.Guide("tele", m).conclusion()[1]) for m in ("android", "apple")), "les phrases d'association sont bien celles que Jarvis connaît")
# ---- profils
for cle, val in (("enfant", True), ("invite", True)):
    boites.clear(); droit[cle] = val; v(G.ouvrir(ui, "tele") is None and boites, f"{cle} : le guide ne s'ouvre pas", boites); droit[cle] = False
for cle, val in (("enfant", True), ("invite", True), ("profil", "autre")):
    fen = G.ouvrir(ui, "tele", "samsung"); avant, droit[cle] = droit[cle], val; tourner(0.9); v(not fen.winfo_exists(), f"changement ({cle}) pendant le guide : il se ferme"); droit[cle] = avant
# ---- depuis la fenêtre Home Assistant
fha = U.ouvrir(ui); tourner(0.2)
b = next(x for x in tous(fha) if x.winfo_class() == "TButton" and x.cget("text") == "Guide en images"); b.invoke(); tourner(0.2)
fen = G._fenetre["fen"]; v(fen.winfo_exists() and fha.winfo_exists() and racine.grab_current() == fen, "fenêtre Home Assistant : le guide passe devant")
v(all(x.winfo_rootx() + x.winfo_width() <= fha.winfo_rootx() + fha.winfo_width() for x in tous(fha) if x.winfo_class() == "TButton"), "   ses boutons tiennent toujours")
boutons(fen)["Fermer"].invoke(); tourner(0.1); v(fha.winfo_exists() and racine.grab_current() == fha, "   puis lui rend la main"); fha.destroy()
# ---- à la voix
for q, attendu in (("guide des télés", ("tele", None)), ("ouvre le guide des teles", ("tele", None)), ("guide pour la télé Samsung", ("tele", "samsung")), ("comment relier ma télé LG à Jarvis", ("tele", "lg")), ("comment associer la télé", ("tele", None)),
                   ("associe la télé Samsung", ("tele", "samsung")), ("guide de la domotique", ("maison", None)), ("montre-moi le guide de la maison connectée", ("maison", None)), ("guide Home Assistant", None),
                   ("associe la télé", None), ("comment connecter ma télé au wifi", None), ("guide des programmes télé", None), ("comment réparer ma télé", None), ("achète une télé Samsung", None), ("configure Home Assistant", None)):
    vus = []; r = D.guide_images(q, lambda c: vus.append(c) or True)
    v((vus == [attendu] and r) if attendu else (not vus and r is None), f"« {q} » : {attendu or 'laissé aux autres'}", (vus, r))
droit["enfant"] = True; vus = []; r = D.guide_images("guide des télés", lambda c: vus.append(c) or True); v(not vus and "adultes" in r, "enfant à la voix : refusé", r); droit["enfant"] = False
v(not erreurs, "aucune erreur de fenêtre", erreurs[:3])
print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés."); sys.stdout.flush(); os._exit(0 if all(ok) else 1)
