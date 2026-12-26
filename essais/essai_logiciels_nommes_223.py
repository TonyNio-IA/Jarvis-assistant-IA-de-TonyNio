# -*- coding: utf-8 -*-
"""2.23 : ouvrir le logiciel demandé et jamais un autre (n° 95, 96, 276, 319, 322, 372, 383, 387). Menus inventés, tout est bloqué."""
import contextlib, io, os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="logi_")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_noms_logiciels as N, jarvis_web as W
BONS = RATES = 0


def note(ok, quoi, detail=""):
    global BONS, RATES
    BONS, RATES = BONS + bool(ok), RATES + (not ok)
    if not ok:
        print("NON  " + quoi, "|", str(detail)[:260])


# 1. la règle
OUI = """amazon music=Amazon Music|google crome=Google Chrome|vivaldie=Vivaldi|sm player=SMPlayer|team viewer=TeamViewer|firefoxe=Firefox|discorde=Discord|vlc=VLC media player|movavi=Movavi Video Editor 27|
visual studio=Visual Studio Code|teams=Microsoft Teams classic (work or school)|acrobat reader=Adobe Acrobat|epic games=Epic Games Launcher|riot games=Riot Client|opera gx=Opera GX Browser|money manager=Money Manager EX|prusa slicer=PrusaSlicer 2.9.8|
filmora=Wondershare Filmora 16|pdf element=Wondershare PDFelement|stream deck=Elgato Stream Deck|power director=CyberLink PowerDirector 365|right game=Riot Games|gimp 3=GIMP 3.2.8|tunderbird=Thunderbird|crome=Google Chrome|onglet opera gx=Opera GX"""
NON = """libreoffice=LibreWolf|steam=Teams|teams=Steam|openoffice=ONLYOFFICE|blender=Battle.net|amazon music=Amazon Games|google drive=Google Chrome|google earth=Google Chrome|microsoft word=Microsoft Edge|microsoft store=Microsoft Teams classic|adobe photoshop=Adobe Acrobat|
libreoffice writer=LibreOffice Calc|logitech options=Logitech G HUB|opera gx=Opera|gimp 3=GIMP 2|kalimux=Imou|fl studio=OBS Studio|studio one=OBS Studio|adobe premiere pro=Adobe Acrobat|windows media player=VLC media player|epic games=Amazon Games|bitwarden=Bitdefender|word=WordPad|obs=Obsidian|signal=Steam|zoom=Zotero"""
for L, attendu in ((OUI, True), (NON, False)):
    for x in L.replace("\n", "").split("|"):
        d, n = x.split("=")
        note(N.convient(d, n) == attendu, f"« {d} » {'est' if attendu else 'n’est pas'} {n}")

# 2. les vraies demandes, avec un menu inventé
NOMS = ["Google Chrome", "LibreWolf", "Vivaldi", "Microsoft Teams classic", "Wondershare Filmora 16", "Wondershare PDFelement", "Elgato Stream Deck", "VLC media player", "VLC media player skinned", "VLC media player - reset preferences and cache files",
        "Amazon Games", "Riot Client", "Paint.NET", "LibreOffice Writer", "LibreOffice Calc", "Desktop Image Resizer", "Navigateur Opera GX", "OBS Studio (64bit)"]
menu = {c._sans_accents(n): (n, "X:\\" + n + ".lnk") for n in NOMS}
c._menu_demarrer = lambda rafraichir=False: menu
c._store = {}; c._applications_store = lambda *a, **k: {}
c.applications_connues = lambda: {n: {"chemin": __file__} for n in ("Amazon Games", "LibreWolf", "Google Chrome")}
W.navigateur_installe = lambda p: "X:\\chrome.exe" if p == "chrome" else None


def dire(p):
    c._annuler_confirmation(); c._derniere_locale.update(texte="", quand=0.0); del bac.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        r = str(c.commande_instantanee([p], annoncer=lambda *a, **k: None))
    return r, " ; ".join(str(x) for x in bac.bloque)


OUVRE = {"ouvre Filmora": "Filmora 16.lnk", "ouvre PDFelement": "PDFelement.lnk", "lance Stream Deck": "Stream Deck.lnk", "ouvre VLC": "VLC media player.lnk", "ouvre VLC media player": "VLC media player.lnk",
         "ouvre Teams": "Teams classic.lnk", "ouvre Riot Games": "Riot Client.lnk", "ouvre Paint.NET": "Paint.NET.lnk", "ouvre LibreOffice Writer": "Writer.lnk", "ouvre Desktop Image Resizer": "Resizer.lnk", "ouvre OBS": "OBS Studio (64bit).lnk", "ouvre Opera GX": "Opera GX.lnk", "ouvre LibreWolf": "LibreWolf.lnk"}
for p, fin in OUVRE.items():
    r, a = dire(p); note(fin in a, p + " ouvre " + fin, (r, a))
JAMAIS = {"ouvre Amazon Music": "Games", "ouvre le Microsoft Store": "Teams", "ouvre Google Earth": "chrome.exe", "ouvre Photoshop": ".lnk", "ouvre Steam": "Teams", "ouvre OpenOffice": ".lnk", "ouvre FL Studio": "OBS", "ouvre Bitwarden": ".lnk"}
for p, mal in JAMAIS.items():
    r, a = dire(p); note(mal not in a, p + " n'ouvre jamais " + mal, (r, a))
r, a = dire("ouvre LibreOffice"); note("LibreWolf" not in a and "Writer" in r and "Calc" in r, "LibreOffice : demande lequel", (r, a))
note("ms-windows-store" in dire("ouvre le Microsoft Store")[1], "le Microsoft Store s'ouvre", dire("ouvre le Microsoft Store"))

# 3. ce qui marchait marche toujours
for p, fin in {"ouvre la calculatrice s'il te plaît": "alculatrice", "ouvre le bloc-notes": "notepad", "ouvre mes documents": "Documents", "ouvre mes images": "Pictures", "ouvre le dossier téléchargements": "Downloads", "ouvre Chrome": "chrome", "ouvre le panneau de configuration": "control",
               "ouvre le gestionnaire des tâches": "taskmgr", "ouvre l'explorateur de fichiers": "explorer", "ouvre google": "", "ouvre internet": ""}.items():
    r, a = dire(p); note((fin in a or fin in r) and "ne trouve pas" not in r and r != "None", p, (r, a))

# 4. les grands sites
for p, adr in {"ouvre SNCF Connect": "sncf-connect.com", "ouvre la Fnac": "fnac.com", "ouvre Disney Plus": "disneyplus.com", "ouvre Disney+": "disneyplus.com", "ouvre Prime Video": "primevideo.com", "ouvre Le Monde": "lemonde.fr", "ouvre l'Équipe": "lequipe.fr", "ouvre LinkedIn": "linkedin.com",
               "ouvre Google Maps": "google.com/maps", "ouvre Google Traduction": "translate.google", "ouvre Google Photos": "photos.google", "ouvre Google Drive": "drive.google", "ouvre Airbnb": "airbnb.fr", "ouvre le site de la fnac": "fnac.com", "va sur le site du monde": "lemonde.fr",
               "ouvre Boursorama": "boursorama.com", "ouvre Allociné": "allocine.fr", "ouvre Leclerc": "e.leclerc", "ouvre le site de Deliveroo": "deliveroo.fr", "ouvre Canal Plus": "canalplus.com"}.items():
    r, a = dire(p); note(adr in a, p, (r, a))
for p in ("ouvre mon fichier carrefour", "ouvre la porte", "ouvre orange mécanique", "ouvre le monde de Nemo", "ouvre une note temu"):
    r, a = dire(p); note("https://" not in a or "google.com/search" in a, p + " : aucun site deviné", (r, a))
r, _ = dire("ouvre Disney Plus"); note("tapez le titre" in r or "tape le titre" in r or "Disney" in r, "Disney Plus", r)

# 5. le navigateur nommé
for p in ("ouvre wikipédia dans Chrome", "ouvre youtube avec Chrome", "ouvre leboncoin dans Google Chrome", "va sur la fnac avec chrome"):
    r, a = dire(p); note("chrome.exe" in a and "https://" in a and "Chrome" in r, p, (r, a))
r, a = dire("ouvre wikipédia dans Firefox"); note("pas installé" in r and not a.count("https"), "navigateur absent : le dire", (r, a))
print(f"TOTAL {BONS} sur {BONS + RATES}")
sys.exit(1 if RATES else 0)
