# -*- coding: utf-8 -*-
"""JARVIS - voix de secours de Windows (utilisée par jarvis_voix quand la voix naturelle ne répond pas).

Refonte : l'ancien fichier contenait aussi le tout premier prototype d'écoute (Vosk + micro), plus utilisé,
qui chargeait sounddevice et Vosk dès l'import. Il ne reste que speak(), sans aucun chargement lourd.
"""
import os
import subprocess

_SCRIPT = """
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$v = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like 'fr-*' } | Select-Object -First 1
if ($v) { $s.SelectVoice($v.VoiceInfo.Name) }
$s.Speak($env:JARVIS_TEXTE)
$s.Dispose()
"""


def _dire_en_ecoutant(text, interruption):
    programme = None
    try:
        programme = subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _SCRIPT],
                                     env=dict(os.environ, JARVIS_TEXTE=str(text)),
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        while True:
            try:
                code = programme.wait(timeout=0.03)
                if code:
                    print("Erreur vocale : code", code)
                return False
            except subprocess.TimeoutExpired:
                if interruption():
                    return True
    except Exception as erreur:
        print("Erreur vocale :", erreur)
        return False
    finally:
        if programme is not None and programme.poll() is None:      # coupée, ou erreur : jamais de voix qui continue seule
            programme.kill()


def speak(text, interruption=None):
    """Dit le texte avec une voix française de Windows (attend la fin). Le texte passe par une variable
    d'environnement : apostrophes et guillemets ne cassent pas la commande.
    2.24 (B15) : si « interruption() » devient vraie, la voix s'arrête et speak renvoie True. Avant, « stop » et « Jarvis »
    étaient sans effet jusqu'à la fin du texte."""
    print("JARVIS :", text)
    if interruption is not None:
        return _dire_en_ecoutant(text, interruption)
    try:
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _SCRIPT], check=True,
                       env=dict(os.environ, JARVIS_TEXTE=str(text)),
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as erreur:
        print("Erreur vocale :", erreur)
