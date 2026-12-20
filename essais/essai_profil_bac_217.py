"""Le moteur des essais ne doit jamais chercher dans les dossiers du poste hôte."""
import sys,os,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent.resolve()))
with tempfile.TemporaryDirectory() as tmp:
    parent=Path(tmp).resolve()
    for cle in ("USERPROFILE","HOME","APPDATA","LOCALAPPDATA","OneDrive","OneDriveCommercial","OneDriveConsumer"):
        os.environ[cle]=str(parent)
    for lieu in ("Desktop","Documents","OneDrive/Documents","Downloads"):
        d=parent/lieu
        d.mkdir(parents=True,exist_ok=True)
        (d/"exterieur.txt").write_text("fictif")
    recent=parent/"Microsoft/Windows/Recent"
    recent.mkdir(parents=True)
    (recent/"exterieur.txt.lnk").write_bytes(b"fictif")
    import bac_a_sable as b
    import jarvis_demandes175 as doc
    bac=Path(b.DOSSIER).resolve()
    racines=[Path(r).resolve() for r in doc._racines()]
    print("Racines extérieures",sum(not r.is_relative_to(bac) for r in racines))
    assert all(r.is_relative_to(bac) for r in racines)
    for cle in ("USERPROFILE","HOME","APPDATA","LOCALAPPDATA","OneDrive","OneDriveCommercial","OneDriveConsumer"):
        assert not os.environ.get(cle) or Path(os.environ[cle]).resolve().is_relative_to(bac),cle
    assert Path.home().resolve().is_relative_to(bac)
    fichier=Path.home()/"Desktop"/"interieur.txt"
    fichier.parent.mkdir(parents=True,exist_ok=True)
    fichier.write_text("test")
    assert fichier.parent.resolve() in [Path(r).resolve() for r in doc._racines()]
    import jarvis_pilotage_windows as pilote
    interieur=Path(pilote._dossier_recent())
    assert interieur.resolve().is_relative_to(bac) and not pilote.recents()
    interieur.mkdir(parents=True,exist_ok=True)
    (interieur/"interieur.txt.lnk").write_bytes(b"fictif")
    assert [x[0] for x in pilote.recents()]==["interieur.txt"]
    _,r,e=b.essayer("ouvre mon dernier document")
    assert "interieur" in str(r).lower() and "exterieur" not in str(r).lower(),(r,e)
    assert all((parent/lieu/"exterieur.txt").read_text()=="fictif" for lieu in ("Desktop","Documents","OneDrive/Documents","Downloads"))
    print("OK, seul le document interne a été sélectionné")
