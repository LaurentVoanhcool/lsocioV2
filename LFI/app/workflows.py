"""Bibliothèque de workflows multi-agents.

Chaque entrée est une procédure complète que l'IA maître peut choisir —
elle juge lequel convient en fonction de la question, des réponses au QCM
et du résultat voulu. La liste est volontairement riche : débat, réflexion,
hiérarchie, relais, comité, fact-check, cascade socratique…
"""
from __future__ import annotations

WORKFLOWS: dict[str, dict] = {
    "hiérarchie maître→experts": {
        "inspiration": "MetaGPT",
        "description": "L'IA maître alloue un angle unique à chaque expert, "
                       "rédige une bible de style, puis chaque expert écrit sa "
                       "partie avant assemblage final.",
        "étapes": ["bible de style + allocation des angles", "rédaction par expert",
                   "assemblage", "lecture finale du maître"],
    },
    "débat contradictoire": {
        "inspiration": "débat multi-personnages",
        "description": "Deux camps d'experts s'affrontent (thèse / antithèse), "
                       "un jury d'experts neutres synthétise la synthèse finale.",
        "étapes": ["thèse", "antithèse", "deux rounds de répliques",
                   "synthèse du jury"],
    },
    "réflexion critique": {
        "inspiration": "Reflexion / self-refine",
        "description": "Un projet de texte est écrit, puis critiqué par un "
                       "agent critique sur une grille, puis réécrit avec les "
                       "critiques injectées, jusqu'au seuil de qualité.",
        "étapes": ["brouillon", "critique sur grille", "réécriture",
                   "validation"],
    },
    "chaîne d'experts en relais": {
        "inspiration": "pipeline séquentiel",
        "description": "Chaque expert écrit un chapitre qui s'appuie sur le "
                       "précédent (résumé roulant transmis), progression "
                       "garantie sans doublon.",
        "étapes": ["plan séquencé", "chapitre n avec résumé du n-1",
                   "fil narratif vérifié", "épilogue de l'éditeur"],
    },
    "comité de lecture": {
        "inspiration": "G-Eval / relecture académique",
        "description": "Textes évalués sur une grille à 5 critères (factuel, "
                       "non-redondance, style, progression, orthographe "
                       "française) ; refus → raison injectée en réécriture.",
        "étapes": ["rédaction", "notation sur grille", "réécriture dirigée",
                   "drapeaux pour revue humaine"],
    },
    "rédaction collective à message pool": {
        "inspiration": "CrewAI",
        "description": "Tous les experts partagent un vivier commun "
                       "d'arguments, exemples, stats, références et métaphores ; "
                       "budget d'anti-répétition par famille.",
        "étapes": ["constitution du vivier", "allocation sans doublon",
                   "rédaction parallèle", "audit du vivier"],
    },
    "fact-check approfondi": {
        "inspiration": "FActScore",
        "description": "Extraction des affirmations vérifiables, vérification "
                       "par lots contre les sources leechées, corrections "
                       "obligatoires avant publication.",
        "étapes": ["extraction des claims", "vérification par lots",
                   "corrections", "annexe des sources"],
    },
    "cascade socratique": {
        "inspiration": "maïeutique",
        "description": "Une cascade de questions toujours plus profondes : définition, "
                       "mécanisme, objection, conséquence, transgression — pour "
                       "les questions philosophiques ou conceptuelles.",
        "étapes": ["définition", "mécanismes", "objections fortes",
                   "conséquences", "ouverture"],
    },
    "dual article + émission": {
        "inspiration": "production à double sortie",
        "description": "Le même vivier nourrit deux sorties : l'article complet "
                       "ET le scénario de l'émission audio dialogue homme/femme "
                       "de 10 minutes, cohérents entre eux.",
        "étapes": ["vivier commun", "article", "scénario d'émission minuté",
                   "contrôle de cohérence des deux sorties"],
    },
}

WORKFLOWS_PROMPT = "\n".join(
    f"- {name} ({d['inspiration']}) : {d['description']} Étapes : {' → '.join(d['étapes'])}"
    for name, d in WORKFLOWS.items())
