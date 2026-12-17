# -*- coding: utf-8 -*-
"""Essai 17/12/2026 : récupération de la version précédente depuis la publication officielle SIGNÉE (jarvis_recuperation.py)
et son emploi par le gardien quand la copie locale est absente ou inutilisable (transition 2.14 -> 2.15).
Tout se passe dans des dossiers provisoires, avec un faux GitHub et une fausse horloge : aucun vrai fichier de Jarvis,
aucun réglage, aucun processus n'est touché. (Un essai réel sur la vraie release v2.14 est fait à part, dans le Bac à sable.)"""
import hashlib, importlib.util, io, json, os, shutil, stat, subprocess, sys, tempfile, threading, urllib.error, zipfile

sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
reussis, rates = 0, []


def verifier(nom, cond, detail=""):
    global reussis
    if cond:
        reussis += 1
        print("  ok  ", nom)
    else:
        rates.append(nom)
        print("  RATÉ", nom, f" [{detail}]" if detail else "")


# ---------------------------------------------------------------- charger les modules dans un dossier provisoire
def charger(tmp):
    for n in ("jarvis_gardien.py", "jarvis_recuperation.py"):
        shutil.copy2(os.path.join(RACINE, n), os.path.join(tmp, n))
    sys.modules.pop("jarvis_recuperation", None)
    sys.path.insert(0, tmp)
    spec = importlib.util.spec_from_file_location("gard_recup", os.path.join(tmp, "jarvis_gardien.py"))
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    import jarvis_recuperation as R
    return g, R


class Horloge:
    def __init__(self):
        self.t = 1_800_000_000.0
    def time(self): return self.t
    def sleep(self, s): self.t += s
    def strftime(self, f, *a): return "20261217"
    def __getattr__(self, n): return getattr(__import__("time"), n)


# ---------------------------------------------------------------- faux GitHub
BONNE, FAUSSE = b"BONNE-SIGNATURE", b"FAUSSE"


def fabriquer_version(version, corrompre=None, en_plus=False, sans_claude_dans_manifeste=False, version_ecrite=None):
    fichiers = {"jarvis_reacteur.py": f"# reacteur {version}\n", "jarvis_gardien.py": f"# gardien {version}\n",
                "jarvis_claude.py": f'VERSION = "{version_ecrite or version}"\n', "jarvis_outils.py": f"# outils {version}\n"}
    code = {n: hashlib.sha256(c.replace("\r\n", "\n").encode()).hexdigest().upper() for n, c in fichiers.items()}
    code["config.exemple.json"] = "A" * 64
    if sans_claude_dans_manifeste:
        code.pop("jarvis_claude.py")
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        for n, c in fichiers.items():
            z.writestr(f"Projet-{version}/{n}", "CORROMPU\n" if n == corrompre else c)
        z.writestr(f"Projet-{version}/docs/lisez.md", "x")
        if en_plus:
            z.writestr(f"Projet-{version}/jarvis_en_trop.py", "# en trop\n")
    manifeste = json.dumps({"etiquette": f"v{version}", "version": version, "code": code}).encode()
    return manifeste, tampon.getvalue()


class Monde:
    """Ce que GitHub renvoie, et ce qui a été demandé."""
    def __init__(self, R, **options):
        self.R, self.appels, self.panne = R, [], None
        self.manifeste, self.archive = fabriquer_version("2.14", **{k: v for k, v in options.items() if k not in ("etiquette", "signature", "zip_brut", "numero")})
        if options.get("etiquette"):
            self.manifeste = json.dumps({**json.loads(self.manifeste), "etiquette": options["etiquette"]}).encode()
        if options.get("numero"):
            self.manifeste = json.dumps({**json.loads(self.manifeste), "version": options["numero"]}).encode()
        self.signature = options.get("signature", BONNE)
        if options.get("zip_brut") is not None:
            self.archive = options["zip_brut"]
        self.libere = threading.Event()
        self.libere.set()
        R.verifier_signature = lambda donnees, signature: "essai" if signature == BONNE else None
        R.telecharger_octets = self.octets
        R.telecharger_vers = self.vers

    def octets(self, adresse, timeout=30, maximum=2_000_000):
        self.appels.append(adresse)
        if self.panne == "internet":
            raise self.R.Echec("internet", "pas de réseau")
        if self.panne == "github":
            raise self.R._classer(urllib.error.HTTPError(adresse, 503, "indisponible", {}, None))
        return self.manifeste if adresse.endswith("manifeste.json") else self.signature

    def vers(self, adresse, chemin, maximum_mo=0, delai_total=0):
        self.appels.append(adresse)
        self.libere.wait(30)
        if self.panne == "coupe":
            with open(chemin, "wb") as f:
                f.write(self.archive[:50])
            raise self.R.Echec("interrompu", "téléchargement coupé")
        with open(chemin, "wb") as f:
            f.write(self.archive)
        return len(self.archive)


def dossier():
    return tempfile.mkdtemp(prefix="essai_recup_")


# ================================================================ 1. le module de récupération
print("1. récupération signée : chaque contrôle")
tmp = dossier()
g, R = charger(tmp)
destination = os.path.join(tmp, "version_precedente")


def tenter(nom, genre, **options):
    shutil.rmtree(destination, ignore_errors=True)
    m = Monde(R, **options)
    try:
        R.recuperer("2.14", destination, apres="2.15")
        verifier(f"{nom} : refusée", False, "aucune erreur")
        return
    except R.Echec as e:
        verifier(f"{nom} : refusée ({genre})", e.genre == genre, f"{e.genre} {e.detail}")
    restes = [n for n in os.listdir(tmp) if "version_precedente" in n]
    verifier(f"{nom} : aucun dossier ni fichier provisoire laissé", not restes, restes)


tenter("signature fausse", "signature", signature=FAUSSE)
tenter("manifeste d'une autre étiquette", "version", etiquette="v2.13")
tenter("manifeste d'un autre numéro", "version", numero="2.13")
tenter("programme abîmé dans l'archive", "corrompu", corrompre="jarvis_outils.py")
tenter("programme obligatoire absent du manifeste signé", "version", sans_claude_dans_manifeste=True)
tenter("programme en trop dans l'archive", "version", en_plus=True)
tenter("VERSION écrite ≠ version annoncée", "version", version_ecrite="2.13")
tenter("archive illisible", "corrompu", zip_brut=b"ceci n'est pas un zip")
m = Monde(R); m.panne = "internet"
shutil.rmtree(destination, ignore_errors=True)
try:
    R.recuperer("2.14", destination)
    verifier("sans Internet : refusée", False)
except R.Echec as e:
    verifier("sans Internet : refusée (internet), rien téléchargé", e.genre == "internet" and not os.path.exists(destination))
m = Monde(R); m.panne = "github"
try:
    R.recuperer("2.14", destination)
    verifier("GitHub en panne : refusée", False)
except R.Echec as e:
    verifier("GitHub en panne (503) : refusée (github)", e.genre == "github" and not os.path.exists(destination))
m = Monde(R); m.panne = "coupe"
try:
    R.recuperer("2.14", destination)
    verifier("téléchargement coupé : refusé", False)
except R.Echec as e:
    verifier("téléchargement coupé : refusé (interrompu), rien de gardé",
             e.genre == "interrompu" and not [n for n in os.listdir(tmp) if "version_precedente" in n])
m = Monde(R)
try:
    R.recuperer("2.14", destination, libre_minimum_mo=10 ** 9)
    verifier("disque presque plein : refusé", False)
except R.Echec as e:
    verifier("disque presque plein : refusé (disque), sans rien demander à GitHub", e.genre == "disque" and not m.appels)
try:
    R.recuperer("2.14; rd /s", destination)
    verifier("numéro de version piégé : refusé", False)
except R.Echec as e:
    verifier("numéro de version piégé : refusé", e.genre == "version" and not m.appels)

m = Monde(R)
shutil.rmtree(destination, ignore_errors=True)
r = R.recuperer("2.14", destination, apres="2.15")
infos = json.load(open(os.path.join(destination, "version.json"), encoding="utf-8"))
verifier("copie vérifiée : tous les programmes, rien d'autre",
         sorted(os.listdir(destination)) == sorted(["jarvis_reacteur.py", "jarvis_gardien.py", "jarvis_claude.py",
                                                    "jarvis_outils.py", "version.json"]), os.listdir(destination))
verifier("copie vérifiée : version.json (version, vers, fichiers, date, origine)",
         infos["version"] == "2.14" and infos["vers"] == "2.15" and infos["fichiers"] == 4 and infos["quand"] > 1_700_000_000
         and "signée" in infos["origine"], infos)
verifier("copie vérifiée : manifeste et signature demandés avant l'archive",
         m.appels[0].endswith("v2.14/manifeste.json") and m.appels[1].endswith("v2.14/manifeste.sig") and "tags/v2.14.zip" in m.appels[2])
verifier("copie vérifiée : aucun fichier provisoire", not [n for n in os.listdir(tmp) if n.startswith("version_precedente.")])

# ancienne copie bloquée : jamais écrasée à moitié
bloc = open(os.path.join(destination, "jarvis_claude.py"), "rb")           # fichier verrouillé (Windows)
try:
    m = Monde(R)
    try:
        R.recuperer("2.14", destination, apres="2.15")
        verifier("ancienne copie verrouillée : refusé", False)
    except R.Echec as e:
        verifier("ancienne copie verrouillée : refusé (disque), l'ancienne copie reste telle quelle",
                 e.genre == "disque" and os.path.isfile(os.path.join(destination, "version.json")), f"{e.genre} {e.detail}")
finally:
    bloc.close()
shutil.rmtree(tmp, ignore_errors=True)
sys.path.remove(tmp) if tmp in sys.path else None

# vraie signature : le manifeste PUBLIÉ de la 2.14 (copie des fichiers de la release) et les clés
print("2. vraie signature (manifeste publié de la 2.14)")
tmp = dossier()
g, R = charger(tmp)
fixture = os.path.join(RACINE, "essais", "fixtures_recuperation")
if not os.path.isdir(fixture):
    fixture = os.path.join(RACINE, "tests", "fixtures_recuperation")
donnees = open(os.path.join(fixture, "manifeste_2_14.json"), "rb").read()
signature = open(os.path.join(fixture, "manifeste_2_14.sig"), "rb").read()
verifier("la vraie signature de la 2.14 est reconnue", R.verifier_signature(donnees, signature) in ("principale", "secours"))
verifier("un seul octet changé : signature refusée", R.verifier_signature(donnees[:-1] + b"X", signature) is None)
verifier("signature d'un autre contenu : refusée", R.verifier_signature(donnees + b" ", signature) is None)
verifier("signature illisible : refusée", R.verifier_signature(donnees, b"pas du base64 !!") is None
         and R.verifier_signature(donnees, b"") is None and R.verifier_signature(donnees, None) is None)
import jarvis_maj
verifier("clés publiques identiques à celles de jarvis_maj", R.CLES_PUBLIQUES == jarvis_maj.CLES_PUBLIQUES)
verifier("dépôt identique à celui de jarvis_maj", R.DEPOT == jarvis_maj.DEPOT)
verifier("calcul d'empreinte identique à celui de jarvis_maj",
         R.empreinte_canonique("x.py", b"a\r\nb") == jarvis_maj.empreinte_canonique("x.py", b"a\r\nb")
         and R.empreinte_canonique("x.png", b"a\r\nb") == jarvis_maj.empreinte_canonique("x.png", b"a\r\nb"))
manifeste = json.loads(donnees)
verifier("le manifeste de la 2.14 liste les programmes obligatoires, étiquette v2.14",
         manifeste["etiquette"] == "v2.14" and all(n in manifeste["code"] for n in R.OBLIGATOIRES))
shutil.rmtree(tmp, ignore_errors=True)


# ================================================================ 3. le gardien
def faux_jarvis(tmp, version):
    for n in ("jarvis_reacteur.py", "jarvis_claude.py"):
        with open(os.path.join(tmp, n), "w", encoding="utf-8") as f:
            f.write(f'VERSION = "{version}"\n' if n == "jarvis_claude.py" else f"# {n} {version}\n")
    with open(os.path.join(tmp, "jarvis_gardien.py"), "w", encoding="utf-8") as f:
        f.write(f"# gardien {version}\n")
    os.makedirs(os.path.join(tmp, "profils"), exist_ok=True)
    os.makedirs(os.path.join(tmp, "memoires"), exist_ok=True)
    for rel, texte in (("config.json", '{"cle": "secret-perso"}'), ("profils/tonynio.json", '{"nom": "T"}'),
                       ("memoires/souvenirs.txt", "les souvenirs de la famille"), ("rappels.json", "[1,2]")):
        with open(os.path.join(tmp, rel), "w", encoding="utf-8") as f:
            f.write(texte)


def donnees_perso(tmp):
    r = {}
    for rel in ("config.json", "profils/tonynio.json", "memoires/souvenirs.txt", "rappels.json"):
        r[rel] = hashlib.sha256(open(os.path.join(tmp, rel), "rb").read()).hexdigest()
    return r


def systeme(version_installee="2.15", suivi=True):
    tmp = dossier()
    g, R = charger(tmp)
    h = Horloge()
    g.time = h
    faux_jarvis(tmp, version_installee)
    if suivi:
        with open(os.path.join(tmp, "mise_a_jour.json"), "w", encoding="utf-8") as f:
            json.dump({"depuis": "2.14", "vers": version_installee, "quand": "17/12/2026 14:38", "lance_le": h.t - 120}, f)
    return tmp, g, R, h


def trois_arrets(g, n=0):
    for _ in range(3):
        n = g.apres_arret(2, 20, n)
    return n


def version_de(tmp):
    return open(os.path.join(tmp, "jarvis_claude.py"), encoding="utf-8").read()


def fil_termine(g):
    f = g._recup.get("fil")
    if f is not None:
        f.join(30)


print("3. gardien : aucune copie locale (cas de la mise à jour 2.14 -> 2.15)")
tmp, g, R, h = systeme()
avant_perso = donnees_perso(tmp)
m = Monde(R)
g.preparer_recuperation()
marq = json.load(open(os.path.join(tmp, "recuperation_en_attente.json"), encoding="utf-8"))
verifier("marqueur écrit au démarrage (d'où l'on vient), sans Internet à ce moment-là",
         marq["avant"] == "2.14" and marq["apres"] == "2.15" and not m.appels, marq)
n = g.apres_arret(2, 20, 0)
fil_termine(g)
verifier("1er arrêt rapide : la copie est refaite en arrière-plan (une seule demande)", len(m.appels) == 3, m.appels)
verifier("la copie refaite est utilisable (même contrôles que la copie locale)", g.copie_utilisable() is not None)
n = g.apres_arret(2, 20, n)
n = g.apres_arret(2, 20, n)
verifier("3e arrêt rapide : retour réel à la 2.14", "2.14" in version_de(tmp) and not "2.15" in version_de(tmp), version_de(tmp))
verifier("programmes d'avant remis (réacteur et gardien 2.14)",
         "reacteur 2.14" in open(os.path.join(tmp, "jarvis_reacteur.py"), encoding="utf-8").read()
         and "gardien 2.14" in open(os.path.join(tmp, "jarvis_gardien.py"), encoding="utf-8").read())
verifier("réglages, profils, mémoires et rappels : octet pour octet identiques", donnees_perso(tmp) == avant_perso)
retour = json.load(open(os.path.join(tmp, "retour_version.json"), encoding="utf-8"))
verifier("la version refusée est notée (jamais réinstallée tout de suite)", retour["refusee"] == "2.15" and retour["revenue"] == "2.14", retour)
verifier("copies et marqueur nettoyés après le retour",
         not os.path.exists(os.path.join(tmp, "version_recuperee")) and not os.path.exists(os.path.join(tmp, "recuperation_en_attente.json")))
verifier("le journal raconte la récupération et le retour",
         "reprise sur la publication officielle signée" in open(os.path.join(tmp, "jarvis.log"), encoding="utf-8").read()
         and "retour à la version 2.14" in open(os.path.join(tmp, "jarvis.log"), encoding="utf-8").read())
shutil.rmtree(tmp, ignore_errors=True)

print("4. gardien : ancienne copie ET son version.json verrouillés (cas du point 1)")
tmp, g, R, h = systeme()
dest = os.path.join(tmp, "version_precedente")
os.makedirs(dest)
for n_, c in (("jarvis_reacteur.py", "# ancien\n"), ("jarvis_gardien.py", "# ancien gardien\n"), ("jarvis_claude.py", 'VERSION = "2.13"\n')):
    open(os.path.join(dest, n_), "w", encoding="utf-8").write(c)
json.dump({"version": "2.13", "vers": "2.14", "quand": int(h.t) - 99999, "fichiers": 3}, open(os.path.join(dest, "version.json"), "w", encoding="utf-8"))
verrou = open(os.path.join(dest, "version.json"), "rb")                 # le fichier ne peut ni être effacé ni modifié
try:
    verifier("copie d'une AUTRE mise à jour (2.13 pour la 2.14) : inutilisable pour la 2.15", g.copie_utilisable() is None)
    shutil.rmtree(dest, ignore_errors=True)
    verifier("(elle ne part vraiment pas : verrouillée)", os.path.isfile(os.path.join(dest, "version.json")))
    m = Monde(R)
    g.preparer_recuperation()
    n = trois_arrets(g)
    fil_termine(g)
    verifier("aucun retour vers la 2.13 (mauvaise version) : la 2.14 signée est reprise à la place",
             "2.14" in version_de(tmp) and "2.13" not in version_de(tmp), version_de(tmp))
    verifier("la copie verrouillée n'a pas été touchée", os.path.isfile(os.path.join(dest, "version.json")))
    # sans Internet : aucun retour du tout
    open(os.path.join(tmp, "jarvis_claude.py"), "w", encoding="utf-8").write('VERSION = "2.15"\n')
    open(os.path.join(tmp, "retour_version.json"), "w").close(); os.remove(os.path.join(tmp, "retour_version.json"))
    m = Monde(R); m.panne = "internet"
    shutil.rmtree(os.path.join(tmp, "version_recuperee"), ignore_errors=True)
    os.path.exists(os.path.join(tmp, "recuperation_en_attente.json")) or json.dump(
        {"avant": "2.14", "apres": "2.15", "quand": int(h.t)}, open(os.path.join(tmp, "recuperation_en_attente.json"), "w"))
    os.remove(os.path.join(tmp, "recuperation_essais.json")) if os.path.exists(os.path.join(tmp, "recuperation_essais.json")) else None
    g._recup["fil"] = None
    trois_arrets(g)
    verifier("verrouillée + sans Internet : aucun retour (jamais vers la 2.13)", '"2.15"' in version_de(tmp), version_de(tmp))
finally:
    verrou.close()
shutil.rmtree(tmp, ignore_errors=True)

print("5. gardien : échecs de récupération, jamais de blocage ni de boucle")
tmp, g, R, h = systeme()
m = Monde(R); m.panne = "internet"
g.preparer_recuperation()
trois_arrets(g); fil_termine(g)
verifier("sans Internet : pas de retour, la version installée reste en place", '"2.15"' in version_de(tmp))
verifier("sans Internet : une seule tentative", len([a for a in m.appels if a.endswith("manifeste.json")]) == 1, m.appels)
h.t += 60
trois_arrets(g); fil_termine(g)
verifier("encore 3 arrêts une minute après : pas de nouveau téléchargement (10 minutes entre deux essais)",
         len([a for a in m.appels if a.endswith("manifeste.json")]) == 1)
for _ in range(10):
    h.t += 700
    trois_arrets(g); fil_termine(g)
nb = len([a for a in m.appels if a.endswith("manifeste.json")])
verifier("au plus 6 téléchargements par jour, même avec des arrêts sans fin", nb == 6, nb)
verifier("marqueur toujours là (le retour reste possible plus tard)", os.path.exists(os.path.join(tmp, "recuperation_en_attente.json")))
m.panne = None
g.RECUP_PAR_JOUR = 99
h.t += 700
trois_arrets(g); fil_termine(g)
trois_arrets(g)
verifier("Internet revenu : la récupération réussit et le retour a lieu", "2.14" in version_de(tmp), version_de(tmp))
shutil.rmtree(tmp, ignore_errors=True)

tmp, g, R, h = systeme()
m = Monde(R, signature=FAUSSE)
g.preparer_recuperation()
trois_arrets(g); fil_termine(g)
verifier("signature fausse : jamais de retour, jamais de fichier restauré", '"2.15"' in version_de(tmp)
         and not os.path.exists(os.path.join(tmp, "version_recuperee")))
verifier("signature fausse : le refus est dit dans le journal",
         "signature" in open(os.path.join(tmp, "jarvis.log"), encoding="utf-8").read())
shutil.rmtree(tmp, ignore_errors=True)

tmp, g, R, h = systeme()
m = Monde(R)
m.libere.clear()                                                  # téléchargement très lent
g.RECUP_ATTENTE_RETOUR = 0.5
g.preparer_recuperation()
import time as _t
debut = _t.time()
trois_arrets(g)
verifier("téléchargement trop lent : le gardien n'attend que le délai prévu puis continue", _t.time() - debut < 5)
verifier("téléchargement trop lent : pas de retour tant que rien n'est vérifié", '"2.15"' in version_de(tmp))
m.libere.set()
fil_termine(g)
trois_arrets(g)
verifier("une fois le téléchargement fini et vérifié : le retour a lieu au passage suivant", "2.14" in version_de(tmp))
shutil.rmtree(tmp, ignore_errors=True)

tmp, g, R, h = systeme()
os.remove(os.path.join(tmp, "jarvis_recuperation.py"))
sys.modules.pop("jarvis_recuperation", None)
if tmp in sys.path:
    sys.path.remove(tmp)
sys.path[:] = [p for p in sys.path if not os.path.exists(os.path.join(p, "jarvis_recuperation.py")) or p == RACINE]
sys.path.remove(RACINE)                                           # plus aucun module de récupération trouvable
try:
    g.preparer_recuperation()
    trois_arrets(g)
    fil_termine(g)
    verifier("module de récupération absent : aucune exception, aucun retour", '"2.15"' in version_de(tmp))
finally:
    sys.path.insert(0, RACINE)
shutil.rmtree(tmp, ignore_errors=True)

print("6. gardien : copie locale, copies d'une autre mise à jour, validation")
tmp, g, R, h = systeme()
m = Monde(R)
dest = os.path.join(tmp, "version_precedente")
os.makedirs(dest)
for n_, c in (("jarvis_reacteur.py", "# loc\n"), ("jarvis_gardien.py", "# loc gardien\n"), ("jarvis_claude.py", 'VERSION = "2.14"\n')):
    open(os.path.join(dest, n_), "w", encoding="utf-8").write(c)
json.dump({"version": "2.14", "vers": "2.15", "quand": int(h.t) - 60, "fichiers": 3}, open(os.path.join(dest, "version.json"), "w", encoding="utf-8"))
g.preparer_recuperation()
verifier("copie locale utilisable : aucun marqueur, aucun Internet", not os.path.exists(os.path.join(tmp, "recuperation_en_attente.json")))
trois_arrets(g)
verifier("copie locale : retour comme avant, sans rien télécharger", "2.14" in version_de(tmp) and not m.appels)
shutil.rmtree(tmp, ignore_errors=True)

tmp, g, R, h = systeme()
m = Monde(R)
dest = os.path.join(tmp, "version_precedente")
os.makedirs(dest)
for n_, c in (("jarvis_reacteur.py", "# loc\n"), ("jarvis_gardien.py", "# loc gardien\n"), ("jarvis_claude.py", 'VERSION = "2.99"\n')):
    open(os.path.join(dest, n_), "w", encoding="utf-8").write(c)
json.dump({"version": "2.99", "vers": "2.15", "quand": int(h.t) - 60, "fichiers": 3}, open(os.path.join(dest, "version.json"), "w", encoding="utf-8"))
verifier("copie « plus récente » que la version installée : jamais utilisée", g.copie_utilisable() is None)
shutil.rmtree(tmp, ignore_errors=True)

tmp, g, R, h = systeme()
dest = os.path.join(tmp, "version_precedente")
os.makedirs(dest)
for n_, c in (("jarvis_reacteur.py", "# loc\n"), ("jarvis_gardien.py", "# loc gardien\n"), ("jarvis_claude.py", 'VERSION = "2.10"\n')):
    open(os.path.join(dest, n_), "w", encoding="utf-8").write(c)
json.dump({"version": "2.14", "vers": "2.15", "quand": int(h.t) - 60, "fichiers": 3}, open(os.path.join(dest, "version.json"), "w", encoding="utf-8"))
verifier("version.json qui ment sur le contenu (annonce 2.14, fichiers 2.10) : jamais utilisée", g.copie_utilisable() is None)
shutil.rmtree(tmp, ignore_errors=True)

tmp, g, R, h = systeme()
m = Monde(R)
g.preparer_recuperation()
fin_prevue = h.t + 700
g.surveiller(type("P", (), {"wait": lambda self, timeout=None: (setattr(h, "t", h.t + timeout) or (_ for _ in ()).throw(subprocess.TimeoutExpired("x", timeout))) if h.t < fin_prevue else 0, "kill": lambda self: None})(), h.t, [])
verifier("10 minutes de la nouvelle version : le marqueur est effacé (version validée)", not os.path.exists(os.path.join(tmp, "recuperation_en_attente.json")))
shutil.rmtree(tmp, ignore_errors=True)

tmp, g, R, h = systeme()
json.dump({"avant": "2.14", "apres": "2.10", "quand": int(h.t)}, open(os.path.join(tmp, "recuperation_en_attente.json"), "w"))
verifier("marqueur d'une autre version : ignoré et effacé", g.recuperation_en_attente() is None
         and not os.path.exists(os.path.join(tmp, "recuperation_en_attente.json")))
shutil.rmtree(tmp, ignore_errors=True)

tmp, g, R, h = systeme(suivi=False)
g.preparer_recuperation()
verifier("rien ne dit d'où l'on vient (premier démarrage) : aucun marqueur, aucun Internet", not os.path.exists(os.path.join(tmp, "recuperation_en_attente.json")))
open(os.path.join(tmp, "derniere_version_gardien.json"), "w").write(json.dumps({"version": "2.14"}))
g.preparer_recuperation()
verifier("le gardien se souvient de la version vue au démarrage d'avant : marqueur 2.14 -> 2.15",
         json.load(open(os.path.join(tmp, "recuperation_en_attente.json")))["avant"] == "2.14")
shutil.rmtree(tmp, ignore_errors=True)

print("7. jarvis_maj : sauvegarde impossible parce que l'ancienne copie et son version.json sont verrouillés")
import jarvis_config, jarvis_maj as M
racine = dossier()
notes = []
M._noter = lambda *a, **k: notes.append(" ".join(str(x) for x in a))
vrai_chemin, vrai_prec = jarvis_config.chemin, M.DOSSIER_PRECEDENT
jarvis_config.chemin = lambda *m_: os.path.join(racine, *m_)
M.DOSSIER_PRECEDENT = os.path.join(racine, "version_precedente")
M._noter_modules_avant = lambda: True
M.version_actuelle = lambda: "2.14"
M.time.sleep = lambda s: None
for n_ in ("jarvis_reacteur.py", "jarvis_gardien.py", "jarvis_claude.py"):
    open(os.path.join(racine, n_), "w", encoding="utf-8").write("# x\n")
os.makedirs(M.DOSSIER_PRECEDENT)
open(os.path.join(M.DOSSIER_PRECEDENT, "jarvis_claude.py"), "w").write('VERSION = "2.13"\n')
json.dump({"version": "2.13", "vers": "2.14", "quand": 1, "fichiers": 1}, open(os.path.join(M.DOSSIER_PRECEDENT, "version.json"), "w"))
verrou = open(os.path.join(M.DOSSIER_PRECEDENT, "version.json"), "rb")
try:
    n = M.sauvegarder_avant_maj("2.15")
    verifier("copie verrouillée : la sauvegarde renvoie 0 et le dit dans le journal",
             n == 0 and any("SANS copie" in x for x in notes), (n, notes))
    verifier("l'ancienne copie reste (verrouillée), mais le gardien ne l'utilisera jamais pour la 2.15",
             os.path.isfile(os.path.join(M.DOSSIER_PRECEDENT, "version.json")))
finally:
    verrou.close()
    jarvis_config.chemin, M.DOSSIER_PRECEDENT = vrai_chemin, vrai_prec
    shutil.rmtree(racine, ignore_errors=True)

# ---------- Windows tout neuf : certificat non vérifiable par Python -> téléchargement par Windows (17/12/2026) ----------
print("certificat refusé par Python : repli sur Windows, jamais sans vérification")
import ssl, urllib.request
spec_c = importlib.util.spec_from_file_location("recup_cert", os.path.join(RACINE, "jarvis_recuperation.py"))
RC = importlib.util.module_from_spec(spec_c)
spec_c.loader.exec_module(RC)
vrai_urlopen = urllib.request.urlopen


def refuse(*a, **k):
    raise urllib.error.URLError(ssl.SSLCertVerificationError("certificate verify failed: unable to get local issuer certificate"))


def coupe(*a, **k):
    raise urllib.error.URLError(ConnectionResetError("coupé"))


appels = []


def faux_windows(adresse, chemin, delai):
    appels.append(adresse)
    with open(chemin, "wb") as f:
        f.write(b"contenu-recu-par-windows")


vrai_win = RC._telecharger_par_windows
try:
    urllib.request.urlopen = refuse
    RC._telecharger_par_windows = faux_windows
    verifier("petit fichier : certificat refusé -> repli Windows, contenu reçu",
             RC.telecharger_octets("https://github.com/x/manifeste.json") == b"contenu-recu-par-windows" and len(appels) == 1)
    dest = os.path.join(tempfile.mkdtemp(), "a.zip")
    verifier("archive : certificat refusé -> repli Windows", RC.telecharger_vers("https://github.com/x/v.zip", dest) == len(b"contenu-recu-par-windows") and len(appels) == 2)
    def gros_windows(adresse, chemin, delai):
        with open(chemin, "wb") as f:
            f.write(b"x" * (2 * 1024 * 1024))
    RC._telecharger_par_windows = gros_windows
    dest2 = os.path.join(tempfile.mkdtemp(), "g.zip")
    try:
        RC.telecharger_vers("https://github.com/x/v.zip", dest2, maximum_mo=1)
        trop = False
    except RC.Echec as erreur:
        trop = erreur.genre == "corrompu"
    verifier("archive plus grosse que prévu reçue par le repli Windows : refusée et effacée", trop and not os.path.exists(dest2))
    RC._telecharger_par_windows = faux_windows
    appels.clear()
    urllib.request.urlopen = coupe
    try:
        RC.telecharger_octets("https://github.com/x/manifeste.json")
        pas_echec = True
    except RC.Echec as erreur:
        pas_echec = False
        genre = erreur.genre
    verifier("autre panne que le certificat : pas de repli, panne Internet signalée", not pas_echec and genre == "internet" and not appels)
    urllib.request.urlopen = refuse

    def windows_echoue(adresse, chemin, delai):
        raise RC.Echec("internet", "téléchargement par Windows impossible")
    RC._telecharger_par_windows = windows_echoue
    try:
        RC.telecharger_octets("https://github.com/x/manifeste.json")
        pas_echec = True
    except RC.Echec as erreur:
        pas_echec = False
        genre = erreur.genre
    verifier("repli Windows impossible aussi : échec Internet, rien n'est accepté sans vérification", not pas_echec and genre == "internet")
    RC._telecharger_par_windows = vrai_win
    try:
        RC._telecharger_par_windows("http://github.com/x", os.path.join(tempfile.mkdtemp(), "b"), 5)
        refus_http = False
    except RC.Echec:
        refus_http = True
    verifier("le repli Windows refuse une adresse qui n'est pas en https", refus_http)
finally:
    urllib.request.urlopen = vrai_urlopen
    RC._telecharger_par_windows = vrai_win

print(f"{reussis} réussis, {len(rates)} ratés.")
for r_ in rates:
    print("  RATÉ :", r_)
sys.exit(0 if not rates else 1)
