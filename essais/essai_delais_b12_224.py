# -*- coding: utf-8 -*-
"""2.24 (B12) : où passe le temps d'une demande. Horloge simulée, durées fictives.
Les fonctions sont extraites du source : Jarvis n'est ni importé ni lancé. Aucun micro, son, réseau ni rapport réel.
    essai_delais_b12_224.py [dossier du code]"""
import ast, collections, json, os, re, sys, types
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECRET = "Zorblax"
bons, rates = [], []


def ok(quoi, test):
    try:
        vrai, detail = test()
    except Exception as e:
        vrai, detail = False, f"{type(e).__name__} : {e}"
    (bons if vrai else rates).append(quoi)
    print("  ok   " if vrai else "  NON  ", quoi, "" if vrai else f"| {detail}")


TEXTES = {m: open(os.path.join(RACINE, m + ".py"), encoding="utf-8-sig").read() for m in ("jarvis_claude", "jarvis_rapports", "jarvis_parakeet")}
ARBRES = {m: ast.parse(t) for m, t in TEXTES.items()}


def extraire(module, voulus, espace):
    def noms(n):
        return [c.id for c in n.targets if isinstance(c, ast.Name)] if isinstance(n, ast.Assign) else [getattr(n, "name", "")]
    corps = [n for n in ARBRES[module].body if set(noms(n)) & set(voulus.split())]
    exec(compile(ast.Module(corps, type_ignores=[]), module, "exec"), espace)
    return espace


class H:
    t = 1000.0
    time = perf_counter = staticmethod(lambda: H.t)


def monde():
    H.t = 1000.0
    lignes, comptes = [], []
    e = {"time": H, "_demande_ecrite": False, "_veille_windows": lambda: e["veille"], "veille": 0, "jarvis_voix": types.SimpleNamespace(niveau=0.0),
         "rapport": lambda *a, **k: comptes.append(a), "print": lambda *a, **k: lignes.append(" ".join(map(str, a))), "coupe_par_jarvis": False,
         "jarvis_conversation": types.SimpleNamespace(coupe_par_voix=False), "_garder_suite_du_nom": lambda: None, "_interruption_corps": lambda: False,
         "lignes": lignes, "comptes": comptes}
    return extraire("jarvis_claude", """_chrono _mesure_ecoute _premiere_voix _mesure_du_tour _repere_veille _chrono_veille _noter_premiere_voix _parler_reponse
        _stats_interruption interruption""", e)


def parole(attente, dure=2.0, silence=False):
    """parler() simulé : le son sort « attente » secondes après l'appel ; l'interruption est interrogée toutes les 30 ms."""
    e = monde()

    def parler(texte):
        fin = H.t + attente + dure
        debut = H.t + attente
        while H.t < fin:
            e["jarvis_voix"].niveau = 0.3 if H.t >= debut and not silence else 0.0
            e["interruption"]()
            H.t += 0.03
        return False
    e["parler"] = parler
    depart = H.t; H.t += 3.0                                  # 3 s de traitement
    r = e["_parler_reponse"](SECRET, depart, 0.5)
    return e, r


def premiere_voix():
    e, r = parole(0.9)
    c = {a[1]: a[2] if len(a) > 2 else 1 for a in e["comptes"]}
    return r is False and c.get("voix_nb") == 1 and 900 <= c["voix_prete_ms"] <= 940 and 4400 <= c["voix_ms"] <= 4440, c


ok("première voix : 0,9 s après la réponse prête, 4,4 s après la fin de l'écoute, sans la durée de la réponse", premiere_voix)
ok("ni journal ni compteur ne contient le texte dit", lambda: (lambda e: (e["lignes"] and SECRET not in repr(e["lignes"]) + repr(e["comptes"]), e["lignes"]))(parole(0.5)[0]))
ok("aucun son mesurable (mode nuit, voix de Windows) : rien n'est inventé", lambda: (lambda e: (not e["comptes"], e["comptes"]))(parole(0.5, silence=True)[0]))
ok("hors d'une réponse, rien n'est mesuré", lambda: (lambda e: (e["interruption"]() is False and e["_premiere_voix"][0] == -1.0, e["_premiere_voix"]))(monde()))


def tour(fin=999.0, transcription=0.8, ecrite=False):
    e = monde(); e["_demande_ecrite"] = ecrite
    e["_mesure_ecoute"].update(fin=fin, ecoute=4.0, fin_phrase=1.0)
    return e["_mesure_du_tour"](H.t, transcription), dict(e["_mesure_ecoute"])


ok("l'écoute de cette demande est comptée, une seule fois", lambda: (tour() == ({"ecoute": 4.0, "fin_phrase": 1.0}, {}), tour()))
ok("une écoute ancienne n'est pas attribuée à cette demande", lambda: (tour(fin=950.0) == ({}, {}), tour(fin=950.0)))
ok("une demande écrite n'a pas d'écoute", lambda: (tour(ecrite=True) == ({}, {}), tour(ecrite=True)))


def veille(ms):
    e = monde(); r = e["_repere_veille"](); e["veille"] = ms; e["_chrono_veille"](r)
    return e["_chrono"].get("veille")


ok("PC endormi 15 min pendant la demande : dit à part", lambda: (veille(900000) == 900.0, veille(900000)))
ok("PC resté éveillé : rien", lambda: (veille(20) is None, veille(20)))

# ---- le rapport : les nouvelles étapes passent, rien d'autre
R = extraire("jarvis_rapports", "_ETAPES _CLES_ECOUTE _PHASES_PERTE _SONDES _CODES PAR_IA _chronologie _bilan_delais _incident_audio_valide", {"re": re, "collections": collections})


def etapes():
    ev = dict(genre="reponse", t=1, par="local", duree_s=3, demande=SECRET, inconnue_ms=5, **{k + "_ms": 10 for k in ("ecoute", "fin_phrase", "reprise", "veille", "transcription")})
    l = R["_chronologie"]([ev])[0]
    return all(l.get(k + "_ms") == 10 for k in ("ecoute", "fin_phrase", "reprise", "veille", "transcription")) and SECRET not in repr(l) and "inconnue_ms" not in l, l


ok("les étapes ajoutées arrivent dans le rapport, en nombres, sans la demande", etapes)
ok("bilan : moyennes justes", lambda: (lambda b: (b == {"premiere_voix": {"reponses": 2, "moyenne_ms": 1500, "apres_reponse_ms": 700},
                                                       "execution_ia": {"actions": 1, "moyenne_ms": 80}}, b))(
    R["_bilan_delais"](collections.Counter(voix_nb=2, voix_ms=3000, voix_prete_ms=1400, exec_nb=1, exec_ms=80))))
ok("aucune mesure : bilan vide", lambda: (R["_bilan_delais"](collections.Counter()) == {}, ""))
ok("les compteurs envoyés sont connus des rapports", lambda: (set(re.findall(r'rapport\("ecoute", "((?:voix|exec)_\w+)"', TEXTES["jarvis_claude"])) ==
                                                         {k for k in R["_CLES_ECOUTE"] if k.startswith(("voix_", "exec_"))} != set(), R["_CLES_ECOUTE"]))


# ---- transcription : ni oubliée, ni comptée deux fois (lecture du source)
def fonction(nom):
    return next(ast.get_source_segment(TEXTES["jarvis_claude"], n) for n in ARBRES["jarvis_claude"].body if getattr(n, "name", "") == nom)


ok("Parakeet puis Whisper : les deux temps sont additionnés", lambda: ("duree_whisper = calcul_parakeet + time.time() - debut_whisper" in fonction("_transcrire"), "Parakeet oublié"))
ok("chaque écoute repart de zéro", lambda: ("duree_whisper = 0.0" in fonction("ecouter_demande") and "duree_whisper = 0.0" in fonction("main")
                                           and "duree_whisper" in re.search(r"global (.*)", fonction("main")).group(1), "transcription d'avant comptée"))


def demarrage(deja):
    e, etat = monde(), {} if deja is None else {"deja_pret_avant": deja}
    e.update(jarvis_parakeet=types.SimpleNamespace(etat=etat, _suivi=lambda: {}))
    sys.modules["psutil"] = types.SimpleNamespace(Process=lambda: types.SimpleNamespace(create_time=lambda: H.t - 12.34))
    extraire("jarvis_claude", "_noter_demarrage", e)
    e["_noter_demarrage"]()
    return etat.get("ecoute_prete_s"), e["lignes"][0]


ok("démarrage : premier et suivants distingués, avec la durée", lambda: (demarrage(None)[0] == 12.3 and "premier" in demarrage(None)[1] and "déjà installé" in demarrage(True)[1], demarrage(None)))

print(f"\n{len(bons)} réussis, {len(rates)} ratés.")
sys.exit(1 if rates else 0)
