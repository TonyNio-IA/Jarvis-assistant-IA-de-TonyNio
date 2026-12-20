# -*- coding: utf-8 -*-
"""2.16 (sujet 1) : « image "pyimageN" does not exist » dans les réglages.
Cause reproduite : les images du soutien (cœur du menu, QR code…) étaient gardées d'une fenêtre de réglages à la suivante ;
chaque fenêtre a son propre interpréteur Tk, l'image de l'ancienne n'existe plus dans la nouvelle.
Essai : copie isolée, fenêtre HORS ÉCRAN, aucune vraie donnée. Ouvre puis ferme les réglages sur CHAQUE rubrique, deux tours
de suite, et vérifie à chaque fois : aucun message « does not exist », toutes les images des widgets existent, la rubrique
« Soutenir Jarvis » a son cœur et son QR code. Puis le scénario minimal de la cause (2 fenêtres Tk de suite)."""
import io, os, sys, tempfile, threading, time
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(tempfile.mkdtemp(prefix="images_reglages_"), "journal.jsonl")
# 19/12/2026 : les fichiers de données (réglages, rapports, conversation…) vont dans une copie provisoire. Sans cela, sur un
# PC neuf (essais de GitHub), ouvrir les rubriques créait rapports.json et chat_assistance.json dans le vrai dossier.
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="images_reglages_donnees_")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tkinter
import jarvis_reglages_ui as ui
import jarvis_soutien_ui as S

BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if detail else "")


class Tee(io.TextIOBase):                        # garde tout ce que les réglages écrivent (leurs erreurs passent par print)
    def __init__(self, vrai):
        self.vrai, self.texte = vrai, []

    def write(self, s):
        self.texte.append(s)
        return self.vrai.write(s)

    def flush(self):
        self.vrai.flush()


tee = Tee(sys.stdout)
_lire_origine = ui._lire
ui._lire = lambda: dict(_lire_origine(), mode_avance=True)
res = {}
_init = tkinter.Tk.__init__


def init(self, *a, **k):
    _init(self, *a, **k)
    res["racine"] = self
tkinter.Tk.__init__ = init
_geo = tkinter.Wm.wm_geometry


def geo(self, g=None):
    if g and "+" in str(g):
        g = str(g).split("+")[0] + "+-4000+40"
    return _geo(self, g)
tkinter.Wm.wm_geometry = geo
tkinter.Wm.geometry = geo


def tous(w):
    out = []
    for c in w.winfo_children():
        out.append(c)
        out.extend(tous(c))
    return out


def images_mortes(r):
    """Images demandées par les widgets ou les dessins mais absentes de l'interpréteur Tk de cette fenêtre."""
    noms = set(r.tk.call("image", "names"))
    mortes, vues = [], 0
    for w in [r] + tous(r):
        try:
            if isinstance(w, tkinter.Canvas):
                for i in w.find_all():
                    if w.type(i) == "image":
                        n = str(w.itemcget(i, "image"))
                        vues += 1
                        if n and n not in noms:
                            mortes.append(n)
            elif "image" in w.keys():
                n = str(w.cget("image"))
                if n:
                    vues += 1
                    if n not in noms:
                        mortes.append(n)
        except tkinter.TclError:
            pass
    return mortes, vues


def ouvrir_sur(page):
    res.pop("racine", None)
    ui._fenetre["page"] = page
    ui.ouvrir()
    for _ in range(900):
        time.sleep(0.1)
        try:
            if "racine" in res and ui._fenetre.get("ouverte"):
                res["racine"].after(0, lambda: None)
                return res["racine"]
        except RuntimeError:
            pass
    return None


def repere(phase):
    print(f"ETAPE-UI {tour}/2 {PAGES.index(page)+1}/17 {phase}", flush=True)


def examiner(r, page):
    fait, out = threading.Event(), {}

    def regard():
        try:
            for _ in range(5):
                r.update()
                time.sleep(0.05)
            out["mortes"], out["vues"] = images_mortes(r)
            if page == "Soutenir Jarvis":
                textes = " ".join(str(w.cget("text")) for w in tous(r) if "text" in w.keys())
                out["soutien"] = "PayPal" in textes or "QR" in textes
        except Exception as e:
            import traceback
            out["erreur"] = traceback.format_exc()[-400:]
        fait.set()
        r.after(50, r.destroy)
    r.after(800, regard)
    fait.wait(60)
    repere('fermeture')
    for _ in range(300):                         # la fenêtre est vraiment fermée (le fil de Tk a fini)
        if not ui._fenetre.get("ouverte"):
            break
        time.sleep(0.1)
    return out


PAGES = ["Accueil", "Assistants", "Mémoire", "Son", "Conversation vocale", "Apparence", "Profils", "Comptes", "Rapports",
         "Historique", "Système", "Alertes", "Santé", "Assistance", "Aide", "Soutenir Jarvis", "À propos"]
sys.stdout = tee
for tour in (1, 2):
    for page in PAGES:
        debut = len(tee.texte)
        repere('ouverture')
        r = ouvrir_sur(page)
        if r is None:
            verifier(f"tour {tour} · {page} : la fenêtre s'ouvre", False)
            continue
        repere('inspection')
        out = examiner(r, page)
        if not ui._fenetre.get('ouverte'):
            repere('terminee')
        ecrit = "".join(tee.texte[debut:])
        verifier(f"tour {tour} · {page} : aucune erreur « does not exist »", "does not exist" not in ecrit and "erreur" not in out,
                 (ecrit.strip()[-200:] or out.get("erreur", "")))
        verifier(f"tour {tour} · {page} : toutes les images existent", out.get("vues", 0) > 0 and not out.get("mortes"),
                 f"{out.get('vues')} images, mortes : {out.get('mortes')}")
        if page == "Soutenir Jarvis":
            verifier(f"tour {tour} · Soutenir Jarvis : page construite (PayPal / QR code)", out.get("soutien"))
sys.stdout = tee.vrai

# scénario minimal de la cause, hors des réglages
r1 = tkinter.Tk()
tkinter.Label(r1, image=S.image_coeur(20, "#ff4060")).pack()
r1.update()
r1.destroy()
r2 = tkinter.Tk()
try:
    tkinter.Label(r2, image=S.image_coeur(20, "#ff4060")).pack()
    tkinter.Label(r2, image=S.image_qr(2)).pack()
    ok = True
except tkinter.TclError as e:
    ok = str(e)
verifier("cœur et QR code réutilisés dans une 2e fenêtre Tk : fabriqués à nouveau", ok is True, ok)
r2.destroy()
print(f"{len(BONS)} / {len(BONS) + len(RATES)} essais réussis.")
sys.stdout.flush()
os._exit(1 if RATES else 0)
