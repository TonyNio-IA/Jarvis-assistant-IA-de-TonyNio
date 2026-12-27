# -*- coding: utf-8 -*-
"""Répartition de la suite sur des charges fictives. Jamais de lancement d'un autre essai."""
import ast
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as Objet

ici = Path(__file__).resolve().parent
sys.path.insert(0, str(ici))
import regulation_charge as rc

with tempfile.TemporaryDirectory() as temporaire:
    arbre = ast.parse((ici / 'tous_les_essais.py').read_text(encoding="utf-8-sig"))
    fonctions = {"_avancer_motappel", "_compiler_224", "_espace_essai", "_places_224", "_taille_224", "_ordonnancer"}
    bloc = ast.Module(body=[f for f in arbre.body if isinstance(f, ast.FunctionDef) and f.name in fonctions],
                      type_ignores=[])
    contexte = dict(SEULS={"chrono"}, _sources_lourdes={"fenetre"+str(i) for i in range(7)}, EN_MEME_TEMPS=6)
    exec(compile(bloc, "repartition", "exec"), contexte)
bons = 0


def verifier(test, nom):
    global bons
    if not test:
        raise AssertionError(nom)
    bons += 1


taille = contexte["_taille_224"]
places = contexte["_places_224"]
for etat, limite in ((None,4), ((0,8000),6), ((70,8000),4), ((80,5500),3), ((90,8000),1),
                     ((40,1000),1), ((20,2000),3), ((10,3000),4)):
    for maximum in range(1,7):
        verifier(places(etat,maximum)==min(limite,maximum),"budget")
for nom in ("chrono", "capricieux", "très long", "essai_tchat_web_gemini_180.py", "essai_tchat_web_questionnaires_180.py"):
    verifier(taille(nom,{"très long":120},{"capricieux"})=="seul",nom)
verifier(taille("fenetre2",{},set())=="moyen","fenêtre")
verifier(taille("long",{"long":32},set())=="moyen","moyen")
verifier(taille("court",{"court":2},set())=="leger","court")
r = rc.Regulateur(mesure=lambda:(40, 8000))
verifier(r.charge()==(40,8000) and r.lancements==0,"la lecture ne démarre rien")


class Travail:
    def __init__(self, fonction, args):
        self.fonction, self.args = fonction, args

    def result(self):
        self.fonction(*self.args)


class File:
    FIRST_COMPLETED = 1

    def __init__(self):
        self.lots = []

    def ThreadPoolExecutor(self, max_workers):
        verifier(max_workers==6,"places")
        return self

    def __enter__(self):
        return self

    def __exit__(self, *erreur):
        pass

    def submit(self, f, *a):
        return Travail(f, a)

    def wait(self, en_cours, **options):
        self.lots.append(tuple(en_cours.values()))
        return [next(iter(en_cours))], ()


for noms, charge, maxi in ((["court"]*14,(30,8000),6), (["moyen"]*14,(30,8000),4),
                          (["moyen"]*16,(75,8000),3), (["court"]*8,(95,8000),1),
                          (["fenetre"]*7,(10,8000),2), (["court","moyen","fenetre"]*6,(30,8000),6)):
    file = File()
    recus = []
    contexte.update(concurrent=Objet(futures=file), REGULATEUR=Objet(charge=lambda:charge), lancer=lambda c:c)
    travaux = [(n+str(i),i,"simple") for i,n in enumerate(noms)]
    durees = {n:50 for n,i,s in travaux if n.startswith("moyen")}
    contexte["_ordonnancer"](travaux+[("chrono",0,"seul")], lambda *a:recus.append(a), durees)
    verifier(sorted(recus)==sorted(travaux),"aucun doublon, aucune omission, chronométrage isolé")
    verifier(max(map(len,file.lots))<=maxi and (len(set(noms))!=1 or len(file.lots[0])==maxi),"occupation")
    for lot in file.lots:
        verifier(len(set(lot) & contexte["_sources_lourdes"])<=2,"fenêtres")
        if any(taille(t,durees,set())=="moyen" for t in lot):
            verifier(len(lot)<=4,"groupe mixte")
with tempfile.TemporaryDirectory() as espace:
    contexte.update(tempfile=tempfile, DOSSIER_DONNEES=espace, DONNEES={"copie"},
                    _donnees_directes={"copie", "direct"})
    creer = contexte["_espace_essai"]
    dossiers = [creer(n) for n in ("direct", "direct", "copie")]
    verifier(all(Path(q["JARVIS_DONNEES_ESSAI"]).parent == Path(espace) for q in dossiers),
             "les données vont dans le dossier de vérification")
    verifier(len({q["JARVIS_DONNEES_ESSAI"] for q in dossiers}) == 3, "la relance a un dossier distinct")
    verifier(all(q.get("JARVIS_ESSAI_DONNEES_VIERGES") == "1" for q in dossiers[:2]), "les imports ont un profil vierge")
    verifier("JARVIS_ESSAI_DONNEES_VIERGES" not in dossiers[2], "la copie existante garde ses données fictives")
    verifier(creer("bac") == {}, "un bac autonome garde sa copie")
# Même taille et même heure, mais autre code. Aucune réutilisation si le texte a changé.
import importlib.util
import os
import py_compile
with tempfile.TemporaryDirectory() as banc:
    module = Path(banc) / "mini_224.py"
    repli = Path(banc) / "temp"
    repli.mkdir()
    module.write_bytes(b"valeur=11\n")
    origine = module.stat().st_mtime_ns
    compiler = contexte["_compiler_224"]
    cache = Path(compiler(str(module), str(repli)))
    verifier(cache.parent == Path(importlib.util.cache_from_source(str(module))).parent, "cache vérifié au lieu d'import réel")
    verifier(cache.is_file() and cache.read_bytes()[4:8]==b"\x03\0\0\0", "contrôle à chaque import")
    def relire():
        spec = importlib.util.spec_from_file_location("mini_224", str(module))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m.valeur
    verifier(relire()==11, "premier programme")
    module.write_bytes(b"valeur=22\n")
    os.utime(module, ns=(origine, origine))
    verifier(relire()==22, "une modification de même taille dans la même seconde est prise en compte")
    replie = Path(compiler(str(module), str(repli), False))
    verifier(replie.is_file() and replie.parent == repli, "compilation obligatoire sans cache réutilisable")
    from unittest.mock import patch
    with patch.object(os.path, "realpath", return_value=str(repli / "autre")):
        detourne = Path(compiler(str(module), str(repli)))
        verifier(detourne.parent == repli, "aucun cache partagé si le chemin réel diffère")
    with patch.object(os.path, "islink", side_effect=lambda chemin: Path(chemin) == cache):
        lien = Path(compiler(str(module), str(repli)))
        verifier(lien.parent == repli, "aucun cache partagé si la destination est un lien")
    module.write_bytes(b"valeur=..\n")
    for partage in (True, False):
        try:
            compiler(str(module), str(repli), partage)
        except py_compile.PyCompileError:
            verifier(True, "erreur de syntaxe bien remontée")
        else:
            raise AssertionError("l'ancienne compilation n'est pas valable")
    # Sur Windows, même un PC dont TEMP est normal doit vérifier les noms courts
    # de la machine de publication dès que le volume fournit ces noms.
    if os.name == "nt":
        import ctypes
        dossier = Path(banc).resolve() / "essai du cache en chemin long"
        dossier.mkdir()
        tampon = ctypes.create_unicode_buffer(32768)
        taille = ctypes.windll.kernel32.GetShortPathNameW(str(dossier), tampon, len(tampon))
        if not 0 < taille < len(tampon):
            raise OSError("Impossible de vérifier le chemin temporaire de la compilation")
        alias = Path(tampon.value)
        verifier(alias.samefile(dossier), "les deux chemins désignent le même dossier")
        print("Chemin Windows 8.3 :", "utilisé" if alias != dossier else "non fourni par ce volume")
        for chemin in (dossier, alias):
            module = chemin / "controle_224.py"
            module.write_bytes(b"valeur=11\n")
            origine = module.stat().st_mtime_ns
            cache = Path(compiler(str(module), str(repli)))
            verifier(cache.parent == chemin / "__pycache__", "compilation dans le dossier réellement importé")
            verifier(relire() == 11, "première lecture par le chemin Windows")
            module.write_bytes(b"valeur=22\n")
            os.utime(module, ns=(origine, origine))
            verifier(relire() == 22, "le chemin Windows ne masque pas un changement à taille et heure égales")
# Le calcul préparatoire passe hors du lanceur habituel. Aucun vrai micro,
# détecteur ou processus n'est démarré par ce contrôle.
from unittest.mock import patch, Mock
import os
with tempfile.TemporaryDirectory() as espace, patch.dict(os.environ, {"JARVIS_DONNEES_ESSAI": "parent"}):
    executable = Path(espace) / "essai_motappel_rapide.py"
    executable.touch()
    simul = Objet(Popen=Mock(), DEVNULL=-3)
    contexte.update(os=os, DOSSIER_DONNEES=espace, ESSAIS=espace, ICI=espace, subprocess=simul, PYTHON=sys.executable)
    contexte["_avancer_motappel"]()
    commande = simul.Popen.call_args.args[0]
    env = simul.Popen.call_args.kwargs["env"]
    bac = Path(env["JARVIS_DONNEES_ESSAI"])
    verifier(commande == [sys.executable, str(executable), "--notes"], "le calcul est bien demandé")
    verifier(bac.parent == Path(espace) and bac.is_dir() and not list(bac.iterdir()), "le calcul a son propre profil vide")
    verifier(env["JARVIS_ESSAI_DONNEES_VIERGES"]=="1", "profil sans les données de l'installation")
    verifier(os.environ["JARVIS_DONNEES_ESSAI"]=="parent", "le parent garde son profil")
    verifier(Path(env["JARVIS_JOURNAL_ESSAI"]).parent==bac, "journal de l'ouvrier isolé")
    verifier(env["JARVIS_MOTAPPEL_NOTES"]==os.environ["JARVIS_MOTAPPEL_NOTES"] and
             Path(env["JARVIS_MOTAPPEL_NOTES"]).parent==bac, "seules les notes sont transmises")
print(f"{bons} réussis, 0 ratés.")
