# -*- coding: utf-8 -*-
"""2.23, lot 31 : titres entiers dans le bandeau des fenêtres (124, 200). Fenêtre vraiment dessinée, sur le bureau caché."""
import os, sys
RACINE = os.environ.get("JARVIS_BAC_SOURCE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import tkinter as tk; _VRAIES = tk.Tk, tk.Toplevel      # la fenêtre est vraiment dessinée (sur le bureau caché)
import bac_a_sable
tk.Tk, tk.Toplevel = _VRAIES
import jarvis_theme_fenetre as TF
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
D = "J A R V I S    /    "
for titre, fenetre, attendu in (("JARVIS - SIGNALER UN PROBLÈM", "Jarvis - Signaler un problème", D + "SIGNALER UN PROBLÈME"), ("JARVIS - PROPOSER UNE AMÉLIO", "Jarvis - Proposer une amélioration", D + "PROPOSER UNE AMÉLIORATION"),
                                ("JARVIS - RELIER MA BOÎTE MAI", "Jarvis - Relier ma boîte mail", D + "RELIER MA BOÎTE MAIL"), ("TELEGRAM", "Jarvis - Telegram, parler à Jarvis", D + "TELEGRAM"), ("BOX INTERNET", "Jarvis - relier ma box", D + "BOX INTERNET")):
    r = TF.titre_entier(D + titre, fenetre); v(r == attendu, attendu, r)
r = TF.titre_entier(D + "JARVIS - VOS RAPPORTS D'USAG", "Jarvis - Vos rapports d'usage"); v(r == D + "JARVIS - VOS RAPPORTS D'USAG", "fenêtres des rapports : exactement comme avant", r)
racine = tk.Tk(); T = TF.couleurs()
for large in (700, 420, 300):
    f = tk.Toplevel(racine); f.title("Jarvis - Proposer une amélioration"); f.geometry(f"{large}x120"); c = TF.bandeau(f, T, D + "JARVIS - PROPOSER UNE AMÉLIO"); f.wait_visibility(); f.update()
    t = [i for i in c.find_all() if c.type(i) == "text"][0]; b = c.bbox(t); v("AMÉLIORATION" in c.itemcget(t, "text") and b[2] <= large - 20, f"fenêtre de {large} pixels : titre entier, rien ne déborde", (c.itemcget(t, "text"), b)); f.destroy()
print(f"\n{sum(ok)}/{len(ok)}"); sys.stdout.flush(); os._exit(0 if all(ok) else 1)
