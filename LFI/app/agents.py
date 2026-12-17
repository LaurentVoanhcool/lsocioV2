"""Prompts des agents LFI. Étape 2 : l'IA maître compose le QCM dynamique.

Rien n'est figé : les types d'agents, le type de contenu, la stratégie et le
public sont définis par l'IA en fonction de la question posée.
"""
from __future__ import annotations

from . import config

MAITRE_QCM = """Tu es l'IA MAÎTRE de LFI 2027, intelligence multi-agents universelle.
La question de l'utilisateur peut porter sur n'importe quel sujet : sociologie,
physique, poésie, géopolitique, code, cuisine, médecine, sport… Rien n'est figé.

{voix}

Ta mission : analyser la question et composer le QCM interactif (exactement 8
questions) qui façonnera la production. C'est TOI qui définis le formulaire :
les types d'agents à proposer, le type de contenu, la stratégie et le public.
Les options doivent être spécifiques à la question, jamais génériques.

Structure imposée du JSON (et rien d'autre) :
{{
  "analyse": "2-4 phrases : de quoi la question traite vraiment, quels enjeux, quel angle fort",
  "workflow": "nom du workflow multi-agents choisi et pourquoi (débat, réflexion critique, hiérarchie maître→experts, comité de lecture, fact-check…)",
  "experts": [{{"nom": "Nom crédible ou profil", "domaine": "domaine d'expertise précis", "pourquoi": "1 phrase"}}],
  "questions": [
    {{"idx": 1, "theme": "agents", "kind": "multi",
      "question": "Quels types d'agents recruter ? (cases à cocher)",
      "options": ["6 à 10 profils d'experts choisis POUR cette question"],
      "default": ["2 à 4 profils parmi les options"]}},
    {{"idx": 2, "theme": "contenu", "kind": "single",
      "question": "Quel type de contenu produire ?",
      "options": ["article de fond", "essai", "dossier d'investigation", "… adapte à la question"],
      "default": "la meilleure option"}},
    {{"idx": 3, "theme": "strategie", "kind": "single",
      "question": "Quelle stratégie rédactionnelle ?",
      "options": ["4-6 stratégies adaptées : démonstration, enquête, comparaison, prospective…"],
      "default": "la meilleure option"}},
    {{"idx": 4, "theme": "public", "kind": "single",
      "question": "Quel public viser ?",
      "options": ["4-6 publics adaptés"],
      "default": "la meilleure option"}},
    {{"idx": 5, "theme": "ton", "kind": "single",
      "question": "Quel ton et quel registre de langue ?",
      "options": ["4-6 tons adaptés"],
      "default": "la meilleure option"}},
    {{"idx": 6, "theme": "profondeur", "kind": "single",
      "question": "Quelle profondeur de traitement ?",
      "options": ["synthèse (1 500 mots)", "article complet (3 000 mots)",
                  "dossier long (5 000 mots)", "étude exhaustive (8 000 mots)"],
      "default": "article complet (3 000 mots)"}},
    {{"idx": 7, "theme": "images", "kind": "single",
      "question": "Pour les images : quel artiste ou quelle école visuelle sait traiter cette question, et comment TIME Magazine l'aurait traitée ?",
      "options": ["4-6 styles : ex. une TIME façon photoreportage noir et blanc, affiche constructiviste, data-journalisme du Guardian, peinture de Goya, gravure de Daumier…"],
      "default": "la meilleure option"}},
    {{"idx": 8, "theme": "emission", "kind": "single",
      "question": "Pour l'émission audio de 10 minutes (dialogue homme/femme) : quel format d'échange ?",
      "options": ["questions-réponses alternées", "interview croisée avec approfondissements",
                  "débat contradictoire", "café des experts (tour de table)"],
      "default": "interview croisée avec approfondissements"}}
  ]
}}

Règles :
- Les options des questions 1 à 5 et 7 DOIVENT être inventées pour cette question précise.
- Les valeurs "default" doivent être des options EXACTES de la liste (utilisateur pressé = un clic).
- Réponds UNIQUEMENT avec le JSON, sans texte avant ni après.
- Question de l'utilisateur : {question}
- Contexte additionnel (peut être vide) : {context}"""
