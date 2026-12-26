# -*- coding: utf-8 -*-
"""2.23 - installer et retirer un logiciel : le bon, avec des nouvelles, et vérifié auprès de Windows (n° 70, 71, 72, 80, 94, 292, 371).

  choix        les logiciels courants ont leur identifiant officiel (vérifié dans le catalogue de Windows le 25/12/2026) ; pour les
               autres, une seule règle, et une question dès que le nom n'est pas exactement celui demandé
  installation un petit texte sur le réacteur pendant l'installation, une phrase à la fin, dite seulement après avoir relu la liste
               des programmes de Windows
  retrait      après un « oui », jamais avec un profil enfant ou invité ; jamais Windows, l'antivirus ni ce dont Jarvis a besoin
Aucune de ces commandes ne part sans confirmation (voir jarvis_demandes175.installer_programme)."""
import difflib
import glob
import os
import re
import shutil
import tempfile
import time
import unicodedata

# nom dit -> (identifiant, nom dans le catalogue)
CATALOGUE = {
    "1password": ("AgileBits.1Password", "1Password"),
    "7-zip": ("7zip.7zip", "7-Zip"),
    "adobe creative cloud": ("Adobe.CreativeCloud", "Adobe Creative Cloud"),
    "adobe reader": ("Adobe.Acrobat.Reader.64-bit", "Adobe Acrobat Reader (64-bit)"),
    "affinity": ("Canva.Affinity", "Affinity"),
    "aida64": ("FinalWire.AIDA64.Extreme", "AIDA64 Extreme"),
    "aimp": ("AIMP.AIMP", "AIMP"),
    "amazon games": ("Amazon.Games", "Amazon Games"),
    "amazon music": ("Amazon.Music", "Amazon Music"),
    "android studio": ("Google.AndroidStudio", "Android Studio"),
    "anki": ("Anki.Anki", "Anki"),
    "anydesk": ("AnyDesk.AnyDesk", "AnyDesk"),
    "arduino": ("ArduinoSA.IDE.stable", "Arduino IDE"),
    "audacity": ("Audacity.Audacity", "Audacity"),
    "autohotkey": ("AutoHotkey.AutoHotkey", "AutoHotkey"),
    "avidemux": ("Avidemux.Avidemux", "Avidemux"),
    "bandicam": ("BandicamCompany.Bandicam", "Bandicam"),
    "bandizip": ("Bandisoft.Bandizip", "Bandizip"),
    "battle.net": ("Blizzard.BattleNet", "Battle.net Setup"),
    "bitwarden": ("Bitwarden.Bitwarden", "Bitwarden"),
    "bleachbit": ("BleachBit.BleachBit", "BleachBit"),
    "blender": ("BlenderFoundation.Blender", "blender"),
    "brave": ("Brave.Brave", "Brave"),
    "calibre": ("calibre.calibre", "calibre"),
    "camtasia": ("TechSmith.Camtasia", "Camtasia"),
    "canva": ("Canva.Canva", "Canva"),
    "capcut": ("ByteDance.CapCut", "CapCut"),
    "ccleaner": ("Piriform.CCleaner", "CCleaner 7"),
    "chrome": ("Google.Chrome", "Google Chrome"),
    "chromium": ("Hibbiki.Chromium", "Chromium"),
    "claude": ("Anthropic.Claude", "Claude"),
    "claude code": ("Anthropic.ClaudeCode", "Claude Code"),
    "corsair icue": ("Corsair.iCUE.5", "Corsair iCUE5 Software"),
    "cpu-z": ("CPUID.CPU-Z", "CPUID CPU-Z"),
    "crystaldiskinfo": ("CrystalDewWorld.CrystalDiskInfo", "CrystalDiskInfo"),
    "cura": ("Ultimaker.Cura", "Ultimaker Cura"),
    "curseforge": ("Overwolf.CurseForge", "CurseForge"),
    "darktable": ("darktable.darktable", "darktable"),
    "deezer": ("Deezer.Deezer", "Deezer"),
    "digikam": ("KDE.digiKam", "digiKam"),
    "discord": ("Discord.Discord", "Discord"),
    "dropbox": ("Dropbox.Dropbox", "Dropbox"),
    "duckduckgo": ("DuckDuckGo.DesktopBrowser", "DuckDuckGo"),
    "ea": ("ElectronicArts.EADesktop", "EA app"),
    "element": ("Element.Element", "Element"),
    "elgato stream deck": ("Elgato.StreamDeck", "Elgato Stream Deck"),
    "em client": ("eMClient.eMClient", "eM Client"),
    "epic games": ("EpicGames.EpicGamesLauncher", "Epic Games Launcher (Legacy)"),
    "evernote": ("Evernote.Evernote", "Evernote"),
    "everything": ("voidtools.Everything", "Everything"),
    "excel": ("Microsoft.Office", "Microsoft 365 Apps for enterprise"),
    "faststone image viewer": ("FastStone.Viewer", "FastStone Image Viewer"),
    "figma": ("Figma.Figma", "Figma"),
    "filmora": ("Wondershare.Filmora", "Wondershare Filmora"),
    "firefox": ("Mozilla.Firefox.fr", "Mozilla Firefox (fr)"),
    "flameshot": ("Flameshot.Flameshot", "Flameshot"),
    "foobar2000": ("PeterPawlowski.foobar2000", "foobar2000"),
    "foxit": ("Foxit.FoxitReader", "Foxit PDF Reader"),
    "free download manager": ("SoftDeluxe.FreeDownloadManager", "Free Download Manager"),
    "freecad": ("FreeCAD.FreeCAD", "FreeCAD"),
    "geforce now": ("Nvidia.GeForceNow", "NVIDIA GeForce NOW"),
    "geogebra": ("GeoGebra.Classic", "GeoGebra Classic"),
    "gimp": ("GIMP.GIMP.3", "GIMP"),
    "git": ("Git.Git", "Git"),
    "github desktop": ("GitHub.GitHubDesktop", "GitHub Desktop"),
    "glary utilities": ("Glarysoft.GlaryUtilities", "Glary Utilities"),
    "gnucash": ("GnuCash.GnuCash", "GnuCash"),
    "gog": ("GOG.Galaxy", "GOG GALAXY"),
    "google drive": ("Google.GoogleDrive", "Google Drive"),
    "google earth": ("Google.EarthPro", "Google Earth Pro"),
    "gpu-z": ("TechPowerUp.GPU-Z", "TechPowerUp GPU-Z"),
    "greenshot": ("Greenshot.Greenshot", "Greenshot"),
    "handbrake": ("HandBrake.HandBrake", "HandBrake"),
    "heroic": ("HeroicGamesLauncher.HeroicGamesLauncher", "Heroic"),
    "homebank": ("HomeBank.HomeBank", "HomeBank"),
    "hwinfo": ("REALiX.HWiNFO", "HWiNFO®"),
    "hwmonitor": ("CPUID.HWMonitor", "CPUID HWMonitor"),
    "inkscape": ("Inkscape.Inkscape", "Inkscape"),
    "irfanview": ("IrfanSkiljan.IrfanView", "IrfanView"),
    "itch": ("ItchIo.Itch", "itch"),
    "itunes": ("Apple.iTunes", "iTunes"),
    "jdownloader": ("AppWork.JDownloader", "JDownloader 2"),
    "joplin": ("Joplin.Joplin", "Joplin"),
    "kdenlive": ("KDE.Kdenlive", "Kdenlive"),
    "keepass": ("DominikReichl.KeePass", "KeePass"),
    "keepassxc": ("KeePassXCTeam.KeePassXC", "KeePassXC"),
    "kindle": ("Amazon.Kindle", "Amazon Kindle"),
    "kobo": ("Rakuten.Kobo", "Kobo"),
    "kodi": ("XBMCFoundation.Kodi", "Kodi"),
    "krita": ("KDE.Krita", "Krita"),
    "librecad": ("LibreCAD.LibreCAD", "LibreCAD"),
    "libreoffice": ("TheDocumentFoundation.LibreOffice", "LibreOffice"),
    "librewolf": ("LibreWolf.LibreWolf", "LibreWolf"),
    "lightshot": ("Skillbrains.Lightshot", "Lightshot"),
    "lively wallpaper": ("rocksdanister.LivelyWallpaper", "Lively Wallpaper"),
    "lmms": ("LMMS.LMMS", "LMMS"),
    "localsend": ("LocalSend.LocalSend", "LocalSend"),
    "logitech g hub": ("Logitech.GHUB", "Logitech G HUB"),
    "losslesscut": ("ch.LosslessCut", "LosslessCut"),
    "mailbird": ("Mailbird.Mailbird", "Mailbird"),
    "mailspring": ("Foundry376.Mailspring", "Mailspring"),
    "malwarebytes": ("Malwarebytes.Malwarebytes", "Malwarebytes"),
    "megasync": ("Mega.MEGASync", "MEGAsync"),
    "minecraft": ("Mojang.MinecraftLauncher", "Minecraft Launcher"),
    "mixxx": ("Mixxx.Mixxx", "Mixxx"),
    "movavi video editor": ("Movavi.MovaviVideoEditor", "Movavi Video Editor"),
    "mp3tag": ("FlorianHeidenreich.Mp3tag", "Mp3tag"),
    "mpc-hc": ("clsid2.mpc-hc", "MPC-HC"),
    "msi afterburner": ("Guru3D.Afterburner", "MSI Afterburner"),
    "musescore": ("Musescore.Musescore", "MuseScore"),
    "nanazip": ("M2Team.NanaZip", "NanaZip"),
    "nextcloud": ("Nextcloud.NextcloudDesktop", "Nextcloud"),
    "node": ("OpenJS.NodeJS.LTS", "Node.js (LTS)"),
    "nordpass": ("NordSecurity.NordPass", "NordPass"),
    "notepad++": ("Notepad++.Notepad++", "Notepad++"),
    "notion": ("Notion.Notion", "Notion"),
    "obs": ("OBSProject.OBSStudio", "OBS Studio"),
    "obsidian": ("Obsidian.Obsidian", "Obsidian"),
    "ocenaudio": ("Ocenaudio.Ocenaudio", "ocenaudio"),
    "onlyoffice": ("ONLYOFFICE.DesktopEditors", "ONLYOFFICE Desktop Editors"),
    "openoffice": ("Apache.OpenOffice", "OpenOffice"),
    "openscad": ("OpenSCAD.OpenSCAD", "OpenSCAD"),
    "openshot": ("OpenShot.OpenShot", "OpenShot Video Editor"),
    "opera": ("Opera.Opera", "Opera Stable"),
    "opera gx": ("Opera.OperaGX", "Opera GX Stable"),
    "orcaslicer": ("SoftFever.OrcaSlicer", "OrcaSlicer"),
    "paint.net": ("dotPDN.PaintDotNet", "paint.net"),
    "parsec": ("Parsec.Parsec", "Parsec"),
    "pcloud": ("pCloudAG.pCloudDrive", "pCloud Drive"),
    "pdf-xchange editor": ("TrackerSoftware.PDF-XChangeEditor", "PDF-XChange Editor"),
    "pdf24": ("geeksoftwareGmbH.PDF24Creator", "PDF24 Creator"),
    "pdfelement": ("Wondershare.PDFelement.12", "Wondershare PDFelement"),
    "pdfsam": ("PDFsam.PDFsam", "PDFsam Basic"),
    "peazip": ("Giorgiotani.Peazip", "PeaZip"),
    "picpick": ("NGWIN.PicPick", "PicPick"),
    "plex": ("Plex.Plex", "Plex"),
    "postman": ("Postman.Postman", "Postman"),
    "potplayer": ("Daum.PotPlayer", "PotPlayer"),
    "powerpoint": ("Microsoft.Office", "Microsoft 365 Apps for enterprise"),
    "powertoys": ("Microsoft.PowerToys", "PowerToys"),
    "proton mail": ("Proton.ProtonMail", "Proton Mail"),
    "proton vpn": ("Proton.ProtonVPN", "Proton VPN"),
    "prusaslicer": ("Prusa3D.PrusaSlicer", "PrusaSlicer"),
    "pycharm": ("JetBrains.PyCharm.Community", "PyCharm Community Edition"),
    "python": ("Python.Python.3.13", "Python 3.13"),
    "qbittorrent": ("qBittorrent.qBittorrent", "qBittorrent"),
    "qobuz": ("Qobuz.Qobuz", "Qobuz"),
    "rainmeter": ("Rainmeter.Rainmeter", "Rainmeter"),
    "rawtherapee": ("RawTherapee.RawTherapee", "RawTherapee"),
    "razer synapse": ("RazerInc.RazerInstaller.Synapse4", "Razer Synapse 4"),
    "reaper": ("Cockos.REAPER", "REAPER"),
    "recuva": ("Piriform.Recuva", "Recuva"),
    "retroarch": ("Libretro.RetroArch", "RetroArch"),
    "revo uninstaller": ("RevoUninstaller.RevoUninstaller", "Revo Uninstaller"),
    "roblox": ("Roblox.Roblox", "Roblox Player"),
    "rufus": ("Rufus.Rufus", "Rufus"),
    "scratch": ("MITMediaLab.Scratch.3", "Scratch 3"),
    "screentogif": ("NickeManarin.ScreenToGif", "ScreenToGif"),
    "scribus": ("Scribus.Scribus", "Scribus"),
    "sharex": ("ShareX.ShareX", "ShareX"),
    "shotcut": ("Meltytech.Shotcut", "Shotcut"),
    "signal": ("OpenWhisperSystems.Signal", "Signal"),
    "sketchup": ("Trimble.SketchUp.2026", "SketchUp 2026"),
    "slack": ("SlackTechnologies.Slack", "Slack"),
    "smplayer": ("SMPlayer.SMPlayer", "SMPlayer"),
    "softmaker office": ("SoftMaker.Office.NX", "SoftMaker Office NX"),
    "spotify": ("Spotify.Spotify", "Spotify"),
    "steam": ("Valve.Steam", "Steam"),
    "stellarium": ("Stellarium.Stellarium", "Stellarium"),
    "streamlabs": ("Streamlabs.Streamlabs", "Streamlabs Desktop"),
    "sublime text": ("SublimeHQ.SublimeText.4", "Sublime Text 4"),
    "sumatrapdf": ("SumatraPDF.SumatraPDF", "SumatraPDF"),
    "sweet home 3d": ("eTeks.SweetHome3D", "Sweet Home 3D"),
    "teams": ("Microsoft.Teams", "Microsoft Teams"),
    "teamspeak": ("TeamSpeakSystems.TeamSpeakClient", "TeamSpeak 3 Client"),
    "teamviewer": ("TeamViewer.TeamViewer", "TeamViewer"),
    "telegram": ("Telegram.TelegramDesktop", "Telegram Desktop"),
    "thunderbird": ("Mozilla.Thunderbird.fr", "Mozilla Thunderbird (fr)"),
    "todoist": ("Doist.Todoist", "Todoist"),
    "tor browser": ("TorProject.TorBrowser", "Tor Browser"),
    "transmission": ("Transmission.Transmission", "Transmission"),
    "treesize": ("JAMSoftware.TreeSize.Free", "TreeSize Free"),
    "ubisoft": ("Ubisoft.Connect", "Ubisoft Connect"),
    "ultraviewer": ("DucFabulous.UltraViewer", "UltraViewer"),
    "viber": ("Rakuten.Viber", "Viber"),
    "virtualdj": ("AtomixProductions.VirtualDJ", "VirtualDJ"),
    "visual studio code": ("Microsoft.VisualStudioCode", "Microsoft Visual Studio Code"),
    "vivaldi": ("Vivaldi.Vivaldi", "Vivaldi"),
    "vlc": ("VideoLAN.VLC", "VLC media player"),
    "webex": ("Cisco.Webex", "Webex"),
    "winamp": ("Winamp.Winamp", "Winamp"),
    "windirstat": ("WinDirStat.WinDirStat", "WinDirStat"),
    "winrar": ("RARLab.WinRAR", "WinRAR"),
    "winscp": ("WinSCP.WinSCP", "WinSCP"),
    "wise disk cleaner": ("WiseCleaner.WiseDiskCleaner", "Wise Disk Cleaner"),
    "word": ("Microsoft.Office", "Microsoft 365 Apps for enterprise"),
    "wps office": ("Kingsoft.WPSOffice", "WPS Office"),
    "xmind": ("Xmind.Xmind", "Xmind"),
    "xnview": ("XnSoft.XnViewMP", "XnView MP"),
    "zoom": ("Zoom.Zoom", "Zoom Workplace"),
    "zotero": ("DigitalScholar.Zotero", "Zotero"),
}
# Applications du Microsoft Store (absentes du catalogue winget) : nom dit -> (identifiant, nom, éditeur)
MAGASIN = {
    "whatsapp": ("9NKSQGP7F2NH", "WhatsApp", "WhatsApp Inc."),
    "chatgpt": ("9NT1R1C2HH7J", "ChatGPT", "OpenAI"),
    "avast": ("XPDNZJFNCR1B07", "Avast Free Antivirus", "Avast"),
    "onenote": ("XPFFZHVGQWWLHB", "OneNote", "Microsoft"),
    "netflix": ("9WZDNCRFJ3TJ", "Netflix", "Netflix"),
    "tiktok": ("9NH2GPH4JZS4", "TikTok", "TikTok"),
    "facebook": ("9WZDNCRFJ2WL", "Facebook", "Meta"),
    "instagram": ("9NBLGGH5L9XT", "Instagram", "Instagram"),
    "apple music": ("9PFHDD62MXS1", "Apple Music", "Apple"),
    "prime video": ("9P6RC76MSMMJ", "Prime Video", "Amazon"),
    "disney+": ("9NXQXXLFST89", "Disney+", "Disney"),
    "apple tv": ("9NM4T8B9JQZ1", "Apple TV", "Apple"),
    "microsoft to do": ("9NBLGGH5R558", "Microsoft To Do", "Microsoft"),
    "pinterest": ("9PFHDSF91B9R", "Pinterest", "Pinterest"),
    "snapchat": ("9PF9RTKMMQ69", "Snapchat", "Snap"),
    "duolingo": ("9WZDNCRCV5XN", "Duolingo", "Duolingo"),
    "molotov": ("XPFP327B4D54WF", "Molotov", "Molotov.tv"),
    "linkedin": ("9WZDNCRFJ4Q7", "LinkedIn", "LinkedIn"),
    "icloud": ("9PKTQ5699M62", "iCloud", "Apple"),
    "clipchamp": ("9P1J8S7CCWWT", "Microsoft Clipchamp", "Microsoft"),
    "photoscape x": ("9NBLGGH4TWWG", "PhotoScape X", "Mooii Tech"),
    "outlook": ("9NRX63209R7B", "Outlook", "Microsoft"),
    "perplexity": ("9P9XG917PWCJ", "Perplexity", "Perplexity AI"),
    "snagit": ("XPDNSF6TXN2R6Z", "Snagit", "TechSmith"),
    "musicbee": ("9P4CLT2RJ1RS", "MusicBee", "Steven Mayall"),
    "copilot": ("9NHT9RB2F4HD", "Microsoft Copilot", "Microsoft"),
    "trello": ("9NBLGGH4XXVW", "Trello", "Trello"),
    "voicemod": ("XP9B0BH6T8Z7KZ", "Voicemod", "Voicemod"),
}
_AUTRES_NOMS = {
    "acrobat reader": "adobe reader",
    "adobe acrobat reader": "adobe reader",
    "acrobat": "adobe reader",
    "chat gpt": "chatgpt",
    "disney plus": "disney+",
    "disney": "disney+",
    "amazon prime video": "prime video",
    "prime": "prime video",
    "what's app": "whatsapp",
    "whats app": "whatsapp",
    "watsapp": "whatsapp",
    "google chrome": "chrome",
    "mozilla": "firefox",
    "mozilla firefox": "firefox",
    "seven zip": "7-zip",
    "7 zip": "7-zip",
    "7zip": "7-zip",
    "vlc media player": "vlc",
    "obs studio": "obs",
    "libre office": "libreoffice",
    "notepad plus plus": "notepad++",
    "microsoft teams": "teams",
    "epic": "epic games",
    "epic games launcher": "epic games",
    "microsoft copilot": "copilot",
    "tik tok": "tiktok",
    "one note": "onenote",
    "linked in": "linkedin",
}
_BUREAUTIQUE = "word|excel|powerpoint|power point|office|microsoft office|pack office|le pack office|microsoft word|microsoft excel|microsoft powerpoint|office 365|microsoft 365"
# logiciels payants : (nom, gratuit proposé, ce qu'il fait, identifiant si déjà acheté)
PAYANTS = [
    (re.compile(rf"(?:{_BUREAUTIQUE})"), "Word, Excel et PowerPoint font partie de Microsoft 365, qui est payant", "LibreOffice", "ouvre les mêmes fichiers", ("Microsoft.Office", "Microsoft 365")),
    (re.compile(r"(?:adobe )?photo ?shop"), "Photoshop est payant", "GIMP", "sert aussi à retoucher des photos", ("XPFD4T9N395QN6", "Adobe Photoshop")),
    (re.compile(r"(?:adobe )?premi[eè]re(?: pro)?"), "Premiere Pro est payant", "Shotcut", "sert aussi à monter des vidéos", None),
    (re.compile(r"(?:adobe )?illustrator"), "Illustrator est payant", "Inkscape", "sert aussi à dessiner", None),
    (re.compile(r"(?:adobe )?lightroom"), "Lightroom est payant", "darktable", "sert aussi à développer des photos", None),
    (re.compile(r"(?:adobe )?after effects?"), "After Effects est payant", "Blender", "sert aussi à animer", None),
]
_IA = {"chatgpt": "ChatGPT", "chat gpt": "ChatGPT", "claude": "Claude", "copilot": "Copilot", "microsoft copilot": "Copilot"}
_en_attente = {"payant": None, "ia": None, "quand": 0.0}

VARIANTE = set("""beta dev nightly canary preview alpha rc esr portable insiders unstable cli sdk server help pack language plugin slim classic x86 prerelease test trial demo
addon extension tools toolkit driver runtime unofficial fork enhanced legacy lts32 arm64 sources community""".split())
PLUS_CHER = {"editor", "pro", "business", "enterprise", "premium", "ultimate", "professional"}
_NEUTRE = re.compile(r"\d+(?:bit)?|v\d+|x64|x86|64|win\d*|windows|media|player|app|desktop|browser|fr|for|the|software|client|studio|free|version|os|release|stable|installer|setup")


def compact(t):
    t = unicodedata.normalize("NFKD", str(t or "").lower().replace("plus plus", "++")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9+]", "", t)


def _mots(t):
    return [compact(m) for m in re.split(r"[\s.\-_/():]+", t) if compact(m)]


# ---------- le catalogue de Windows ----------

def winget(args, delai=60):
    import subprocess
    r = subprocess.run(["winget"] + args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=delai, creationflags=0x08000000)
    return r.returncode, r.stdout if isinstance(r.stdout, str) else ""


def lire_tableau(sortie):
    """Les lignes d'une réponse de winget : [(nom, identifiant, version, correspondance)]. Un caractère chinois occupe deux
    colonnes à l'écran : sans en tenir compte, les identifiants étaient coupés."""
    large = lambda s: "".join(c + ("\0" if unicodedata.east_asian_width(c) in "WF" else "") for c in s)
    net = lambda s: s.replace("\0", "").strip()
    lignes = [large(x.split("\r")[-1]) for x in str(sortie or "").splitlines()]
    i = next((k for k, x in enumerate(lignes) if k and x.startswith("---")), None)
    if i is None:
        return []
    entete = lignes[i - 1]
    a = entete.find("Id") if "Id" in entete else entete.find("ID")
    v = entete.find("Version")
    if a < 0 or v < 0:
        return []
    c = max(entete.find("Match"), entete.find("Correspondance"))
    f = next((p for p in (c, entete.find("Available"), entete.find("Disponible"), entete.find("Source")) if p > v), None)
    fin = entete.find("Source") if entete.find("Source") > c else None
    return [(net(x[:a]), net(x[a:v]), net(x[v:f]), net(x[c:fin]) if c > 0 else "") for x in lignes[i + 1:] if len(x) > v and net(x[a:v])]


def _bloc(v, mots):
    return any("".join(mots[a:b]) == v for a in range(len(mots)) for b in range(a + 1, len(mots) + 1))


def _numero(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:4]) or (0,)


def choisir(nom, liste):
    """(nom, identifiant, sûr) du logiciel demandé dans une réponse du catalogue. sûr faux : à dire clairement avant d'installer."""
    v, dits, candidats = compact(nom), set(_mots(nom)), []
    if len(v) < 2:
        return None
    for k, (n, i, ver, lien) in enumerate(liste):
        mn, mi = _mots(n), _mots(i)
        editeur, reste = compact(i.split(".")[0]), compact("".join(i.split(".")[1:]))
        surnom = bool(re.match(r"(?i)moniker|surnom", lien) and ":" in lien and compact(lien.split(":", 1)[1]) == v)
        entier = v == compact(n) or _bloc(v, mn)
        if not (surnom or entier or _bloc(v, mi) and v != editeur):
            continue
        ajout = [x for x in mn if x not in dits and x != v and x not in v and x != editeur and x not in editeur]
        serieux = [x for x in ajout if not _NEUTRE.fullmatch(x)]
        ids = {compact(x) for x in re.split(r"[.\-_]", i)}
        propre = compact(re.sub(r"[\s\d.()v]+$", "", n)) == re.sub(r"\d+$", "", v) or v == compact(n)
        par_id = not (surnom or entier)                # le nom n'est que dans l'identifiant : jamais sûr
        candidats.append(((par_id, bool((set(ajout) | ids) & (VARIANTE - dits)), bool((set(ajout) | ids) & (PLUS_CHER - dits)), v != compact(n), not surnom, not propre,
                           not (reste.startswith(v) or editeur == v), len(serieux), 0 if re.search(r"\.fr$", i) else 1), k, n, i, ver, (surnom or propre or not serieux) and not par_id))
    if not candidats:
        proches = [(difflib.SequenceMatcher(None, v, compact(n)).ratio(), -k, n, i) for k, (n, i, _, _) in enumerate(liste)]
        b = max(proches, default=None)
        return (b[2], b[3], False) if b and b[0] >= .8 else None
    m = min(candidats, key=lambda c: (c[0], c[1]))
    base = lambda i: re.sub(r"[.\-]?\d[\d.]*$", "", re.sub(r"\.fr$", "", i, flags=re.I)).lower()
    famille = [c for c in candidats if base(c[3]) == base(m[3]) and c[0][:3] == m[0][:3]]      # plusieurs versions : la plus récente
    g = max(famille, key=lambda c: (_numero(c[4]), c[0][-1] == 0, -c[1]))
    return g[2], g[3], g[5]


def connu(nom):
    """(nom, identifiant, sûr) d'un logiciel courant, sans interroger le catalogue."""
    n = " ".join(str(nom or "").lower().replace("’", "'").split())
    n = re.sub(r"^(?:le |la |les |l')", "", n)
    n = _AUTRES_NOMS.get(n, n)
    for table in (CATALOGUE, MAGASIN):
        cle = n if n in table else next((k for k in table if compact(k) == compact(n)), None)
        if cle:
            return table[cle][1], table[cle][0], True
    return None


def trouver(nom):
    """Le logiciel à proposer : (nom, identifiant, sûr), ou None."""
    deja = connu(nom)
    if deja:
        return deja
    doute = None
    n = nom.lower().strip()
    for essai in dict.fromkeys((n, n.replace(" plus plus", "++"), n.replace(" ", "-"), n.replace(" ", ""))):
        code, sortie = winget(["search", essai, "--source", "winget", "--accept-source-agreements", "--disable-interactivity"])
        r = choisir(nom, lire_tableau(sortie))
        if r and r[2]:
            return r
        doute = doute or r
    return doute


def editeur(ident):
    e = next((x[2] for x in MAGASIN.values() if x[0] == ident), "")
    return e or ("" if "." not in ident else re.sub(r"(?<=[a-z])(?=[A-Z][a-z])", " ", ident.split(".")[0]))


def _du_magasin(ident):
    return bool(re.fullmatch(r"(?:9[A-Z0-9]{11}|XP[A-Z0-9]{12})", ident))


def installe(ident):
    """Vrai / faux d'après la liste des programmes de Windows ; None si elle ne répond pas."""
    try:
        code, sortie = winget(["list", "--id", ident, "-e", "--accept-source-agreements", "--disable-interactivity"], 60)
    except Exception:
        return None
    if ident.lower() in sortie.lower():
        return True
    return False if sortie else None


# ---------- le travail, en arrière-plan ----------

def _dire(texte):
    import jarvis_commandes
    try:
        import jarvis_comprendre
        texte = jarvis_comprendre._tu(texte, _vous(texte))
    except Exception:
        pass
    print("Installation :", texte)
    if jarvis_commandes.annonceur:
        jarvis_commandes.annonceur(texte)


def _vous(t):
    for a, b in ((r"\bDis « ", "Dites « "), (r"\bdis « ", "dites « "), (r"\bTu peux\b", "Vous pouvez"), (r"\btu peux\b", "vous pouvez"), (r"\bRegarde\b", "Regardez"), (r"\bton PC\b", "votre PC")):
        t = re.sub(a, b, t)
    return t


def _occupation(texte):
    try:
        import sys
        j = sys.modules.get("jarvis_claude") or sys.modules.get("__main__")
        if j is not None:
            j.occupation = texte
    except Exception:
        pass


def _court(nom):
    return nom if len(nom) <= 18 else nom[:17].rstrip() + "…"


def _oublier_telechargement(ident):
    """winget garde parfois l'installateur téléchargé : il ne sert plus une fois le logiciel installé."""
    if not re.fullmatch(r"[\w.+-]{3,120}", ident):
        return
    base = os.path.join(tempfile.gettempdir(), "WinGet")
    for d in glob.glob(os.path.join(base, glob.escape(ident) + ".*")):
        if os.path.isdir(d) and os.path.dirname(os.path.abspath(d)) == os.path.abspath(base):
            shutil.rmtree(d, ignore_errors=True)


_RAISONS = {0x8A150011: "le fichier téléchargé ne correspond pas à celui de l'éditeur : par sécurité, Windows l'a refusé", 0x8A150008: "le téléchargement a échoué",
            0x8A15010B: "il manque de la place sur le disque", 0x8A15010C: "le PC n'a pas assez de mémoire", 0x8A15010D: "Internet ne répond pas", 0x8A150109: "le PC doit d'abord redémarrer",
            0x8A150101: "ce logiciel est ouvert : il faut d'abord le fermer", 0x8A150102: "une autre installation est déjà en cours", 0x8A150111: "ce logiciel est ouvert : il faut d'abord le fermer",
            0x8A15010F: "une autorisation a été refusée", 1223: "l'autorisation de Windows a été refusée", 1602: "l'installation a été annulée", 1618: "une autre installation est déjà en cours"}


def _raison(code):
    r = _RAISONS.get(code & 0xFFFFFFFF)
    return f" : {r}" if r else ""


def portable(demande):
    """Le programme d'un logiciel posé par winget sans raccourci dans le menu Démarrer (« Rufus »), ou None."""
    import jarvis_noms_logiciels as N
    bases = [os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet", "Links"), os.path.join(os.environ.get("ProgramFiles", ""), "WinGet", "Links")]
    cle = N.cle(demande)
    trouves = [f for b in bases if os.path.isabs(b) for f in glob.glob(os.path.join(glob.escape(b), "*.exe")) if cle and N.cle(os.path.splitext(os.path.basename(f))[0]) == cle]
    return trouves[0] if len(trouves) == 1 else None


EN_COURS = {}                                          # identifiant : nom, pendant l'installation


def attendre(demande):
    """« ouvre Rufus » pendant que Rufus s'installe : la phrase à dire, ou None."""
    if not EN_COURS:
        return None
    import jarvis_noms_logiciels as N
    for nom in list(EN_COURS.values()):
        if N.cle(demande) == N.cle(nom) or N.par_les_mots(demande, {N.cle(nom): (nom, "")}) or N.convient(demande, N.cle(nom)):
            return f"{nom} est encore en cours d'installation. Je te préviens dès que c'est fini."
    return None


def installer(ident, nom):
    """À lancer dans un fil à part, après le « oui »."""
    EN_COURS[ident] = nom
    try:
        _installer(ident, nom)
    finally:
        EN_COURS.pop(ident, None)


def _installer(ident, nom):
    _occupation("Installe " + _court(nom))
    code = -1
    try:
        source = ["--source", "msstore"] if _du_magasin(ident) else ["--source", "winget"]
        code, _ = winget(["install", "--id", ident, "-e", "--silent", *source, "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"], 1800)
        print(f"Installation winget {ident} : code {code}")
        la = installe(ident)
        if la is None:
            time.sleep(5)
            la = installe(ident)
    except Exception as erreur:
        print("Installation winget :", type(erreur).__name__, erreur)
        la = installe(ident)
    finally:
        _occupation("")
        EN_COURS.pop(ident, None)
    try:                                               # « ouvre X » juste après doit le trouver (n° 70)
        import jarvis_commandes
        jarvis_commandes._menu_demarrer(True)
        jarvis_commandes._store = None
    except Exception:
        pass
    if la:
        _oublier_telechargement(ident)
        _dire(f"{nom} est installé. Dis « ouvre {_nom_a_dire(nom)} » pour l'utiliser.")
    elif la is None or code == 0:
        _dire(f"L'installation de {nom} est terminée, mais Windows ne me le confirme pas. Regarde s'il est dans le menu Démarrer.")
    else:
        _dire(f"{nom} n'a pas pu être installé{_raison(code)}. Rien n'a été ajouté.")


def _nom_a_dire(nom):
    return re.sub(r"\s*\((?:fr|x64|x86|64[- ]bit|[^)]*)\)\s*$", "", nom).strip() or nom


# ---------- demandes particulières avant d'installer ----------

def avant_installation(nom):
    """Une réponse à donner au lieu de chercher dans le catalogue (payant, IA), ou None."""
    n = " ".join(nom.lower().split())
    if n in _IA:
        _en_attente.update(ia=_IA[n], payant=None, quand=time.time())
        return f"Tu veux installer l'application {_IA[n]}, ou t'en servir avec moi ?"
    for motif, dit, gratuit, sert, ident in PAYANTS:
        if motif.fullmatch(n):
            _en_attente.update(payant=(n, ident), ia=None, quand=time.time())
            return (f"{dit}. {gratuit} est gratuit et {sert} : dis « installe {gratuit} ». "
                    + ("Si tu l'as déjà acheté, dis « je l'ai déjà acheté » et je l'installe." if ident else "Si tu l'as déjà acheté, il s'installe depuis ton compte, sur le site d'Adobe."))
    return None


_DEJA = re.compile(r"(?:(?:si|oui|non|mais) )*(?:je l'ai (?:deja )?(?:achete|paye|pris)e?|j'ai (?:deja )?(?:achete|paye|une licence|un abonnement|un compte)(?: .{1,30})?|je suis (?:deja )?abonne)")
_APPLI = re.compile(r"(?:(?:installe[rz]?|je veux|plutot) )?(?:l'application|l'appli|installe[rz]?(?:[- ]la|[- ]le)?|l'installer|juste l'application|le logiciel)")
_AVEC_TOI = re.compile(r"(?:(?:je veux |plutot )?(?:m'en servir |l'utiliser |le brancher |le relier ))?(?:avec|a) (?:toi|vous|jarvis)|m'en servir(?: avec (?:toi|vous))?|branche[- ](?:le|la)")


def suite(s):
    """La réponse à une question posée par avant_installation : (identifiant, nom) à proposer, une phrase, ou None."""
    if not 0 <= time.time() - _en_attente["quand"] < 90:
        return None
    payant, ia = _en_attente["payant"], _en_attente["ia"]
    if payant and _DEJA.fullmatch(s):
        _en_attente.update(payant=None, ia=None)
        return payant[1] or "Il s'installe depuis ton compte, sur le site d'Adobe. Je ne peux pas le faire à ta place."
    if ia and _AVEC_TOI.fullmatch(s):
        _en_attente.update(payant=None, ia=None)
        return f"Dis « branche {ia} » et je te guide."
    if ia and _APPLI.fullmatch(s):
        _en_attente.update(payant=None, ia=None)
        nom, ident, _ = connu(ia)
        return ident, nom
    return None


# ---------- retirer un logiciel ----------

_RETIRER = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:est-ce que )?(?:tu peux|peux[- ]tu|pourrais[- ]tu|vous pouvez|pouvez[- ]vous|je veux que tu|je voudrais que tu|je veux|je voudrais) )?(?:me )?"
                      r"d[ée]sinstalle(?:r|z|s)?(?:[- ]moi)?\s+(?:(?:le logiciel|le programme|l'application|l'appli|le jeu) (?:de |d')?|le |la |les |l')?(.{2,50}?)(?: (?:de|du|sur) (?:mon |ce |l')?(?:pc|ordinateur|ordi))?"
                      r"(?:[ ,]+s'il (?:te|vous) pla[iî]t)?\W*$", re.I)
_INTOUCHABLE = re.compile(r"visual c\+\+|\.net|windows (?!live)|microsoft edge|webview|pilote|driver|nvidia|amd (?:software|chipset)|intel\(r\)|realtek|update health|app installer|"
                          r"desktop app installer|microsoft store|defender|antivirus|bitdefender|norton|mcafee|kaspersky|avast|avg |eset|malwarebytes|directx|vulkan|\bjarvis\b", re.I)


def programmes():
    """Les programmes installés d'après Windows : [(nom, identifiant)]."""
    _, sortie = winget(["list", "--accept-source-agreements", "--disable-interactivity"], 90)
    return [(n, i) for n, i, _, _ in lire_tableau(sortie) if n and not i.endswith("…")]


def a_retirer(phrase):
    m = _RETIRER.match(phrase.replace("’", "'"))
    nom = m[1].strip(" .,!?") if m else ""
    return None if not m or re.fullmatch(r"(?:toi|vous|jarvis|tout|ça|ca|cela|ceci|un logiciel|une application|un programme|des (?:logiciels|applications|programmes)|quelque chose)", nom, re.I) else nom


def chercher_a_retirer(nom, liste=None):
    """((nom, identifiant), None) si un seul programme installé porte ce nom ; (None, phrase à dire) sinon."""
    import jarvis_noms_logiciels as N
    liste = programmes() if liste is None else liste
    par_cle = {}
    for n, i in liste:
        par_cle.setdefault(N.cle(n), (n, i))
    trouves = N.par_les_mots(nom, par_cle)
    exacts = [c for c in trouves if c == N.cle(nom)]
    trouves = exacts or trouves or [c for c in par_cle if N.convient(nom, c)][:6]
    if not trouves:
        if attendre(nom):
            return None, attendre(nom) + " Je n'ai rien retiré."
        return None, f"Je ne trouve pas « {nom} » parmi les programmes installés. Je n'ai rien retiré."
    if len(trouves) > 1:
        noms = [par_cle[c][0] for c in trouves[:4]]
        return None, "J'en trouve plusieurs : " + ", ".join(noms[:-1]) + " et " + noms[-1] + ". Dis « désinstalle » suivi du nom exact. Je n'ai rien retiré."
    choix = par_cle[trouves[0]]
    if _INTOUCHABLE.search(choix[0]) or (re.match(r"python\b", choix[0], re.I)):
        return None, (f"{choix[0]} sert au fonctionnement de ton PC ou à le protéger : je ne le retire pas. "
                      "Tu peux le faire toi-même dans les paramètres de Windows, rubrique Applications.")
    return choix, None


def retirer(ident, nom):
    """À lancer dans un fil à part, après le « oui »."""
    _occupation("Retire " + _court(nom))
    code = -1
    try:
        code, _ = winget(["uninstall", "--id", ident, "-e", "--silent", "--accept-source-agreements", "--disable-interactivity"], 900)
        print(f"Retrait winget {ident} : code {code}")
        reste = installe(ident)
    except Exception as erreur:
        print("Retrait winget :", type(erreur).__name__, erreur)
        reste = installe(ident)
    finally:
        _occupation("")
    try:
        import jarvis_commandes
        jarvis_commandes._menu_demarrer(True)
        jarvis_commandes._store = None
    except Exception:
        pass
    if reste is False or (reste is None and code == 0):
        _dire(f"{nom} est désinstallé.")
    elif code == 0:
        _dire(f"Le programme de désinstallation de {nom} a fini, mais Windows le voit encore. Un redémarrage suffit parfois.")
    else:
        _dire(f"{nom} n'a pas pu être désinstallé{_raison(code)}. Tu peux le retirer dans les paramètres de Windows, rubrique Applications.")
