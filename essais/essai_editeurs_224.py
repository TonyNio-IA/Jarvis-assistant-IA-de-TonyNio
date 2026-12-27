"""Vérifie la cible réellement ouverte, sans lancer de programme."""
from unittest.mock import patch
import os
import bac_a_sable as bac
import jarvis_installation as i
c = bac.c
chemins = []
with patch.object(c, "_store", {}), patch.object(c, "_menu_demarrer", return_value={"notepad": ("Notepad",r"X:\notepad.exe")}) as menu, \
        patch.object(c.jarvis_web, "_exe_installe", return_value=None) as registre, \
        patch.dict(os.environ, {"ProgramFiles":"X:\\absent", "ProgramFiles(x86)":"X:\\absent", "LOCALAPPDATA":"X:\\absent"}), \
        patch.object(os, "startfile", side_effect=chemins.append), patch.dict(i.EN_COURS, {}, clear=True):
    def dire(phrase):
        chemins.clear()
        rep = str(c.commande_instantanee([phrase], annoncer=lambda *args:None))
        print(phrase, rep, len(chemins))
        return rep
    for commande in ("ouvre notepad++", "lance notepad plus plus", "ouvre-moi notepad plus plus tout de suite"):
        rep = dire(commande)
        assert "Notepad++" in rep and not chemins and "trouve pas" in rep, (commande, rep)
    i.EN_COURS["Notepad++.Notepad++"] = "Notepad++"
    for commande in ("ouvre notepad++", "ouvre notepad plus plus"):
        assert "en cours d'installation" in dire(commande) and not chemins
    assert "J'ouvre Notepad" in dire("ouvre notepad") and chemins == [r"X:\notepad.exe"]
    i.EN_COURS.clear()
    menu.return_value = {"notepad++": ("Notepad++", r"X:\Notepad++.lnk")}
    assert "J'ouvre Notepad" in dire("ouvre notepad") and len(chemins)==1 and os.path.basename(chemins[0]).lower()=="notepad.exe"
    assert "Notepad++" in dire("ouvre notepad plus plus") and chemins == [r"X:\Notepad++.lnk"]
    menu.return_value = {}
    registre.return_value = r"X:\Logiciels\Notepad++\notepad++.exe"
    assert "Notepad++" in dire("ouvre notepad++") and chemins == [registre.return_value]
    assert c._ouvrir_editeur_224(" notepad et la calculatrice") is None
    assert c._ouvrir_editeur_224(" notepad pour écrire") is None
    assert c._ouvrir_editeur_224(" notepad++ avec un fichier") is None
print("OK éditeurs distincts")
