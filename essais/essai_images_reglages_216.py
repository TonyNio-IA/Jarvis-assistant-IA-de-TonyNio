# -*- coding: utf-8 -*-
"""2.16 (sujet 1) : « image "pyimageN" does not exist » dans les réglages.
Cause reproduite : les images du soutien (cœur du menu, QR code…) étaient gardées d'une fenêtre de réglages à la suivante ;
chaque fenêtre a son propre interpréteur Tk, l'image de l'ancienne n'existe plus dans la nouvelle.
Essai : copie isolée, fenêtre HORS ÉCRAN, aucune vraie donnée. Ouvre puis ferme les réglages sur CHAQUE rubrique, deux tours
de suite, et vérifie à chaque fois : aucun message « does not exist », toutes les images des widgets existent, la rubrique
« Soutenir Jarvis » a son cœur et son QR code. Puis le scénario minimal de la cause (2 fenêtres Tk de suite).

27/12/2026 (2.24) : ISOLATION ET SUIVI PAR PHASE. Un premier passage a été coupé à 420 s (vert à un autre tour). Avant, le
fil principal gardait la racine Tk de chaque fenêtre (res["racine"], r) et l'appelait (after) depuis un autre fil que le
sien : la racine et son interpréteur étaient libérés plus tard hors du fil de la fenêtre, un appel envoyé à une boucle Tk
qui se termine attend sans limite, et une fenêtre restée ouverte faisait attendre 90 + 60 + 30 s CHAQUE rubrique suivante.
Maintenant : l'examen (mêmes contrôles, mêmes rappels, mêmes vrais widgets) est programmé DANS le fil de la fenêtre, au
début de sa vraie boucle Tk ; le fil principal ne touche plus aucun objet Tk ; une fenêtre qui ne s'ouvre pas (fil arrêté,
ancienne fenêtre encore là) est signalée tout de suite ; une fenêtre qui ne se referme pas est signalée et fermée par
« ferme tes réglages » (ui.fermer) pour ne pas bloquer la suivante. Chaque rubrique écrit ses phases (ETAPE-UI … | temps
écoulé, et une ligne PHASES) : un passage coupé dit où il s'est arrêté."""
import io, os, sys, tempfile, threading, time, weakref
sys.stdout.reconfigure(encoding="utf-8")
T0 = time.monotonic()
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
# L'essai de la rubrique en cours : uniquement des événements, des nombres et des textes, JAMAIS un objet Tk (le fil principal
# ne doit garder aucune racine : elle est créée, examinée et libérée dans le fil de sa fenêtre).
courant = {"essai": None}
DELAI_REGARD_MS = 800        # délai inchangé, compté directement depuis le démarrage de la boucle
EXAMINES = []                # (rubrique, examen fait dans le fil de sa fenêtre ?)
_init = tkinter.Tk.__init__


def _du_fil_de_la_fenetre():
    fil = ui._fenetre.get("fil")
    return fil is not None and threading.current_thread() is fil


def repere(essai, phase):
    print(f"ETAPE-UI {essai['etiquette']} {phase} | {essai['page']} | {time.monotonic() - T0:.0f} s", flush=True)


def init(self, *a, **k):
    _init(self, *a, **k)
    essai = courant["essai"]
    if essai is not None and "t_tk" not in essai and _du_fil_de_la_fenetre():
        essai["t_tk"] = time.monotonic()
        # témoin SANS référence forte (diagnostic) : quand et dans quel fil la racine est vraiment libérée
        essai["temoin"] = weakref.ref(self, lambda _r, e=essai: e.update(t_libre=time.monotonic(),
                                                                         fil_libre=threading.current_thread().name))
        repere(essai, "tk-cree")
tkinter.Tk.__init__ = init
_boucle = tkinter.Misc.mainloop


def boucle(self, n=0):
    """La vraie boucle de la fenêtre démarre : l'examen est programmé ici, dans le fil de la fenêtre (aucun appel croisé)."""
    essai = courant["essai"]
    if (essai is not None and "t_boucle" not in essai and isinstance(self, tkinter.Tk) and essai.get("t_tk")
            and _du_fil_de_la_fenetre()):
        try:
            self.after(DELAI_REGARD_MS, lambda: regard(self, essai))
            essai["t_boucle"] = time.monotonic()
            repere(essai, "boucle")
            essai["ouverte"].set()
        except tkinter.TclError as e:          # racine déjà détruite avant sa boucle : la fenêtre ne s'est pas ouverte
            essai["cause"] = f"racine détruite avant sa boucle ({e})"
    return _boucle(self, n)
tkinter.Misc.mainloop = boucle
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


def ouvrir_sur(page, essai):
    """Ouvre les réglages sur « page ». Vrai dès que la boucle Tk de la NOUVELLE fenêtre tourne (90 s au plus, comme avant).
    Faux tout de suite si aucune nouvelle fenêtre n'est partie ou si son fil s'est arrêté avant sa boucle."""
    precedent = ui._fenetre.get("fil")
    courant["essai"] = essai
    ui._fenetre["page"] = page
    ui.ouvrir()
    fil = ui._fenetre.get("fil")
    if fil is None or fil is precedent:
        essai["cause"] = "aucune nouvelle fenêtre : l'ancienne est encore ouverte"
        return False
    essai["fil"] = fil
    fin = time.monotonic() + 90
    while not essai["ouverte"].wait(0.1):
        if not fil.is_alive():
            if not essai["ouverte"].is_set():
                e = ui._fenetre.get("echec")
                essai.setdefault("cause", "fil de la fenêtre arrêté avant sa boucle" + (f" ({e[1]})" if e else ""))
                return False
            break
        if time.monotonic() >= fin:
            essai["cause"] = "boucle Tk pas atteinte en 90 s"
            return False
    return True


def regard(r, essai):
    """Dans le fil de la fenêtre, comme avant : 5 rafraîchissements, puis les images de tous les vrais widgets."""
    out, page = essai["out"], essai["page"]
    essai["t_regard"] = time.monotonic()
    EXAMINES.append((page, threading.current_thread() is (essai.get("fil") or ui._fenetre.get("fil"))))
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
    essai["t_examen"] = time.monotonic()
    essai["fait"].set()
    r.after(50, r.destroy)


def attendre_fermeture(essai, demander):
    """Le fil de la fenêtre a fini (30 s au plus, comme avant). Sinon « ferme tes réglages » et 10 s encore. Vrai si fermée."""
    fil = essai.get("fil")
    if fil is None:
        return not ui._fenetre.get("ouverte")
    if demander:
        essai["fermer_demande"] = ui.fermer()
    fil.join(30)
    if fil.is_alive() and not essai.get("fermer_demande"):
        essai["cause_fermeture"] = "toujours ouverte après 30 s : « ferme tes réglages » demandé"
        essai["fermer_demande"] = ui.fermer()
        fil.join(10)
    ferme = not fil.is_alive()
    if essai.get("fermer_demande"):
        ui._fenetre.pop("a_fermer", None)        # la demande de l'essai ne doit pas détruire la fenêtre suivante
    if not ferme:
        essai["cause_fermeture"] = "fil de la fenêtre toujours vivant après 40 s"
    essai["t_ferme"] = time.monotonic()
    return ferme and not essai.get("cause_fermeture")


def examiner(essai):
    fait = essai["fait"].wait(60)
    repere(essai, 'fermeture')
    if not fait:
        essai["cause_fermeture"] = "examen pas fait en 60 s : « ferme tes réglages » demandé"
    essai["ferme"] = attendre_fermeture(essai, demander=not fait)
    return essai["out"]


def phases(essai):
    t0 = essai["t0"]

    def d(cle):
        v = essai.get(cle)
        return f"{v - t0:.1f} s" if v else "-"
    libre = f"oui ({essai['fil_libre']})" if essai.get("t_libre") else "pas encore"
    print(f"PHASES {essai['etiquette']} {essai['page']} : racine Tk {d('t_tk')} · boucle {d('t_boucle')} · examen "
          f"{d('t_regard')} à {d('t_examen')} · fermée {d('t_ferme')} · racine libérée {libre}", flush=True)


PAGES = ["Accueil", "Assistants", "Mémoire", "Son", "Conversation vocale", "Apparence", "Profils", "Comptes", "Rapports",
         "Historique", "Système", "Alertes", "Santé", "Assistance", "Aide", "Soutenir Jarvis", "À propos"]
sys.stdout = tee
ouvertes = 0
for tour in (1, 2):
    for numero, page in enumerate(PAGES, 1):
        essai = {"page": page, "etiquette": f"{tour}/2 {numero}/17", "ouverte": threading.Event(),
                 "fait": threading.Event(), "out": {}, "t0": time.monotonic()}
        debut = len(tee.texte)
        repere(essai, 'ouverture')
        if not ouvrir_sur(page, essai):
            verifier(f"tour {tour} · {page} : la fenêtre s'ouvre", False, essai.get("cause", ""))
            attendre_fermeture(essai, demander=True)      # ne pas laisser une fenêtre lente bloquer la rubrique suivante
            phases(essai)
            continue
        ouvertes += 1
        repere(essai, 'inspection')
        out = examiner(essai)
        if not ui._fenetre.get('ouverte'):
            repere(essai, 'terminee')
        ecrit = "".join(tee.texte[debut:])
        verifier(f"tour {tour} · {page} : aucune erreur « does not exist »", "does not exist" not in ecrit and "erreur" not in out,
                 (ecrit.strip()[-200:] or out.get("erreur", "")))
        verifier(f"tour {tour} · {page} : toutes les images existent", out.get("vues", 0) > 0 and not out.get("mortes"),
                 f"{out.get('vues')} images, mortes : {out.get('mortes')}")
        if page == "Soutenir Jarvis":
            verifier(f"tour {tour} · Soutenir Jarvis : page construite (PayPal / QR code)", out.get("soutien"))
        verifier(f"tour {tour} · {page} : la fenêtre se referme", essai["ferme"], essai.get("cause_fermeture", ""))
        phases(essai)
courant["essai"] = None
sys.stdout = tee.vrai
verifier("chaque examen fait dans le fil de sa propre fenêtre (aucun appel Tk depuis le fil principal)",
         len(EXAMINES) == ouvertes and all(ok for _, ok in EXAMINES),
         f"{len(EXAMINES)} examens pour {ouvertes} fenêtres ; hors fil : {[p for p, ok in EXAMINES if not ok]}")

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
