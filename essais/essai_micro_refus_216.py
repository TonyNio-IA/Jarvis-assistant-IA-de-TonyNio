# -*- coding: utf-8 -*-
"""2.16 (sujet 7) : micro refusé par Windows. La confidentialité de Windows est LUE (jamais modifiée) pour donner la vraie
cause : bloqué par la confidentialité -> le chemin du réglage ; autorisé -> autre application ou pilote (avant, le message
renvoyait vers un réglage déjà bon). Registre simulé : aucune lecture ni écriture du vrai registre."""
import os, sys, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_claude as J

ok = []


def verifier(bon, texte):
    ok.append(bool(bon))
    print(("OK   " if bon else "ÉCHEC") + " " + texte, flush=True)


ecrit = []


def faux_registre(valeurs):
    w = types.SimpleNamespace(HKEY_LOCAL_MACHINE="HKLM", HKEY_CURRENT_USER="HKCU")

    class Cle:
        def __init__(self, k):
            self.k = k

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def OpenKey(racine, chemin):
        k = (racine, chemin.endswith("NonPackaged"))
        if k not in valeurs:
            raise OSError("absente")
        return Cle(k)

    w.OpenKey = OpenKey
    w.QueryValueEx = lambda cle, nom: (valeurs[cle.k], 1)
    w.SetValueEx = lambda *a: ecrit.append(a)
    sys.modules["winreg"] = w


TOUT = {("HKLM", False): "Allow", ("HKCU", False): "Allow", ("HKCU", True): "Allow"}
faux_registre(TOUT)
verifier(J._confidentialite_micro() == "autorise", "tout autorisé : « autorise »")
faux_registre({**TOUT, ("HKCU", True): "Deny"})
verifier(J._confidentialite_micro() == "refuse", "applications de bureau bloquées : « refuse »")
faux_registre({**TOUT, ("HKLM", False): "Deny"})
verifier(J._confidentialite_micro() == "refuse", "bloqué pour tout le PC : « refuse »")
faux_registre({})
verifier(J._confidentialite_micro() is None, "illisible : inconnu (jamais une cause inventée)")
verifier(not ecrit, "le registre n'est jamais modifié")
verifier("autorise" in J.MICRO_REFUSE_AUTRE and "Confidentialité" in J.MICRO_REFUSE_MESSAGE, "deux messages distincts")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
