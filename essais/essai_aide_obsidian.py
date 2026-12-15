# -*- coding: utf-8 -*-
"""Fenêtre « Comment utiliser Obsidian » : hors écran, en trois tailles (normale, écran bas, la plus petite).
Tout le texte est là, on peut défiler jusqu'en bas, les boutons tiennent et marchent. Faux réglages : rien de réel."""
import os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
base = tempfile.mkdtemp(prefix="aide_obs_")
import jarvis_obsidian as O
O.FICHIER = os.path.join(base, "obsidian.json")
coffre = os.path.join(base, "Mes notes")
os.makedirs(os.path.join(coffre, ".obsidian"))
OUVERTS = []
O.ouvrir_note = lambda c, ch: OUVERTS.append(ch) or "Obsidian"
INSTALLE = {"v": True}
O.obsidian_installe = lambda: INSTALLE["v"]
import jarvis_obsidian_memoire as OM
import jarvis_aide_obsidian as A
import tkinter as tk
bons = rates = 0


def verif(nom, ok, detail=""):
    global bons, rates
    bons += bool(ok)
    rates += not ok
    print(("  ok   " if ok else "  RATÉ ") + nom + ("" if ok else "  | " + str(detail)[:250]))


_geo = tk.Wm.wm_geometry


def geo(self, g=None):
    if g and "+" in str(g):
        g = str(g).split("+")[0] + "+-4000+40"
    return _geo(self, g)
tk.Wm.wm_geometry = tk.Wm.geometry = geo


def tous(w):
    out = []
    for c in w.winfo_children():
        out.append(c)
        out.extend(tous(c))
    return out


for taille in ("720x640", "680x500", "440x360"):
    f, zone = A.fenetre(boucle=False)
    f.geometry(taille)
    for _ in range(10):
        f.update()
        time.sleep(0.02)
    texte = zone.get("1.0", "end")
    verif(f"{taille} : tout le texte est là", all(l in texte for _, l in A.CONTENU), "manque")
    verif(f"{taille} : on ne peut pas écrire dedans", str(zone.cget("state")) == "disabled")
    zone.yview_moveto(1.0)
    f.update()
    verif(f"{taille} : on peut défiler jusqu'en bas", zone.yview()[1] >= 0.999, zone.yview())
    zone.yview_moveto(0)
    boutons = {str(b.cget("text")): b for b in tous(f) if isinstance(b, tk.Button)}
    W = f.winfo_width()
    dehors = [n for n, b in boutons.items() if b.winfo_rootx() - f.winfo_rootx() + b.winfo_width() > W + 1
              or b.winfo_reqwidth() > b.winfo_width() + 2]
    verif(f"{taille} : les 3 boutons tiennent dans la fenêtre", len(boutons) == 3 and not dehors, (list(boutons), dehors))
    # pas encore relié : les boutons le disent au lieu d'ouvrir quoi que ce soit
    O.regler(actif=False, dossier="")
    del OUVERTS[:]
    boutons["Ouvrir ma note du jour"].invoke()
    boutons["Ouvrir ma mémoire"].invoke()
    f.update()
    messages = " ".join(str(w.cget("text")) for w in tous(f) if isinstance(w, tk.Label))
    verif(f"{taille} : pas relié : rien ne s'ouvre, une explication s'affiche", not OUVERTS and "relié" in messages, (OUVERTS, messages[-150:]))
    # relié, Obsidian installé, mémoire déjà écrite
    O.regler(actif=True, dossier=coffre)
    os.makedirs(os.path.join(coffre, "Mémoire de Jarvis"), exist_ok=True)
    open(OM.chemin_note(coffre), "w", encoding="utf-8").write("# Mémoire de Jarvis\n")
    boutons["Ouvrir ma mémoire"].invoke()
    boutons["Ouvrir ma note du jour"].invoke()
    verif(f"{taille} : relié : ouvre la mémoire puis la note du jour",
          len(OUVERTS) == 2 and OUVERTS[0].endswith("Mémoire de Jarvis.md") and OUVERTS[1] == O.note_du_jour(coffre), OUVERTS)
    f.destroy()

verif("cette fenêtre n'est pas le Jarvis principal : elle ne synchronise jamais la mémoire", not OM.processus_principal())
print(f"\n{bons} réussis, {rates} ratés.")
sys.stdout.flush()
os._exit(1 if rates else 0)
