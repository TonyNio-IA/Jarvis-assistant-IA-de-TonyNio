# -*- coding: utf-8 -*-
"""
JARVIS 2.20 - demandes ratées vues dans les rapports des utilisateurs le 22/12/2026 (12 demandes ratées, 16 pistes).
Tout se fait ici par réécriture, AVANT les commandes : la phrase mal dite ou mal entendue est ramenée à une phrase que
Jarvis comprend déjà. Rien n'est envoyé, rien n'est exécuté ici.

  volume      « manque le volume » (« monte » mal entendu)              -> « monte le volume »
  réglages    « ouvre les paramètres de mon ordi » ouvrait les réglages de Jarvis au lieu de ceux de Windows
                                                                         -> « … de mon ordinateur »
  fermer      « ferme complètement Discord », « ferme Discord tout de suite », « ferme dicord »
                                                                         -> « ferme discord »
  silence     « ferme ta gueule », « ta gueule », « ferme-la », « la ferme » -> « tais-toi » (sans leçon de morale)
  assistants  « tu es connecté à Groq ? », « es-tu connecté à Claude » ouvraient les réglages au lieu de répondre
                                                                         -> « est-ce que groq est connecté »
"""
import re

_DEBUT = r"^(\W*(?:jarvis\W+)?)"
_FERMER = r"(?:ferme|fermer|fermes|fermez|quitte|quitter|quittes|quittez)"
_ADVERBES = (r"(?:compl[eèé]tement|enti[eè]rement|totalement|carr[eé]ment|vraiment|d[eé]finitivement|"
             r"imm[eé]diatement|directement|vite|rapidement)")
_FIN_POLIE = (r"(?:tout de suite|maintenant|imm[eé]diatement|de suite|s'il (?:te|vous) pla[iî]t|stp|svp|merci|"
              r"compl[eèé]tement|enti[eè]rement|totalement|d[eé]finitivement|pour de bon|une bonne fois)")
_IA = r"(claude|groq|gemini|mistral|chat ?gpt|chatgpt|deepseek|ollama)"

_VOLUME = re.compile(_DEBUT + r"(?:manque|manques|mante|mantes|menthe|monde|montent|monter)\s+(?:un peu\s+)?(?:le\s+)?(son|volume)\b",
                     re.I)
_ORDI = re.compile(r"\b((?:param[eè]tres?|r[eé]glages?)\s+(?:de\s+|du\s+|sur\s+)(?:mon\s+|ton\s+|l'|le\s+|cet\s+|ce\s+)?)ordi\b", re.I)
_FAUTES_DISCORD = re.compile(r"\b(?:dicord|discrod|disocrd|disscord|dixcord|diskord|discort|discored)\b", re.I)
_DISCORDE = re.compile(r"\b((?:ouvre|ouvrir|lance|lancer|ferme|fermer|quitte|quitter|sur|dans)\s+(?:le\s+|l'application\s+)?)discorde\b",
                       re.I)
_FERMER_ADVERBE = re.compile(_DEBUT + "(" + _FERMER + r"(?:[- ]moi)?\s+)(?:" + _ADVERBES + r"\s+)+", re.I)
_FERMER_FIN = re.compile(r"(?:\W+" + _FIN_POLIE + r")+\W*$", re.I)
_EST_FERMER = re.compile(_DEBUT + _FERMER + r"\b", re.I)
_SILENCE = re.compile(_DEBUT + r"(?:(?:ferme|fermes|fermez)[- ](?:ta|votre)[- ](?:grande[- ])?(?:gueule|bouche)|tais ta gueule|"
                      r"ta gueule|(?:ferme|fermes|fermez)[- ]la|la ferme|boucle[- ]la)(?:\W+jarvis)?\W*$", re.I)
_CONNECTE = re.compile(_DEBUT + r"(?:est[- ]ce que\s+)?(?:tu\s+es|t'es|tu\s+est|tu\s+ai|es[- ]tu|est[- ]tu)(?:\s+bien|\s+toujours|\s+encore)?\s+"
                       r"(?:conn[eé]ct\w*|branch\w*|reli\w*)\s+(?:à|a|au|avec|sur)\s+" + _IA + r"\W*$", re.I)


def normaliser(t):
    """La phrase, corrigée si elle correspond à une demande ratée connue ; sinon inchangée."""
    if not isinstance(t, str) or not t.strip() or len(t) > 200:
        return t
    s = t.replace("’", "'")
    m = _SILENCE.match(s)
    if m:
        return m.group(1) + "tais-toi"
    m = _CONNECTE.match(s)
    if m:
        return m.group(1) + "est-ce que " + m.group(2).lower() + " est connecté"
    s2 = _VOLUME.sub(lambda m: m.group(1) + "monte le " + m.group(2).lower(), s)
    s2 = _ORDI.sub(lambda m: m.group(1) + "ordinateur", s2)
    s2 = _FAUTES_DISCORD.sub("discord", s2)
    s2 = _DISCORDE.sub(lambda m: m.group(1) + "discord", s2)
    if _EST_FERMER.match(s2):
        court = _FERMER_ADVERBE.sub(lambda m: m.group(1) + m.group(2), s2)
        court = _FERMER_FIN.sub("", court)
        if len(court.split()) >= 2 and not _EST_FERMER.fullmatch(court.strip()):   # il doit rester quelque chose à fermer
            s2 = court
    return s2 if s2 != s else t
