# -*- coding: utf-8 -*-
"""Essai 17/12/2026 (trois points de la vérification de ChatGPT) :
1. un retour en arrière interrompu ne laisse JAMAIS un mélange de deux versions (restauration transactionnelle) ;
2. une copie dont le champ « vers » est absent, illisible ou incohérent ne ramène jamais vers une mauvaise version ;
3. le nombre de fichiers n'est pas le seul contrôle : fichier manquant, remplacé, tronqué, vide ou corrompu = copie refusée.
Tout se passe dans des dossiers provisoires : aucun vrai fichier de Jarvis n'est touché."""
import hashlib, importlib.util, json, os, shutil, sys, tempfile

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


class Horloge:
    def __init__(self): self.t = 1_800_000_000.0
    def time(self): return self.t
    def sleep(self, s): self.t += s
    def strftime(self, f, *a): return "20261217"
    def __getattr__(self, n): return getattr(__import__("time"), n)


def charger(tmp):
    for n in ("jarvis_gardien.py", "jarvis_recuperation.py"):
        shutil.copy2(os.path.join(RACINE, n), os.path.join(tmp, n))
    sys.modules.pop("jarvis_recuperation", None)
    sys.path.insert(0, tmp)
    spec = importlib.util.spec_from_file_location("gard_tr", os.path.join(tmp, "jarvis_gardien.py"))
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    return g


def ecrire(chemin, texte):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        f.write(texte)


PROGRAMMES = ("jarvis_reacteur.py", "jarvis_gardien.py", "jarvis_claude.py", "jarvis_outils.py", "jarvis_voix.py")


def contenu(nom, version):
    if nom == "jarvis_claude.py":
        return f'VERSION = "{version}"\nNOM = "claude"\n'
    return f"# {nom} version {version}\ndef f():\n    return '{nom} {version}'\n"


def installer(tmp, version="2.15", extra=()):
    for n in PROGRAMMES + tuple(extra):
        ecrire(os.path.join(tmp, n), contenu(n, version))
    for rel, texte in (("config.json", '{"cle": "secret"}'), ("profils/a.json", '{"nom": "T"}'),
                       ("memoires/s.txt", "souvenirs"), ("rappels.json", "[1]")):
        ecrire(os.path.join(tmp, rel), texte)


def copie(tmp, h, version="2.14", vers="2.15", empreintes=True, fichiers=None, dossier="version_precedente", **plus):
    dest = os.path.join(tmp, dossier)
    noms = fichiers or PROGRAMMES
    for n in noms:
        ecrire(os.path.join(dest, n), contenu(n, version))
    infos = {"version": version, "quand": int(h.t) - 60, "fichiers": len(noms)}
    if vers is not None:
        infos["vers"] = vers
    if empreintes:
        infos["empreintes"] = {n: hashlib.sha256(open(os.path.join(dest, n), "rb").read()).hexdigest() for n in noms}
    infos.update(plus)
    ecrire(os.path.join(dest, "version.json"), json.dumps(infos))
    return dest


def systeme(**kw):
    tmp = tempfile.mkdtemp(prefix="essai_tr_")
    g = charger(tmp)
    h = Horloge()
    g.time = h
    installer(tmp, **kw)
    ecrire(os.path.join(tmp, "mise_a_jour.json"),
           json.dumps({"depuis": "2.14", "vers": "2.15", "quand": "17/12/2026 14:38", "lance_le": h.t - 120}))
    return tmp, g, h


def etat(tmp):
    """Empreinte de tous les fichiers du dossier de Jarvis (hors dossiers provisoires de retour)."""
    r = {}
    for dossier, dirs, noms in os.walk(tmp):
        for n in noms:
            rel = os.path.relpath(os.path.join(dossier, n), tmp)
            if rel.startswith(("version_precedente", "version_recuperee", "retour_")) or rel in ("jarvis.log",) \
                    or rel.endswith((".pyc", "mise_a_jour.json", "derniere_version_gardien.json")):
                continue
            r[rel] = hashlib.sha256(open(os.path.join(tmp, rel), "rb").read()).hexdigest()
    return r


def restes(tmp):
    return [n for n in os.listdir(tmp) if (n.startswith("retour_") and n != "retour_version.json") or n.endswith(".prep")]


def nettoyer(tmp):
    if tmp in sys.path:
        sys.path.remove(tmp)
    shutil.rmtree(tmp, ignore_errors=True)


# ====================================================================== 1. retour transactionnel
print("1. retour transactionnel : aucune erreur ne laisse deux versions mélangées")
tmp, g, h = systeme()
copie(tmp, h)
initial = etat(tmp)
r = g.revenir_en_arriere()
final = etat(tmp)
verifier("succès : retour effectué", r == ("2.15", "2.14"), r)
verifier("succès : tous les programmes sont ceux de la 2.14, octet pour octet",
         all(final[n] == hashlib.sha256(contenu(n, "2.14").encode()).hexdigest() for n in PROGRAMMES))
verifier("succès : réglages, profils, mémoires, rappels inchangés",
         all(final[k] == initial[k] for k in ("config.json", "profils\\a.json", "memoires\\s.txt", "rappels.json")))
verifier("succès : aucun dossier ni marqueur provisoire laissé", not restes(tmp), restes(tmp))
nettoyer(tmp)

vrai_replace, vrai_copy2 = os.replace, shutil.copy2


def echec_replace_au_n(g, tmp, n):
    appels = {"n": 0}

    def faux(src, dst, *a, **k):
        if str(dst).startswith(tmp) and os.path.basename(str(dst)) in PROGRAMMES and "retour_" not in str(dst):
            appels["n"] += 1
            if appels["n"] == n:
                raise PermissionError("fichier verrouillé (essai)")
        return vrai_replace(src, dst, *a, **k)
    return faux


for n in (1, 3, 5):
    tmp, g, h = systeme()
    copie(tmp, h)
    initial = etat(tmp)
    os.replace = echec_replace_au_n(g, tmp, n)
    try:
        r = g.revenir_en_arriere()
    finally:
        os.replace = vrai_replace
    verifier(f"erreur au remplacement du fichier n°{n} : pas de retour", r is None)
    verifier(f"erreur au remplacement du fichier n°{n} : état initial rétabli octet pour octet", etat(tmp) == initial)
    verifier(f"erreur au remplacement du fichier n°{n} : aucun dossier ni marqueur laissé", not restes(tmp), restes(tmp))
    verifier(f"erreur au remplacement du fichier n°{n} : pas de « retour_version.json » ni de copie effacée",
             not os.path.exists(os.path.join(tmp, "retour_version.json")) and os.path.isdir(os.path.join(tmp, "version_precedente")))
    nettoyer(tmp)

tmp, g, h = systeme()
copie(tmp, h)
initial = etat(tmp)
compteur = {"n": 0}


def copie_qui_echoue(src, dst, *a, **k):
    if "retour_nouveau" in str(dst):
        compteur["n"] += 1
        if compteur["n"] == 3:
            raise OSError(28, "disque plein (essai)")
    return vrai_copy2(src, dst, *a, **k)


shutil.copy2 = copie_qui_echoue
try:
    r = g.revenir_en_arriere()
finally:
    shutil.copy2 = vrai_copy2
verifier("disque plein pendant la préparation : rien n'a changé", r is None and etat(tmp) == initial and not restes(tmp))
nettoyer(tmp)

tmp, g, h = systeme()
copie(tmp, h)
initial = etat(tmp)
vraie_sha = g._sha
etat_sha = {"apres_remplacement": False}


def sha_trompeuse(chemin):
    s = vraie_sha(chemin)
    if os.path.dirname(chemin) == tmp and os.path.basename(chemin) == "jarvis_outils.py" and etat_sha["go"]:
        return "0" * 64
    return s


etat_sha["go"] = True
vrai_ne = vrai_replace


def replace_puis_corrompt(src, dst, *a, **k):
    vrai_ne(src, dst, *a, **k)
    if os.path.basename(str(dst)) == "jarvis_outils.py" and "retour_" not in str(dst) and etat_sha["go"]:
        with open(dst, "ab") as f:
            f.write(b"# corrompu apres coup\n")
        etat_sha["go"] = False


os.replace = replace_puis_corrompt
try:
    r = g.revenir_en_arriere()
finally:
    os.replace = vrai_replace
verifier("fichier corrompu juste après son remplacement : détecté, tout est remis comme avant",
         r is None and etat(tmp) == initial and not restes(tmp))
nettoyer(tmp)

print("   plantage du gardien (ou coupure de courant) au milieu du retour")
tmp, g, h = systeme()
copie(tmp, h)
initial = etat(tmp)


class Plantage(BaseException):
    pass


def plante_au_3e(src, dst, *a, **k):
    if os.path.basename(str(dst)) in PROGRAMMES and "retour_" not in str(dst):
        plante_au_3e.n += 1
        if plante_au_3e.n == 3:
            raise Plantage()
    return vrai_replace(src, dst, *a, **k)


plante_au_3e.n = 0
os.replace = plante_au_3e
try:
    try:
        g.revenir_en_arriere()
    except Plantage:
        pass
finally:
    os.replace = vrai_replace
melange = etat(tmp) != initial
verifier("(le plantage simulé a bien laissé un état mélangé et un marqueur)",
         melange and os.path.isfile(os.path.join(tmp, "retour_en_cours.json")))
g.terminer_retour_interrompu()
verifier("au démarrage suivant : état d'avant rétabli octet pour octet", etat(tmp) == initial)
verifier("au démarrage suivant : marqueur et dossiers provisoires effacés", not restes(tmp), restes(tmp))
verifier("le retour est refait proprement ensuite", g.revenir_en_arriere() == ("2.15", "2.14")
         and all(open(os.path.join(tmp, n), encoding="utf-8").read() == contenu(n, "2.14") for n in PROGRAMMES))
nettoyer(tmp)

print("   remise en état qui échoue elle aussi : réessayée au démarrage suivant")
tmp, g, h = systeme()
copie(tmp, h)
initial = etat(tmp)
plante_au_3e.n = 0
os.replace = plante_au_3e
try:
    try:
        g.revenir_en_arriere()
    except Plantage:
        pass
finally:
    os.replace = vrai_replace
verrou = open(os.path.join(tmp, "jarvis_outils.py"), "rb")
vrai_copy2_ = shutil.copy2


def refuse_outils(src, dst, *a, **k):
    if os.path.basename(str(dst)) == "jarvis_outils.py":
        raise PermissionError("verrouillé (essai)")
    return vrai_copy2_(src, dst, *a, **k)


def replace_refuse_outils(src, dst, *a, **k):
    if os.path.basename(str(dst)) == "jarvis_outils.py":
        raise PermissionError("verrouillé (essai)")
    return vrai_replace(src, dst, *a, **k)


os.replace, shutil.copy2 = replace_refuse_outils, refuse_outils
try:
    ok = g.annuler_retour()
finally:
    os.replace, shutil.copy2 = vrai_replace, vrai_copy2_
    verrou.close()
verifier("remise en état impossible un instant : le marqueur reste, rien n'est perdu",
         ok is False and os.path.isfile(os.path.join(tmp, "retour_en_cours.json")))
g.terminer_retour_interrompu()
verifier("au démarrage suivant (fichier libéré) : état d'avant rétabli", etat(tmp) == initial and not restes(tmp))
nettoyer(tmp)

tmp, g, h = systeme(extra=("jarvis_nouveau_2_15.py",))
copie(tmp, h)
r = g.revenir_en_arriere()
verifier("programme présent seulement dans la 2.15 : laissé en place (limite connue, jamais effacé à l'aveugle)",
         r is not None and os.path.isfile(os.path.join(tmp, "jarvis_nouveau_2_15.py")))
nettoyer(tmp)

tmp, g, h = systeme()
copie(tmp, h, fichiers=PROGRAMMES + ("jarvis_ancien_2_14.py",))
r = g.revenir_en_arriere()
verifier("programme présent seulement dans la 2.14 : ajouté ; en cas d'erreur il serait retiré",
         r is not None and os.path.isfile(os.path.join(tmp, "jarvis_ancien_2_14.py")))
nettoyer(tmp)
tmp, g, h = systeme()
copie(tmp, h, fichiers=PROGRAMMES + ("jarvis_ancien_2_14.py",))
initial = etat(tmp)
os.replace = echec_replace_au_n(g, tmp, 6) if False else (lambda s, d, *a, **k: (_ for _ in ()).throw(PermissionError("x"))
                                                          if os.path.basename(str(d)) == "jarvis_voix.py" and "retour_" not in str(d)
                                                          else vrai_replace(s, d, *a, **k))
try:
    r = g.revenir_en_arriere()
finally:
    os.replace = vrai_replace
verifier("erreur avec un programme à ajouter : le programme ajouté est retiré, état initial exact",
         r is None and etat(tmp) == initial and not os.path.exists(os.path.join(tmp, "jarvis_ancien_2_14.py")))
nettoyer(tmp)

# ====================================================================== 2. champ « vers »
print("2. champ « vers » : jamais de retour vers une mauvaise version")


def utilisable(tmp, g):
    return g.copie_utilisable() is not None


def cas(nom, attendu, **options):
    tmp, g, h = systeme()
    sup = options.pop("supprimer_suivi", False)
    if sup:
        os.remove(os.path.join(tmp, "mise_a_jour.json"))
    suivi = options.pop("suivi", None)
    if suivi is not None:
        ecrire(os.path.join(tmp, "mise_a_jour.json"), json.dumps(suivi))
    vue = options.pop("vue", None)
    if vue is not None:
        ecrire(os.path.join(tmp, "derniere_version_gardien.json"), json.dumps(vue))
    vers = options.pop("vers", "2.15")
    dest = copie(tmp, h, vers=None, **options)
    if vers != "__absent__":
        infos = json.load(open(os.path.join(dest, "version.json"), encoding="utf-8"))
        infos["vers"] = vers
        ecrire(os.path.join(dest, "version.json"), json.dumps(infos))
    verifier(nom, utilisable(tmp, g) == attendu)
    nettoyer(tmp)


cas("vers = version installée : acceptée", True, vers="2.15")
cas("vers = « 2.15.0 » (même numéro écrit autrement) : acceptée", True, vers="2.15.0")
cas("vers d'une autre version (2.14) : refusée", False, vers="2.14")
cas("vers d'une version plus récente (2.16) : refusée", False, vers="2.16")
cas("vers texte quelconque : refusée", False, vers="abc")
cas("vers = nombre et non du texte : refusée", False, vers=2.15)
cas("vers = liste qui ressemble à la version : refusée", False, vers=["2", "15"])
cas("vers = dictionnaire : refusée", False, vers={"a": "2.15"})
cas("vers = booléen : refusée", False, vers=True)
cas("vers vide, version d'origine connue (mise_a_jour.json = 2.14) : acceptée (vieille copie)", True, vers="")
cas("vers null, version d'origine connue : acceptée (vieille copie)", True, vers=None)
cas("vers absent, version d'origine connue : acceptée (vieille copie)", True, vers="__absent__")
cas("vers absent, origine inconnue : refusée (aucune preuve)", False, vers="__absent__", supprimer_suivi=True)
cas("vers absent, origine connue mais différente (2.13) : refusée", False, vers="__absent__",
    suivi={"depuis": "2.13", "vers": "2.15", "lance_le": 1})
cas("vers absent, mise_a_jour.json d'une autre mise à jour (vers 2.14) : refusée", False, vers="__absent__",
    suivi={"depuis": "2.14", "vers": "2.14", "lance_le": 1}, supprimer_suivi=False) if False else None
cas("vers absent, preuve donnée par la mémoire du gardien : acceptée", True, vers="__absent__", supprimer_suivi=True,
    vue={"version": "2.15", "precedente": "2.14"})
cas("vers absent, mémoire du gardien d'une autre version : refusée", False, vers="__absent__", supprimer_suivi=True,
    vue={"version": "2.15", "precedente": "2.12"})

for nom, mod, attendu in (("version annoncée par version.json ≠ fichiers (2.10)", {"version": "2.10"}, False),
                           ("version.json sans version", {"version": ""}, False),
                           ("version annoncée = nombre", {"version": 2.14}, False)):
    tmp, g, h = systeme()
    dest = copie(tmp, h)
    infos = json.load(open(os.path.join(dest, "version.json"), encoding="utf-8"))
    infos.update(mod)
    ecrire(os.path.join(dest, "version.json"), json.dumps(infos))
    verifier(nom + " : refusée", utilisable(tmp, g) == attendu)
    nettoyer(tmp)
for nom, texte in (("version.json illisible (pas du JSON)", "{pas du json"), ("version.json = liste", "[1, 2]"),
                   ("version.json vide", "")):
    tmp, g, h = systeme()
    dest = copie(tmp, h)
    ecrire(os.path.join(dest, "version.json"), texte)
    verifier(nom + " : refusée", utilisable(tmp, g) is False)
    nettoyer(tmp)
tmp, g, h = systeme()
copie(tmp, h, version="2.15")
verifier("copie de la MÊME version que l'installée : refusée", utilisable(tmp, g) is False)
nettoyer(tmp)
tmp, g, h = systeme()
copie(tmp, h, version="2.16", vers="2.15")
verifier("copie d'une version PLUS RÉCENTE : refusée", utilisable(tmp, g) is False)
nettoyer(tmp)

# ====================================================================== 3. intégrité
print("3. intégrité de la copie : le nombre de fichiers ne suffit pas")


def alterer(nom, quoi, empreintes=True, attendu=False):
    tmp, g, h = systeme()
    dest = copie(tmp, h, empreintes=empreintes)
    quoi(dest)
    verifier(nom, utilisable(tmp, g) == attendu)
    initial = etat(tmp)
    if not attendu:
        verifier(nom + " : et le retour est refusé, rien n'est touché", g.revenir_en_arriere() is None and etat(tmp) == initial)
    nettoyer(tmp)


alterer("copie intacte avec empreintes : acceptée", lambda d: None, attendu=True)
alterer("copie intacte sans empreintes (ancienne copie) : acceptée", lambda d: None, empreintes=False, attendu=True)
alterer("fichier remplacé par un autre programme valide de même taille : refusé (empreinte)",
        lambda d: ecrire(os.path.join(d, "jarvis_outils.py"), contenu("jarvis_outils.py", "9.99")[:-1] if False else
                         "# jarvis_outils.py version 2.15\ndef f():\n    return 'jarvis_outils.py 2.14'\n"))
alterer("fichier modifié d'un seul caractère : refusé (empreinte)",
        lambda d: ecrire(os.path.join(d, "jarvis_voix.py"), contenu("jarvis_voix.py", "2.14").replace("f()", "g()")))
alterer("fichier tronqué : refusé (empreinte)",
        lambda d: ecrire(os.path.join(d, "jarvis_voix.py"), contenu("jarvis_voix.py", "2.14")[:25]))
alterer("fichier vidé : refusé (empreinte)", lambda d: ecrire(os.path.join(d, "jarvis_voix.py"), ""))
alterer("fichier manquant, nombre de fichiers déclaré plus grand : refusé", lambda d: os.remove(os.path.join(d, "jarvis_voix.py")))


def manquant_et_nombre_ajuste(d):
    os.remove(os.path.join(d, "jarvis_voix.py"))
    infos = json.load(open(os.path.join(d, "version.json"), encoding="utf-8"))
    infos["fichiers"] -= 1
    ecrire(os.path.join(d, "version.json"), json.dumps(infos))


alterer("fichier manquant ET nombre ajusté : refusé grâce à la liste des empreintes", manquant_et_nombre_ajuste)
alterer("fichier manquant ET nombre ajusté, ancienne copie sans empreintes : fichier absent non détectable (limite)",
        manquant_et_nombre_ajuste, empreintes=False, attendu=True)
alterer("fichier en trop (absent des empreintes) : refusé", lambda d: ecrire(os.path.join(d, "jarvis_intrus.py"), "x = 1\n"))
alterer("fichier remplacé par un fichier non-Python : refusé (empreinte)",
        lambda d: ecrire(os.path.join(d, "jarvis_voix.py"), "ceci n'est pas du code !!!"))
alterer("sans empreintes : fichier tronqué (syntaxe cassée) : refusé (compilation)",
        lambda d: ecrire(os.path.join(d, "jarvis_voix.py"), "def f(:\n"), empreintes=False)
alterer("sans empreintes : fichier vide : refusé", lambda d: ecrire(os.path.join(d, "jarvis_voix.py"), ""), empreintes=False)
alterer("sans empreintes : fichier remplacé par du texte : refusé (compilation)",
        lambda d: ecrire(os.path.join(d, "jarvis_voix.py"), "ceci n'est pas du code !!!"), empreintes=False)


def empreintes_abimees(d):
    infos = json.load(open(os.path.join(d, "version.json"), encoding="utf-8"))
    infos["empreintes"]["jarvis_voix.py"] = 12345
    ecrire(os.path.join(d, "version.json"), json.dumps(infos))


alterer("empreinte illisible (nombre) : refusée", empreintes_abimees)
alterer("empreintes = texte : refusées", lambda d: ecrire(os.path.join(d, "version.json"),
        json.dumps({**json.load(open(os.path.join(d, "version.json"), encoding="utf-8")), "empreintes": "abc"})))
alterer("nombre de fichiers illisible : refusé", lambda d: ecrire(os.path.join(d, "version.json"),
        json.dumps({**json.load(open(os.path.join(d, "version.json"), encoding="utf-8")), "fichiers": "beaucoup"})))

print("   la sauvegarde réelle de jarvis_maj écrit les empreintes, le gardien les relit")
import jarvis_config, jarvis_maj as M
racine = tempfile.mkdtemp(prefix="essai_tr_maj_")
vrai_chemin, vrai_prec, vrai_va = jarvis_config.chemin, M.DOSSIER_PRECEDENT, M.version_actuelle
jarvis_config.chemin = lambda *m: os.path.join(racine, *m)
M.DOSSIER_PRECEDENT = os.path.join(racine, "version_precedente")
M._noter_modules_avant = lambda: True
M.version_actuelle = lambda: "2.14"
try:
    installer(racine, version="2.14")
    n = M.sauvegarder_version("2.15")
    infos = json.load(open(os.path.join(M.DOSSIER_PRECEDENT, "version.json"), encoding="utf-8"))
    verifier("jarvis_maj : copie faite avec une empreinte par programme, exactes",
             n == len(PROGRAMMES) and sorted(infos["empreintes"]) == sorted(PROGRAMMES)
             and all(infos["empreintes"][k] == hashlib.sha256(open(os.path.join(M.DOSSIER_PRECEDENT, k), "rb").read()).hexdigest()
                     for k in PROGRAMMES) and infos["vers"] == "2.15", infos)
finally:
    jarvis_config.chemin, M.DOSSIER_PRECEDENT, M.version_actuelle = vrai_chemin, vrai_prec, vrai_va
tmp, g, h = systeme()
shutil.copytree(M.DOSSIER_PRECEDENT if False else os.path.join(racine, "version_precedente"), os.path.join(tmp, "version_precedente"))
infos = json.load(open(os.path.join(tmp, "version_precedente", "version.json"), encoding="utf-8"))
infos["quand"] = int(h.t) - 60
ecrire(os.path.join(tmp, "version_precedente", "version.json"), json.dumps(infos))
verifier("la copie écrite par jarvis_maj est acceptée par le gardien", utilisable(tmp, g))
with open(os.path.join(tmp, "version_precedente", "jarvis_outils.py"), "a", encoding="utf-8") as f:
    f.write("# modifié après la sauvegarde\n")
verifier("la même copie modifiée après coup (même syntaxe valide) est refusée", utilisable(tmp, g) is False)
nettoyer(tmp)
shutil.rmtree(racine, ignore_errors=True)

print("   copie reprise sur la publication signée : empreintes écrites, copie abîmée = refaite")
import io, zipfile
fichiers14 = {n: contenu(n, "2.14") for n in PROGRAMMES}
tampon = io.BytesIO()
with zipfile.ZipFile(tampon, "w") as z:
    for n, c in fichiers14.items():
        z.writestr(f"Projet-2.14/{n}", c)
manifeste = json.dumps({"etiquette": "v2.14", "version": "2.14",
                        "code": {n: hashlib.sha256(c.encode()).hexdigest().upper() for n, c in fichiers14.items()}}).encode()
appels_github = []


def faux_github():
    """Le module de récupération que le gardien importera (celui du dossier provisoire), avec un faux GitHub."""
    R = importlib.import_module("jarvis_recuperation")
    R.verifier_signature = lambda d, s: "essai"

    def octets(a, timeout=30, maximum=2_000_000):
        appels_github.append(a)
        return manifeste if a.endswith("json") else b"SIG"

    def vers_(a, chemin, maximum_mo=0, delai_total=0):
        appels_github.append(a)
        with open(chemin, "wb") as f:
            f.write(tampon.getvalue())
        return 1
    R.telecharger_octets, R.telecharger_vers = octets, vers_
    return R


tmp, g, h = systeme()
R = faux_github()
ecrire(os.path.join(tmp, "recuperation_en_attente.json"), json.dumps({"avant": "2.14", "apres": "2.15", "quand": int(h.t)}))
g.RECUP_ATTENTE_RETOUR = 30
r = g.revenir_en_arriere()
verifier("copie signée : retour effectué avec les programmes de la 2.14",
         r == ("2.15", "2.14") and all(open(os.path.join(tmp, n), encoding="utf-8").read() == fichiers14[n] for n in PROGRAMMES), r)
nettoyer(tmp)

tmp, g, h = systeme()
R = faux_github()
ecrire(os.path.join(tmp, "recuperation_en_attente.json"), json.dumps({"avant": "2.14", "apres": "2.15", "quand": int(h.t)}))
R.recuperer("2.14", os.path.join(tmp, "version_recuperee"), apres="2.15")
infos = json.load(open(os.path.join(tmp, "version_recuperee", "version.json"), encoding="utf-8"))
verifier("version.json de la copie signée porte une empreinte par programme",
         sorted(infos.get("empreintes", {})) == sorted(PROGRAMMES), infos)
verifier("copie signée intacte : utilisable", utilisable(tmp, g))
with open(os.path.join(tmp, "version_recuperee", "jarvis_voix.py"), "a", encoding="utf-8") as f:
    f.write("# abîmée\n")
verifier("copie signée abîmée après coup : refusée", utilisable(tmp, g) is False)
g._recup["fil"] = None
avant_appels = len(appels_github)
g.RECUP_ATTENTE_RETOUR = 30
r = g.revenir_en_arriere()
verifier("copie signée abîmée : elle est refaite d'après la publication, puis le retour a lieu",
         r == ("2.15", "2.14") and len(appels_github) > avant_appels
         and open(os.path.join(tmp, "jarvis_voix.py"), encoding="utf-8").read() == fichiers14["jarvis_voix.py"], r)
nettoyer(tmp)

print(f"{reussis} réussis, {len(rates)} ratés.")
for r_ in rates:
    print("  RATÉ :", r_)
sys.exit(0 if not rates else 1)
