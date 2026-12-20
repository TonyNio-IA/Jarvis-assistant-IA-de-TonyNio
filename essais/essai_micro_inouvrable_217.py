# -*- coding: utf-8 -*-
"""2.17 (défaut du parc P7, audit de Codex) : un micro qui ne s'ouvre pas n'est appelé « refusé par Windows » que si le
blocage est LU dans la confidentialité de Windows. Périphérique invalide (-9996) et cause inconnue ont leur message.
Puis la reprise sans redémarrage : dès que le micro s'ouvre, l'écoute reprend. Tout est simulé : ni micro, ni registre."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
    import jarvis_claude as J
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

INVALIDE = "Error opening InputStream: Invalid device [PaErrorCode -9996]"
HOTE = "Error opening InputStream: Unanticipated host error [PaErrorCode -9999]: 'Undefined external error.' [MME error 1]"
print("1. Le message selon la cause")
for erreur, cause, attendu, etat, nom in (
        (INVALIDE, "refuse", J.MICRO_REFUSE_MESSAGE, "Micro refusé", "blocage lu dans Windows : le réglage de confidentialité"),
        (HOTE, "refuse", J.MICRO_REFUSE_MESSAGE, "Micro refusé", "blocage lu dans Windows, autre erreur : même réglage"),
        (INVALIDE, "autorise", J.MICRO_INVALIDE, "Micro indisponible", "-9996 alors que Windows autorise : périphérique invalide"),
        (INVALIDE, None, J.MICRO_INVALIDE, "Micro indisponible", "-9996 et autorisation illisible : périphérique invalide, pas un refus"),
        (HOTE, "autorise", J.MICRO_REFUSE_AUTRE, "Micro indisponible", "erreur d'hôte alors que Windows autorise : autre application ou pilote"),
        (HOTE, None, J.MICRO_INOUVRABLE, "Micro indisponible", "erreur d'hôte et autorisation illisible : cause inconnue"),
        ("", None, J.MICRO_INOUVRABLE, "Micro indisponible", "erreur vide : cause inconnue")):
    texte, court, mot = J.message_micro_inouvrable(erreur, cause)
    verifier(texte == attendu and court == etat, nom, (texte[:50], court))
verifier("refuse" not in J.MICRO_INVALIDE.lower() and "refuse" not in J.MICRO_INOUVRABLE.lower(), "les deux nouveaux messages n'accusent pas Windows")
verifier(all("écrire" in m for m in (J.MICRO_INVALIDE, J.MICRO_INOUVRABLE, J.MICRO_REFUSE_MESSAGE, J.MICRO_REFUSE_AUTRE)),
         "chaque message rappelle qu'on peut écrire en attendant")

print("2. Reprise sans redémarrage")
vus = {"etats": [], "titres": [], "essais": 0}
class FauxFlux:
    demarre = False
    def start(self): self.demarre = True
    def stop(self): pass
    def close(self): pass
def ouvrir():
    vus["essais"] += 1
    if vus["essais"] < 3:
        raise RuntimeError(INVALIDE)
    return FauxFlux()
J._ouvrir_micro = ouvrir
J._patienter = lambda s: None
J._confidentialite_micro = lambda: None
J.etat = lambda *a, **k: vus["etats"].append(a)
J.sous_titre = lambda t="", *a, **k: vus["titres"].append(t)
J.rapport = lambda *a, **k: None
J.sd = type("FauxSD", (), {"_terminate": staticmethod(lambda: None), "_initialize": staticmethod(lambda: None)})
classe = next(v for v in vars(J).values() if isinstance(v, type) and hasattr(v, "_attendre_ouverture"))
micro = classe.__new__(classe)
micro.flux = None
with contextlib.redirect_stdout(io.StringIO()) as s:
    micro._attendre_ouverture(RuntimeError(INVALIDE))
journal = s.getvalue()
verifier(vus["essais"] == 3 and micro.flux is not None and micro.flux.demarre, "le micro est réessayé jusqu'à s'ouvrir (3e essai), sans relance de Jarvis", vus["essais"])
verifier(vus["titres"][0] == J.MICRO_INVALIDE and vus["titres"][-1] == "", "message « périphérique invalide » affiché puis retiré à la reprise", vus["titres"])
verifier(vus["etats"][0] == ("erreur", "Micro indisponible") and vus["etats"][-1] == ("veille",), "état : indisponible, puis veille", vus["etats"])
verifier("refusé" not in journal and "périphérique invalide" in journal and "(Micro ouvert.)" in journal, "journal : cause exacte, sans « refusé »", journal)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
