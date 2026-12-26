# -*- coding: utf-8 -*-
"""2.23, lot 27 : page suivante sans navigateur (85), fenêtre Home Assistant aux couleurs de Jarvis et test du micro (200), journal limité (222). Bac à sable."""
import contextlib, io, os, sys, tempfile, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tkinter; _VRAIES = tkinter.Tk, tkinter.Toplevel      # la fenêtre est vraiment dessinée (sur le bureau caché)
import bac_a_sable as bac
c = bac.c
import jarvis_web as W, jarvis_pratique as P, jarvis_alertes as AL
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
env = []; W._touche_plus_tard = lambda *k, **a: env.append(k)
W.navigateur_actif = lambda: False; r = W.commande_navigation("page suivante"); v("Je ne vois pas de navigateur" in r and not env, "sans navigateur : le dit, n'envoie rien", (r, env))
W.navigateur_actif = lambda: True; W._meilleur = lambda *a, **k: None; r = W.commande_navigation("page suivante"); v(r == "Page suivante." and len(env) == 1, "avec un navigateur : comme avant", (r, env))
P._devant = lambda: (0, ""); P._plus_tard = lambda *k, **a: env.append(k); env.clear(); r = P.commande_raccourci("zoom avant"); v("aucune fenêtre" in str(r) and not env, "zoom sans fenêtre : le dit", r)
P._devant = lambda: (5, "winword"); r = P.commande_raccourci("zoom avant"); v(r == "Zoom avant." and env, "zoom dans un document : comme avant", r)

# --- 222
f = os.path.join(tempfile.mkdtemp(), "jarvis.log"); j = open(f, "a", encoding="utf-8", buffering=1)
for i in range(3000): j.write(f"ligne {i} é\n")
v(not AL.raccourcir_journal(f, 10_000_000, 1000), "journal court : laissé")
v(AL.raccourcir_journal(f, 10_000, 5_000) and os.path.getsize(f) <= 5_000, "journal long : raccourci pendant que Jarvis écrit", os.path.getsize(f))
j.write("après\n"); t = open(f, encoding="utf-8").read(); v(t.startswith("ligne ") and t.endswith("ligne 2999 é\naprès\n") and "\0" not in t, "la fin est gardée et l'écriture continue", t[-60:])
S = open(os.path.join(bac.SOURCE, "jarvis_reacteur.py"), encoding="utf-8").read(); v("COMError attempting to get property" in S, "l'avertissement répété du module de son est tu")

# --- 200
S = open(os.path.join(bac.SOURCE, "jarvis_reglages_pages.py"), encoding="utf-8").read(); i = S.index("def tester_micro_"); v("micro_coupe" in S[i:i + 200] and S.index("R.sys", i) < S.index("niveau_micro(", i), "test du micro : dit quand le micro de Jarvis est coupé")
import jarvis_reglages_ui; v(hasattr(jarvis_reglages_ui, "sys"), "R.sys existe")
import tkinter as tk; tk.Tk, tk.Toplevel = _VRAIES
from tkinter import ttk
import jarvis_maison_ui as U, jarvis_theme_fenetre as TF
racine = tk.Tk(); racine.update(); avant = ttk.Style(racine).theme_use(), ttk.Style(racine).lookup("TLabel", "background")
class A:
    profil = ""; empreinte = None; initial = {}; cfg = None; catalogue = {"light.a": "Lampe A"}; choix = {}
    def verifier(self): pass
    def effacer(self): pass
U.Association = A
ui = types.SimpleNamespace(tk=tk, racine=racine, px=lambda n: n)
fen = U.ouvrir(ui); fen.wait_visibility(); fen.update()
def tous(p):
    for w in p.winfo_children(): yield w; yield from tous(w)
W_ = list(tous(fen)); ttks = [w for w in W_ if w.winfo_class() in ("TFrame", "TLabel", "TButton", "TEntry", "Treeview")]
v(ttks and all(str(w.cget("style")).startswith("JM.") for w in ttks), "tous les éléments aux couleurs de Jarvis", [str(w.cget("style")) for w in ttks][:5])
s = ttk.Style(fen); v(s.lookup("JM.TLabel", "background") == TF.couleurs()["FOND"], "le fond du thème")
v((s.theme_use(), s.lookup("TLabel", "background")) == avant, "les autres fenêtres ne changent pas")
v(fen.winfo_reqheight() <= fen.winfo_screenheight(), "la fenêtre tient dans l'écran", (fen.winfo_reqheight(), fen.winfo_screenheight()))
bas = [w for w in ttks if w.winfo_class() == "TButton"]; v(all(w.winfo_rooty() + w.winfo_height() <= fen.winfo_rooty() + fen.winfo_height() + 1 for w in bas), "tous les boutons sont visibles", (fen.winfo_height(), fen.winfo_reqheight(), fen.winfo_ismapped(), [(w.cget("text"), w.winfo_rooty() - fen.winfo_rooty()) for w in bas]))
if len(sys.argv) > 1:
    import ctypes
    fen.update(); h = ctypes.windll.user32.GetParent(fen.winfo_id()); L, H = fen.winfo_width(), fen.winfo_height()
    g, u = ctypes.windll.gdi32, ctypes.windll.user32; dc = u.GetWindowDC(h); m = g.CreateCompatibleDC(dc); b = g.CreateCompatibleBitmap(dc, L + 16, H + 40); g.SelectObject(m, b); u.PrintWindow(h, m, 2)
    import struct
    bmi = struct.pack("IiiHHIIiiII", 40, L + 16, -(H + 40), 1, 32, 0, 0, 0, 0, 0, 0); tampon = ctypes.create_string_buffer((L + 16) * (H + 40) * 4); g.GetDIBits(m, b, 0, H + 40, tampon, bmi, 0)
    import zlib
    b_ = tampon.raw; l_ = (L + 16) * 4; lignes = b"".join(b"\0" + b"".join(bytes((b_[k + 2], b_[k + 1], b_[k])) for k in range(y * l_, y * l_ + l_, 4)) for y in range(H + 40))
    def bloc(n, d): return struct.pack(">I", len(d)) + n + d + struct.pack(">I", zlib.crc32(n + d))
    open(sys.argv[1], "wb").write(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", L + 16, H + 40, 8, 2, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(lignes)) + bloc(b"IEND", b""))
print(f"\n{sum(ok)}/{len(ok)}"); sys.stdout.flush(); os._exit(0 if all(ok) else 1)
