"""Ouvertures sur un à trois écrans simulés. Aucune vraie fenêtre."""
import sys
from pathlib import Path
from unittest.mock import patch, Mock
sys.path.insert(0, str(Path(__file__).parent.resolve()))
import bac_a_sable as b
import jarvis_demandes222 as d
import jarvis_fenetres as f

g = (-1080, -180, 0, 1740, 11)
p = (0, 0, 1920, 1080, 22)
droit = (1920, 0, 3840, 1080, 33)
haut = (0, -1080, 1920, 0, 44)
zones = [g, p, droit]
cas = 0
for mot, ident in (("premier écran", 11), ("écran 1", 11), ("écran un", 11), ("écran à gauche", 11),
                   ("écran de droite", 33), ("écran vertical", 11), ("écran en portrait", 11), ("écran horizontal", None),
                   ("écran deux", 22), ("écran principal", 22), ("écran secondaire", None), ("troisième écran", 33),
                   ("écran trois", 33), ("écran numéro 3", 33), ("3ème écran", 33), ("autre écran", None)):
    m = d._SUR_ECRAN.match("ouvre Chrome sur mon " + mot)
    assert m and d._destination(m["ou"], zones, 22) == ident, mot
    cas += 1
assert d._destination("écran de gauche", [haut, p], 22) is None
assert d._destination("écran 3", [g, p], 22) is None
assert d._destination("écran en paysage", [g, p], 22) == 22
assert d._destination("autre écran", [p, droit], 22) == 33
assert d._destination("écran 1", [p], 22) == 22
assert d._SUR_ECRAN.match("tu sais ouvrir chrome sur mon écran vertical ?") is None
u = Mock()
u.MonitorFromPoint.return_value = 22
u.MonitorFromWindow.return_value = 22
with patch.object(f, "user32", u), patch.object(f, "ecrans", return_value=zones), \
        patch.object(d.d218, "_restreint", return_value=False), patch.object(b.c, "_commande_ouvrir") as ouvrir:
    for phrase in ("ouvre Chrome sur mon écran horizontal", "ouvre Chrome sur l'autre écran"):
        assert "quel numéro" in d.ouvrir_autre_ecran(phrase)
    ouvrir.assert_not_called()
    assert f.vers_autre_ecran(5, cible=44) == "absent"
    assert f.vers_autre_ecran(5, cible=22) == "deja"
    u.SetWindowPos.assert_not_called()
    with patch.object(d, "_fenetre_ouverte", return_value=5), patch.object(f, "_ecran_de", return_value=22), \
            patch.object(f, "vers_autre_ecran") as mouvement:
        d._deplacer_apres("Chrome", set(), 33)
        mouvement.assert_called_once_with(5, cible=33)
        with patch.object(d.d218, "_restreint", return_value=True):
            d._deplacer_apres("Chrome", set(), 11)
            assert mouvement.call_count == 1
with patch.object(f, "fenetres", return_value=[(17, "Photo", "Photos")]), patch.object(f, "trouver", return_value=None), \
        patch.object(d, "time") as temps:
    temps.monotonic.side_effect = [0, 4, 17]
    assert d._fenetre_ouverte("chrome", set()) is None
print("OK, écrans simulés et", cas, "formulations vérifiées.")
