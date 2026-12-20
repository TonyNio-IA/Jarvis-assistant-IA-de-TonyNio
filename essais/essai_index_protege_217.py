"""Index de mémoire, essai sur fichiers et modules temporaires exclusivement."""
from pathlib import Path
import tempfile,sys,types,os,runpy,hashlib,shutil
source=Path(__file__).resolve().parents[1]/"jarvis_memoire_fts.py"
os.environ.pop("JARVIS_DONNEES_ESSAI",None)
with tempfile.TemporaryDirectory() as t:
    racine=Path(t)/'Jarvis'
    racine.mkdir()
    module=racine/'jarvis_memoire_fts.py'
    shutil.copyfile(source,module)
    mem=types.SimpleNamespace(FICHIER=str(racine/'memoire.json'))
    sys.modules['jarvis_memoire']=mem
    os.environ.pop('JARVIS_JOURNAL_ESSAI',None)
    m=runpy.run_path(str(module))
    def base():return Path(m['chemin']())
    assert base()==racine/'memoire_index.db'
    avec=m['_connexion']()
    avec.close()
    h=lambda:hashlib.sha256((racine/'memoire_index.db').read_bytes()).digest()
    avant=h()
    os.environ['JARVIS_JOURNAL_ESSAI']=str(Path(t)/'journal')
    test=base()
    m['archiver']('2026','fictif','fictif')
    print('index identique',avant==h(),'chemin séparé',test!=racine/'memoire_index.db')
    assert avant==h() and test!=racine/'memoire_index.db'
    assert m['compter']()==1
    mem.FICHIER=str(racine/'profils'/'fictif'/'memoire.json')
    assert base()!=test and not base().is_relative_to(racine)
    mem.FICHIER=str(Path(t)/'exemple'/'memoire.json')
    assert base()==Path(t)/'exemple'/'memoire_index.db'
    mem.FICHIER=str(racine/'memoire.json')
    assert base()==test
    del os.environ['JARVIS_JOURNAL_ESSAI']
    assert base()==racine/'memoire_index.db'
    assert m['compter']()==0
    print('OK')

sys.exit(0)
