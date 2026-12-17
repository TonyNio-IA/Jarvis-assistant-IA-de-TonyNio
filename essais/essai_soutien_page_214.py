# -*- coding: utf-8 -*-
"""2.14 (16/12/2026) : la page « Soutenir Jarvis » des VRAIS Réglages, hors écran (aucun clic réel, aucune donnée réelle :
dossier de données provisoire ; le presse-papiers et le navigateur sont remplacés).
Adulte, à 100 % et 200 % (échelle Windows simulée), en grande et en petite fenêtre : deux colonnes ou carte sous le
texte, la carte et le QR code tiennent, le QR code affiché redonne exactement le lien, « Copier le lien » copie LE lien,
le bouton PayPal ouvre LE lien. Enfant : la page s'ouvre à la main, mais ni QR code ni bouton PayPal."""
import json, os, subprocess, sys, tempfile, threading, time
sys.stdout.reconfigure(encoding="utf-8")
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)

if len(sys.argv) < 3:                     # le lanceur : un passage isolé par cas (la page est gardée en mémoire sinon)
    ok = []
    for qui, echelle, taille in (("adulte", "1.0", "1000x680"), ("adulte", "1.0", "880x520"), ("adulte", "2.0", ""),
                                 ("enfant", "1.0", "1000x680")):
        r = subprocess.run([sys.executable, os.path.abspath(__file__), qui, echelle, taille], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=180)
        print(r.stdout.strip() or r.stderr[-600:])
        ok.append(r.returncode == 0)
    print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés (cas).")
    sys.exit(0 if all(ok) else 1)

QUI, ECHELLE, TAILLE = sys.argv[1], float(sys.argv[2]), (sys.argv[3] if len(sys.argv) > 3 else "")
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="soutien_page_")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(os.environ["JARVIS_DONNEES_ESSAI"], "journal.jsonl")
sys.path.insert(0, RACINE)
threading.Timer(150, lambda: os._exit(3)).start()
import tkinter
import jarvis_reglages_ui as ui
import jarvis_soutien as S
import jarvis_famille
ui.demarrage_windows = lambda *a, **k: None
jarvis_famille.enfant_actif = lambda: QUI == "enfant"
paypal, copies = [], []
S.ouvrir_paypal_vrai = S.ouvrir_paypal


def faux_paypal():
    if S.enfant():
        return False
    paypal.append(S.LIEN_SOUTIEN)
    return True


S.ouvrir_paypal = faux_paypal
tkinter.Misc.clipboard_clear = lambda self, **k: copies.clear()
tkinter.Misc.clipboard_append = lambda self, texte, **k: copies.append(texte)
res = {}
_init = tkinter.Tk.__init__


def init(self, *a, **k):
    _init(self, *a, **k)
    res["racine"] = self
    self.tk.call("tk", "scaling", ECHELLE * 96 / 72)


tkinter.Tk.__init__ = init
_geo = tkinter.Wm.wm_geometry


def geo(self, g=None):
    if g and "+" in str(g):
        g = str(g).split("+")[0] + "+-4000+40"
    return _geo(self, g)


tkinter.Wm.wm_geometry = geo
tkinter.Wm.geometry = geo
ui._fenetre["page"] = "Soutenir Jarvis"
ui.ouvrir()
for _ in range(100):
    time.sleep(0.1)
    if "racine" in res and ui._fenetre.get("ouverte"):
        break
time.sleep(2.5)
# 17/12/2026 : sous charge (8 essais à la fois) la fenêtre peut mettre plus de 10 s à tourner : on attend qu'elle
# tourne vraiment (une planification dans sa boucle réussit) avant de s'en servir. Les vérifications ne changent pas.
for _ in range(900):
    try:
        if "racine" in res and ui._fenetre.get("ouverte"):
            res["racine"].after(0, lambda: None)
            break
    except RuntimeError:
        pass
    time.sleep(0.1)
r = res["racine"]
ok, fait = [], threading.Event()


def verifier(bon, texte):
    ok.append(bool(bon))
    print(("OK   " if bon else "ÉCHEC") + f" [{QUI} {ECHELLE:g} {TAILLE or 'normale'}] " + texte, flush=True)


def tous(w):
    for e in w.winfo_children():
        yield e
        yield from tous(e)


def essai():
    try:
        if TAILLE:
            r.geometry(TAILLE)
        for _ in range(8):
            r.update()
            time.sleep(0.05)
        ws = list(tous(r))
        boutons = [w for w in ws if isinstance(w, tkinter.Canvas) and hasattr(w, "texte") and hasattr(w, "commande")]
        noms = [b.texte for b in boutons]
        coeur_titre = any(isinstance(w, tkinter.Label) and str(w.cget("text")) == "Ensemble, faisons évoluer Jarvis"
                          and w.winfo_ismapped() for w in ws)
        verifier(coeur_titre, "la page « Soutenir Jarvis » est ouverte, titre visible")
        if QUI == "enfant":
            verifier("Faire un don avec PayPal" not in noms, f"enfant : aucun bouton PayPal ({noms})")
            reserve = any("réservés aux adultes" in str(w.cget("text")) for w in ws if isinstance(w, tkinter.Label))
            verifier(reserve, "enfant : « Les dons sont réservés aux adultes »")
            verifier(not S.ouvrir_paypal() and not paypal, "enfant : PayPal refusé même appelé directement")
            return
        pp = next((b for b in boutons if b.texte == "Faire un don avec PayPal"), None)
        cp = next((b for b in boutons if b.texte == "Copier le lien"), None)
        verifier(pp is not None and cp is not None, f"boutons présents ({noms})")
        # les boutons : le texte tient, sans mot coupé
        import tkinter.font as tkf
        for b in boutons:
            for item in b.find_all():
                if b.type(item) == "text":
                    f = tkf.Font(root=r, font=b.itemcget(item, "font"))
                    place = float(b.itemcget(item, "width"))
                    x0, y0, x1, y1 = b.bbox(item)
                    verifier(all(f.measure(m) <= place + 1 for m in b.texte.split()) and x0 >= 0
                             and x1 <= b.winfo_width() + 1 and y1 <= b.winfo_height() + 1, f"bouton « {b.texte} » : texte entier")
        # la carte et le QR code
        etat = None
        for w in ws:
            if isinstance(w, tkinter.Frame) and w.winfo_ismapped() and w.grid_slaves():
                pass
        carte = next((w for w in ws if isinstance(w, tkinter.Canvas) and hasattr(w, "interieur") and
                      any(getattr(x, "texte", "") == "Faire un don avec PayPal" for x in tous(w.interieur))), None)
        verifier(carte is not None and carte.interieur.winfo_reqheight() + 2 * carte.marge <= carte.winfo_height() + 1,
                 "la carte de don montre tout son contenu (hauteur suivie)")
        qr = next((w for w in tous(carte.interieur) if isinstance(w, tkinter.Canvas) and w.find_all()
                   and not hasattr(w, "texte")), None)
        verifier(qr is not None and qr.winfo_width() <= carte.interieur.winfo_width() + 1, "le QR code tient dans la carte")
        cote = qr.winfo_width() if qr else 0
        ech = None
        for e_ in range(2, 12):
            if abs(33 * e_ + 2 * int(round(8 * r.winfo_fpixels("1i") / 96)) - cote) <= 2:
                ech = e_
        verifier(ech is not None, f"QR code à pixels entiers (côté {cote}, échelle {ech})")
        try:
            import zxingcpp, io, numpy as np, pygame
            import jarvis_soutien_ui as U
            img = pygame.image.load(io.BytesIO(U.qr_png(ech or 3)), "qr.png")
            gris = pygame.surfarray.array3d(img).transpose(1, 0, 2).mean(axis=2).astype(np.uint8)
            verifier([x.text for x in zxingcpp.read_barcodes(gris)] == [S.LIEN_SOUTIEN], "QR affiché décodé : LE lien exact")
        except ImportError:
            print("(zxing-cpp absent : décodage réel seulement dans l'environnement de développement)")
        # disposition : deux colonnes si la place le permet, sinon la carte sous le texte
        corps = carte.master
        infos = carte.grid_info()
        k = r.winfo_fpixels("1i") / 96
        seuil = int(600 * k)
        large = corps.winfo_width() >= seuil
        marge = abs(corps.winfo_width() - seuil) <= int(12 * k) + 1     # (petite marge : pas de va-et-vient)
        verifier((infos.get("column") == 1) == large or marge,
                 f"disposition {'deux colonnes' if infos.get('column') == 1 else 'carte sous le texte'} "
                 f"(largeur {corps.winfo_width()}, seuil {seuil})")
        if infos.get("column") == 1:
            verifier(carte.winfo_rootx() + carte.winfo_width() <= corps.winfo_rootx() + corps.winfo_width() + 1,
                     "deux colonnes : la carte ne dépasse pas à droite")
        # copier, PayPal
        cp.commande()
        r.update()
        verifier(copies == [S.LIEN_SOUTIEN], f"« Copier le lien » copie LE lien ({copies})")
        verifier(cp.texte.startswith("Lien copié"), "le bouton confirme la copie")
        pp.commande()
        verifier(paypal == [S.LIEN_SOUTIEN], "le bouton PayPal ouvre LE lien (navigateur remplacé)")
        # le survol du bouton PayPal
        pp._survol(True)
        r.update()
        verifier(pp.dessus and pp.find_all(), "survol du bouton PayPal : l'effet se dessine")
        pp._survol(False)
        # le bas de la page est accessible (défilement)
        toile = next((w for w in ws if isinstance(w, tkinter.Canvas) and w.winfo_width() > 300 and
                      w.cget("yscrollcommand")), None)
        if toile is not None:
            toile.yview_moveto(1.0)
            r.update()
            inter = next((w for w in ws if isinstance(w, tkinter.Canvas) and w.winfo_class() == "Canvas"
                          and w.winfo_width() == int(46 * r.winfo_fpixels("1i") / 96 + 0.5)), None)
            bas = carte.winfo_rooty() + carte.winfo_height()
            verifier(bas <= toile.winfo_rooty() + toile.winfo_height() + 2 or toile.yview()[1] >= 0.999,
                     "en bas de la page : tout est accessible par le défilement")
    except Exception:
        import traceback
        verifier(False, "erreur : " + traceback.format_exc()[-500:])
    finally:
        fait.set()


r.after(0, essai)
fait.wait(120)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.", flush=True)
os._exit(0 if ok and all(ok) else 1)
