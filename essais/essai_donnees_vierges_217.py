"""En essai, aucune écriture de secours dans les fichiers du projet, même sur panne."""
from pathlib import Path
import tempfile, os, sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as tmp:
    racine=Path(tmp)
    os.environ["JARVIS_DONNEES_ESSAI"]=str(racine/"copie")
    os.environ["JARVIS_ESSAI_DONNEES_VIERGES"]="1"
    import jarvis_config as cfg
    with patch.object(cfg,"DOSSIER",str(racine)):
        (racine/"profils").mkdir()
        (racine/"profils"/"temoin.txt").write_text("privé", encoding="utf8")
        profils=Path(cfg.chemin("profils"))
        assert profils == racine/"copie"/"profils" and not profils.exists()
        assert Path(cfg.chemin("profils","azura","memoire.json")) == profils/"azura"/"memoire.json"
        assert not (profils/"temoin.txt").exists()
        for f in ("rapports.json","personnalite.json","preferences.json","chat_assistance.json"):
            (racine/f).write_text("initial",encoding="utf8")
            cible=Path(cfg.chemin(f))
            assert cible==racine/"copie"/f and not cible.exists()
            cible.write_text("essai",encoding="utf8")
            assert (racine/f).read_text(encoding="utf8")=="initial"
        with patch.object(os,"makedirs",side_effect=PermissionError("refus fictif")):
            try:cfg.chemin("autre.json")
            except PermissionError:pass
            else:raise AssertionError("retour interdit au dossier source")
        with patch.dict(os.environ,JARVIS_ESSAI_DONNEES_VIERGES="0"):
            (racine/"temoin.txt").write_text("fictif",encoding="utf8")
            assert Path(cfg.chemin("temoin.txt")).read_text(encoding="utf8")=="fictif"
print("OK : quatre fichiers séparés, refus sur panne, copie de référence préservée")
