# -*- coding: utf-8 -*-
"""
JARVIS - incidents (15/12/2026).

Avant : plus de 300 endroits de Jarvis faisaient « en cas d'erreur, ne rien dire » (except Exception: pass). Pour la
plupart c'est voulu (un détail d'affichage, une information facultative). Mais quand c'est une SAUVEGARDE qui rate
(une clé à effacer, une règle, un rappel, une annulation possible), personne ne le savait.

Maintenant ces endroits notent l'incident ici, au même endroit pour tout Jarvis :
  noter(sorte, quoi, erreur, explication)  : « sauvegarde ratée », « règles.json », l'erreur, une phrase pour la personne
  reussite(sorte, quoi)                     : la même chose a de nouveau marché (l'incident est marqué résolu)
  liste()                                   : les incidents des 7 derniers jours, le plus récent d'abord
Pour chacun : le module, la sorte, combien de fois, la première et la dernière fois, le dernier détail, la dernière
réussite, et l'explication lisible. Ils sont gardés dans incidents.json (sur ce PC, jamais envoyé, jamais publié) et
affichés dans l'onglet Santé des réglages et par « Jarvis, fais un diagnostic ».

Règles : ce module ne lève JAMAIS d'erreur (il est appelé là où une erreur ne doit pas gêner Jarvis), n'importe que
jarvis_config, et n'écrit dans le journal que la 1re, la 10e, la 100e... fois du même incident (pas d'avalanche).
"""
import atexit
import json
import os
import sys
import threading
import time

import jarvis_config

FICHIER = "incidents.json"
GARDER_S = 7 * 24 * 3600         # un incident sans nouvelle depuis 7 jours est oublié
MAX_INCIDENTS = 200
ECRIRE_TOUTES_S = 30             # un incident qui revient sans cesse : fichier réécrit au plus toutes les 30 s
RECENT_S = 24 * 3600             # « récent » pour le diagnostic
ATTENTE_NOUVEL_ESSAI_S = 10      # 16/12/2026 : écriture ratée (fichier occupé) : nouvel essai 10 s plus tard...
ESSAIS_MAX = 6                   # ... au plus 6 fois de suite (puis à la prochaine occasion, et à la fermeture)

_verrou = threading.RLock()
_incidents = None                # clé « module|sorte|quoi » -> fiche
_a_ecrire = {"sale": False, "derniere": 0.0, "minuteur": None, "essais": 0}


def _chemin():
    return jarvis_config.chemin(FICHIER)


def _charger():
    global _incidents
    if _incidents is None:
        try:
            with open(_chemin(), encoding="utf-8") as f:
                d = json.load(f)
            _incidents = d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            _incidents = {}
    return _incidents


def _module_appelant():
    """Le programme de Jarvis qui a appelé noter() (jarvis_cle_api, jarvis_regles...)."""
    try:
        cadre = sys._getframe(1)          # rapide (inspect.stack() relirait les sources à chaque appel)
        for _ in range(6):
            if cadre is None:
                break
            nom = os.path.splitext(os.path.basename(cadre.f_code.co_filename))[0]
            if nom != "jarvis_incidents":
                return nom
            cadre = cadre.f_back
    except Exception:
        pass
    return "?"


def _ecrire_maintenant():
    """Écrit le carnet. Renvoie True si c'est fait. 16/12/2026 (audit 2.13) : le carnet n'est marqué « à jour » qu'APRÈS
    une écriture réussie ; si elle rate (fichier occupé), un nouvel essai est prévu (avant : l'incident restait en mémoire
    et n'était jamais écrit)."""
    with _verrou:
        _a_ecrire["derniere"] = time.time()
        maintenant = time.time()
        d = _charger()
        for cle in [k for k, v in d.items() if maintenant - float(v.get("dernier", 0)) > GARDER_S]:
            del d[cle]
        if len(d) > MAX_INCIDENTS:
            for cle in sorted(d, key=lambda k: d[k].get("dernier", 0))[:len(d) - MAX_INCIDENTS]:
                del d[cle]
        try:
            provisoire = _chemin() + ".tmp"
            with open(provisoire, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=1)
            os.replace(provisoire, _chemin())
        except OSError:          # le seul endroit où l'on ne peut rien noter de plus : le carnet lui-même
            _a_ecrire["sale"] = True
            _a_ecrire["essais"] += 1
            if _a_ecrire["essais"] <= ESSAIS_MAX:
                m = threading.Timer(ATTENTE_NOUVEL_ESSAI_S, _vider)
                m.daemon = True
                _a_ecrire["minuteur"] = m
                m.start()
            return False
        _a_ecrire["sale"] = False
        _a_ecrire["essais"] = 0
        return True


def _ecrire_bientot():
    with _verrou:
        _a_ecrire["sale"] = True
        attente = ECRIRE_TOUTES_S - (time.time() - _a_ecrire["derniere"])
        if attente <= 0:
            _ecrire_maintenant()
            return
        if _a_ecrire["minuteur"] is None or not _a_ecrire["minuteur"].is_alive():
            m = threading.Timer(attente, _vider)
            m.daemon = True
            _a_ecrire["minuteur"] = m
            m.start()


def _vider():
    if _a_ecrire["sale"]:
        _ecrire_maintenant()


atexit.register(_vider)


def avant_sortie():
    """16/12/2026 : dernière écriture du carnet avant une fermeture qui saute atexit (os._exit). 3 essais rapprochés."""
    try:
        for _ in range(3):
            if not _a_ecrire["sale"] or _ecrire_maintenant():
                return
            time.sleep(0.2)
    except Exception:
        pass


def sortir(code=0):
    """À la place de os._exit(code) : écrit d'abord le carnet des incidents, puis ferme le programme."""
    avant_sortie()
    os._exit(code)


def noter(sorte, quoi="", erreur=None, explication="", module=None):
    """Note un incident. sorte : « sauvegarde ratée », « fichier abîmé »... ; quoi : le fichier ou la chose concernée ;
    erreur : l'exception (ou un texte) ; explication : une phrase pour la personne. Ne lève jamais d'erreur."""
    try:
        module = module or _module_appelant()
        detail = "" if erreur is None else (f"{type(erreur).__name__}: {erreur}" if isinstance(erreur, BaseException)
                                            else str(erreur))
        detail = detail[:300]
        cle = f"{module}|{sorte}|{quoi}"
        maintenant = time.time()
        with _verrou:
            d = _charger()
            fiche = d.get(cle)
            nouveau = fiche is None or fiche.get("resolu")
            if fiche is None:
                fiche = d[cle] = {"module": module, "sorte": str(sorte), "quoi": str(quoi), "nombre": 0,
                                  "premier": maintenant}
            fiche["nombre"] = int(fiche.get("nombre", 0)) + 1
            fiche["dernier"] = maintenant
            fiche["detail"] = detail
            fiche["resolu"] = False
            if explication:
                fiche["explication"] = str(explication)
            nombre = fiche["nombre"]
        if nouveau or nombre in (10, 100, 1000, 10000):
            print(f"(Incident : {sorte}{' - ' + str(quoi) if quoi else ''} dans {module}"
                  f"{' : ' + detail if detail else ''}{f' ({nombre} fois)' if nombre > 1 else ''})")
        if nouveau:
            _ecrire_maintenant()
        else:
            _ecrire_bientot()
    except Exception:
        pass


def reussite(sorte, quoi="", module=None):
    """La même chose a de nouveau marché : l'incident (s'il y en a un) est marqué résolu."""
    try:
        module = module or _module_appelant()
        cle = f"{module}|{sorte}|{quoi}"
        with _verrou:
            fiche = _charger().get(cle)
            if not fiche or fiche.get("resolu"):
                return
            fiche["resolu"] = True
            fiche["derniere_reussite"] = time.time()
        _ecrire_bientot()
    except Exception:
        pass


def liste(depuis_s=GARDER_S, non_resolus=False):
    """Les incidents récents, du plus récent au plus ancien (copies : on peut les modifier sans risque)."""
    try:
        maintenant = time.time()
        with _verrou:
            fiches = [dict(f) for f in _charger().values()
                      if maintenant - float(f.get("dernier", 0)) <= depuis_s and not (non_resolus and f.get("resolu"))]
        return sorted(fiches, key=lambda f: f.get("dernier", 0), reverse=True)
    except Exception:
        return []


def phrase(fiche):
    """Un incident dit simplement : « sauvegarde ratée (règles) : 3 fois, la dernière il y a 2 h. Explication »."""
    ecart = max(0, time.time() - float(fiche.get("dernier", 0)))
    if ecart < 3600:
        quand = f"il y a {max(1, int(ecart // 60))} min"
    elif ecart < 86400:
        quand = f"il y a {int(ecart // 3600)} h"
    else:
        quand = f"il y a {int(ecart // 86400)} j"
    texte = f"{fiche.get('sorte', '?')}" + (f" ({fiche['quoi']})" if fiche.get("quoi") else "")
    texte += f" : {fiche.get('nombre', 1)} fois, la dernière {quand}"
    if fiche.get("resolu"):
        texte += ", depuis résolu"
    if fiche.get("explication"):
        texte += ". " + fiche["explication"].rstrip(".") + "."
    return texte


def oublier():
    """Efface tous les incidents (bouton des réglages, ou essais)."""
    global _incidents
    with _verrou:
        _incidents = {}
        _ecrire_maintenant()
