"""Vérifie le parcours complet sans lancer de programme ou de recherche."""
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as bac
import jarvis_contexte as ctx

with patch.object(bac.c, "_menu_demarrer", return_value={"truc": ("Truc", "fictif.lnk")}) as menu:
    for q in ("ouvre-le", "ouvre le truc", "lance ça", "ouvre-moi la chose",
              "lance celui-là", "démarre le machin", "ouvre-les", "Jarvis, lance-la"):
        traite, reponse, effets = bac.essayer(q)
        assert traite and "?" in reponse and not effets and bac.c.DERNIER_MODULE["nom"] == "contexte", (q, reponse, effets)
    menu.assert_not_called()
for q in ("ouvre le truc en bois", "ouvre la calculatrice", "lance le lecteur",
          "cherche le truc", "ne lance pas ça", "rappelle-moi de lancer ça", "ouvre les documents"):
    assert ctx.reecrire(q, "", None, "", "") is None, q
assert ctx.reecrire("ferme-le", "ouvre-moi Chrome", 2, "p", "p") == ("commande", "ferme chrome")
assert ctx.reecrire("ferme-le", "ouvre-moi Chrome", 2, "p", "autre") is None
assert ctx._appli_de("ouvre celui-là") is None
print("18 contrôles de référence réussis")
