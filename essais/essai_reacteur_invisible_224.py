# -*- coding: utf-8 -*-
"""2.24 : le réacteur n'envoie plus à Windows les images que personne ne peut voir (option éteinte par défaut).
Tout est simulé : fonctions extraites du source, faux Windows, fausse horloge. Aucune fenêtre, aucun jeu, aucune mesure.
    essai_reacteur_invisible_224.py [dossier du code]"""
import ast, collections, ctypes, ctypes.wintypes, json, os, sys, types
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARBRE = ast.parse(open(os.path.join(RACINE, "jarvis_affichage.py"), encoding="utf-8-sig").read())
MOI, JEU, AUTRE, BARRE = 10, 20, 30, 40
ECRAN, ECRAN2 = (0, 0, 1920, 1080), (1920, 0, 3840, 1080)
bons, rates = [], []


def ok(quoi, test):
    try:
        r = test()
        vrai, detail = r if isinstance(r, tuple) else (r, "")
    except Exception as e:
        vrai, detail = False, f"{type(e).__name__} : {e}"
    (bons if vrai else rates).append(quoi)
    print("  ok   " if vrai else "  NON  ", quoi, "" if vrai else f"| {detail}")


class Windows:
    """Les fenêtres, de la plus haute à la plus basse : numéro -> rectangle, style, classe."""
    def __init__(self, devant=JEU, ordre=(BARRE, JEU, AUTRE, MOI), style=0, rect=ECRAN, moi=(1500, 600, 1900, 1050), classe="Jeu",
                 visible=True, cache=0, region=0):
        self.devant, self.ordre = devant, list(ordre)
        self.rects = {MOI: moi, JEU: rect, AUTRE: (100, 100, 900, 700), BARRE: (0, 1040, 1920, 1080)}
        self.style, self.classe, self.vu, self.cache, self.region, self.appels = style, classe, visible, cache, region, 0
        self.moi_visible = True

    def GetForegroundWindow(self):
        self.appels += 1
        return self.devant

    def GetClassNameW(self, h, tampon, n): tampon.value = self.classe

    def IsWindowVisible(self, h): return self.moi_visible if h == MOI else self.vu

    def GetWindowLongW(self, h, i): return self.style

    def GetWindowRgnBox(self, h, r): return self.region

    def GetWindow(self, h, sens):
        i = self.ordre.index(h) + (-1 if sens == 3 else 1)
        return self.ordre[i] if 0 <= i < len(self.ordre) else None

    def GetWindowRect(self, h, r):
        o = r._obj
        o.left, o.top, o.right, o.bottom = self.rects[h]
        return 1

    def MonitorFromWindow(self, h, d): return 2 if self.rects[h][0] >= 1920 else 1

    def GetMonitorInfoW(self, m, i):
        r = i._obj.rcMonitor
        r.left, r.top, r.right, r.bottom = ECRAN2 if m == 2 else ECRAN
        return 1

    def DwmGetWindowAttribute(self, h, n, valeur, taille):
        valeur._obj.value = self.cache
        return 0


class Fin(Exception):
    pass


class Horloge:
    t = 1000.0


class Charge:
    vus = []

    def __init__(self, raison): Charge.vus = []

    def observer(self, *a): Charge.vus.append(Horloge.t)


def monde(fenetres, option=True):
    """La vraie boucle lancer() et les vraies fonctions, entourées de faux."""
    horloge = types.SimpleNamespace(time=lambda: Horloge.t, monotonic=lambda: Horloge.t, perf_counter=lambda: Horloge.t,
                                    sleep=lambda s: setattr(Horloge, "t", Horloge.t + s))
    Horloge.t, ticks = 1000.0, []

    class Clock:
        def tick(self, images):
            ticks.append((round(Horloge.t, 4), images))
            Horloge.t += 1.0 / images
    e = {"ctypes": ctypes, "time": horloge, "os": types.SimpleNamespace(path=types.SimpleNamespace(getmtime=lambda f: 1)), "json": json,
         "open": lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError()), "_ecrans": fenetres, "_dwm": fenetres,
         "user32": types.SimpleNamespace(PostMessageW=lambda *a: 1), "_mode_jeu_actif": lambda: False, "print": lambda *a, **k: None,
         "pygame": types.SimpleNamespace(time=types.SimpleNamespace(Clock=Clock)), "DUREE_NAISSANCE": 2.4, "DUREE_ALERTE": 5.0, "DUREE_FERMETURE": 0.7,
         "jarvis_claude": types.SimpleNamespace(MODE_LEGER_FICHIER="fictif", niveau_musique=0.0)}
    sys.modules["jarvis_leger"] = types.SimpleNamespace(ChargeDurable=Charge, actif=lambda x: False, allure_legere=lambda x: False)
    corps = [n for n in ARBRE.body if getattr(n, "name", "") in ("_INFO_ECRAN", "recouvert") or isinstance(n, ast.Assign)
             and getattr(n.targets[0], "id", "") in ("_FENETRES_BUREAU", "ECONOMIE_INVISIBLE", "ENVOI_INVISIBLE_S")]
    classe = next(n for n in ARBRE.body if getattr(n, "name", "") == "Affichage")
    voulues = [m for m in classe.body if getattr(m, "name", "") in ("lancer", "_images_tenables", "_personne_ne_voit", "_envoi_inutile")]
    corps.append(ast.ClassDef(name="Boucle", bases=[], keywords=[], body=voulues, decorator_list=[], type_params=[]))
    exec(compile(ast.fix_missing_locations(ast.Module(corps, type_ignores=[])), "affichage", "exec"), e)
    e["defaut"] = e["ECONOMIE_INVISIBLE"]
    e["ECONOMIE_INVISIBLE"] = option
    b = e["Boucle"]()
    b.__dict__.update(hwnd=MOI, _fermeture=None, _quitter=True, _dernier_premier_plan=0.0, _alerte=-100.0, glisse=None, _saisie=None, t0=900.0,
                      _forme=1.0, _dernier_actif=0.0, _derriere=False, _cachee=False, _compo=types.SimpleNamespace(halo_surface="ancien"),
                      _fonds_lisibles=[], images=[], envois=[], ticks=ticks, _premier_plan=lambda: None, _evenements=lambda: None,
                      _veille_profonde=lambda m: False)
    b.image = lambda: (b.images.append(Horloge.t), b._fonds_lisibles.append(1))
    b._montrer = lambda: (b.envois.append((Horloge.t, b._compo.halo_surface)), setattr(b, "_fonds_lisibles", []))
    b.src = types.SimpleNamespace(etat_actuel="reponse", texte_depuis=0.0, IMAGES_ACTIF=30, IMAGES_MAIN=60, IMAGES_VEILLE=10, IMAGES_VEILLE_LONGUE=8,
                                  IMAGES_VEILLE_PROFONDE=5)
    return e, b


def tourner(b, duree, chaque=None):
    fin = Horloge.t + duree

    def battre():
        if Horloge.t >= fin - 1e-9:
            raise Fin
        if chaque:
            chaque()
    b.src.battre = battre
    try:
        b.lancer()
    except Fin:
        pass
    return b


def cas(option=True, duree=5, fenetres=None, chaque=None, **etats):
    f = fenetres or Windows()
    e, b = monde(f, option)
    b.__dict__.update(etats)
    tourner(b, duree, (lambda: chaque(b, f)) if chaque else None)
    return b


ok("option éteinte dans le code livré", lambda: monde(Windows())[0]["defaut"] is False)


def eteinte():
    f = Windows()
    b = cas(False, fenetres=f, _derriere=True, _cachee=True)
    return len(b.envois) == len(b.images) > 100 and f.appels == 0, (len(b.envois), len(b.images), f.appels)


ok("éteinte : une image dessinée, une image envoyée, et Windows n'est pas interrogé", eteinte)
ok("allumée, réacteur visible : toutes les images sont envoyées", lambda: (lambda b: (len(b.envois) == len(b.images), len(b.envois)))(cas()))


def derriere():
    b = cas(_derriere=True)
    return 4 <= len(b.envois) <= 6 and len(b.images) > 100 and len(b._fonds_lisibles) <= 1, (len(b.envois), len(b.images), len(b._fonds_lisibles))


ok("derrière un jeu en plein écran : tout est calculé, une image par seconde est envoyée, rien ne s'accumule", derriere)
ok("la cadence est exactement la même, option allumée ou non", lambda: cas(_derriere=True).ticks == cas(False, _derriere=True).ticks)
ok("aussi en veille", lambda: (lambda v: cas(_derriere=True, chaque=v).ticks == cas(False, _derriere=True, chaque=v).ticks)(
    lambda b, f: setattr(b.src, "etat_actuel", "veille")))


def retour():
    """Le jeu se ferme au bout de 2,5 s : l'image suivante part tout de suite, avec un halo neuf."""
    quand = []

    def chaque(b, f):
        if Horloge.t >= 1002.5 and not quand:
            f.devant = AUTRE
            quand.append(Horloge.t)
    b = cas(_derriere=True, chaque=chaque)
    apres = [x for x in b.envois if x[0] >= quand[0]]
    dessinees = [t for t in b.images if t >= quand[0]]
    return apres[0] == (quand[0], None) and len(apres) == len(dessinees), (quand, apres[:2])


ok("retour au Bureau : reprise automatique dès l'image suivante", retour)


def cachee():
    f = Windows(devant=AUTRE)
    f.moi_visible = False
    b = cas(fenetres=f, _cachee=True)
    return 4 <= len(b.envois) <= 6, len(b.envois)


ok("« cache-toi » : une image par seconde est envoyée", cachee)
ok("noté caché, mais affiché par Windows : toutes les images sont envoyées", lambda: (lambda b: len(b.envois) == len(b.images))(
    cas(fenetres=Windows(devant=AUTRE), _cachee=True)))
ok("fermeture de Jarvis : l'animation est envoyée en entier", lambda: (lambda b: len(b.envois) == len(b.images))(
    cas(_derriere=True, _fermeture=1000.0, _quitter=False)))
ok("invisible : le PC n'est pas jugé sur des images non envoyées", lambda: (cas(_derriere=True).envois and not Charge.vus, len(Charge.vus)))
ok("visible : le PC est jugé comme avant", lambda: (len(cas().images) == len(Charge.vus), len(Charge.vus)))
ok("« montre-toi », déplacement, menu ou saisie : toutes les images", lambda: all(
    (lambda b: len(b.envois) == len(b.images))(cas(_derriere=True, **x)) for x in
    ({"_montre_jusqua": 2000.0}, {"glisse": (0, 0)}, {"_menu_ouvert": {}}, {"_saisie": ""})))


def couvert(**k):
    return monde(Windows(**k))[0]["recouvert"](MOI)


ok("un jeu opaque en plein écran, sur le même écran et au-dessus : recouvert", lambda: couvert() is True)
for quoi, k in (("le réacteur est au-dessus du jeu", dict(ordre=(BARRE, MOI, JEU))), ("il est sur l'autre écran", dict(moi=(2500, 600, 2900, 1050))),
                ("il est à cheval sur deux écrans", dict(moi=(1700, 600, 2100, 1050))), ("la fenêtre n'occupe pas tout l'écran", dict(rect=(0, 0, 1920, 1040))),
                ("fenêtre à transparence", dict(style=0x80000)), ("fenêtre sans surface propre", dict(style=0x200000)), ("couche d'effet", dict(style=0x20)),
                ("fenêtre outil", dict(style=0x80)), ("fenêtre découpée", dict(region=3)), ("fenêtre invisible", dict(visible=False)),
                ("fenêtre masquée par Windows", dict(cache=1)), ("le Bureau", dict(classe="WorkerW")), ("le réacteur lui-même", dict(devant=MOI)),
                ("aucune fenêtre", dict(devant=0))):
    ok("au moindre doute, il est dessiné : " + quoi, lambda k=k: couvert(**k) is False)


def panne():
    f = Windows()
    f.GetWindowRect = lambda *a: 1 / 0
    return monde(f)[0]["recouvert"](MOI) is False


ok("Windows ne répond pas : il est dessiné", panne)
print(f"\n{len(bons)} réussis, {len(rates)} ratés.")
sys.exit(1 if rates else 0)
