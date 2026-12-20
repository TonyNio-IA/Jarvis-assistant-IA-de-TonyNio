"""Météo détaillée et conversation. Aucune localisation ni requête réelle."""
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as bac
import jarvis_comprendre as k
import jarvis_local as local

c = bac.c
for ville in ("Valfictif", "valfictif", "L'Étang-Fictif", "bourg en vallée", "Val-sur-Rive"):
    for moment in ("en ce moment", "demain", "aujourd’hui", "ce matin", "s’il te plaît", "après-demain"):
        q = f"il pleut à {ville} {moment}"
        assert k._contexte_meteo(q)[0] == ville, (q, k._contexte_meteo(q))
for q in ("il y a du vent", "à quelle heure va-t-il pleuvoir", "météo à midi", "il neige à 15 heures"):
    assert not k._contexte_meteo(q)[0], q
with patch.object(c, "_lieu", return_value=None) as lieu, patch.object(c, "_json") as service:
    for ville in ("valfictif", "Val-sur-Rive"):
        q = f"il pleut à {ville} en ce moment"
        local._meteo(local._sans_accents(q.lower()), q)
        lieu.assert_called_once_with(ville)
        lieu.reset_mock()
        q = f"météo à {ville} en ce moment"
        c._commande_meteo(q.lower(), q)
        lieu.assert_called_once_with(ville)
        lieu.reset_mock()
    service.assert_not_called()
with patch.object(k, "_profil_en_cours", return_value="profil1") as profil:
    k.noter_sujet(["météo à valfictif", "météo à bourgfictif"], "temps clair", str.lower)
    assert k.suivi(["et demain"], str.lower) == ["quel temps fait-il demain à valfictif"]
    profil.return_value = "profil2"
    assert k.suivi(["et demain"], str.lower) is None
print("OK lieux, prévisions détaillées, variantes et profils")
