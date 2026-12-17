# LFI 2027 — Intelligence multi-agents universelle

App locale (FastAPI + SQLite) du repo VOANH 2027. **LFI est universelle : la
question posée — n'importe quel sujet — définit tout** l'IA maître, les agents
experts recrutés, le workflow, le style, les images et l'émission.

Lancer : double-cliquer **`lfi.bat`** (installe venv + dépendances + **Piper
TTS avec les deux voix françaises** + serveur sur http://127.0.0.1:8602, puis
ouvre le navigateur). Page Admin clés API : coller les clés Agnes AI — une par
ligne, RPM individuel avec **pause automatique** quand le quota d'une clé est
atteint (la requête patiente, elle n'échoue jamais).

## Ce que produit LFI (tout en bulk, sans freinage)

```
question → IA maître → QCM interactif (8 questions, option « tout par défaut »)
        → recrutement des experts + choix du workflow multi-agents
        → leecher de sources libres (DuckDuckGo, arXiv, PubMed, Wikipédia, Crossref)
        → rédaction expert par expert (angles uniques, registre à 5 familles,
          fil narratif anti-répétition, retrieve-before-write)
        → assemblage éditeur en chef → comité de lecture (note /10)
        → IMAGES IA SUPER TIME MAGAZINE (l'IA choisit « comment TIME aurait
          traité la question » + « quel artiste sait la traiter »)
        → ANIMATION SVG (la réponse de l'IA en diaporama, 14-20 scènes ~10 min)
        → ÉMISSION AUDIO 10 minutes (dialogue LÉO/MANON en français,
          TTS local Piper, synchronisé au diaporama)
```

Trois sorties garanties non vides : **l'article complet** (page
`/run/<id>/article`), **l'animation** (player `/run/<id>/animation`), et
**l'émission sonorisée**. Chaque étape a un fallback local : partie en échec →
fallback par expert, images en échec → couverture SVG flat design, scénario en
échec → montage local, TTS absent → animation muette utilisable.

Ligne éditoriale : humanité, pacifisme, internationalisme, pro-BRICS,
anti-impérialisme, pro-LFI et Mélenchon 2027, pour Julian Assange — voix
fusionnée de Steiner, Marx, Céline (sans vulgarité ni populisme), Rimbaud,
Einstein, Nietzsche, Goethe, Freud, Dostoïevski.

## Bibliothèque de workflows (choisis par l'IA selon la question)

Hiérarchie maître→experts (MetaGPT), débat contradictoire, réflexion critique
(Reflexion), chaîne en relais, comité de lecture (G-Eval), rédaction collective
à message pool (CrewAI), fact-check approfondi (FActScore), cascade
socratique, dual article + émission — combinaisons possibles.

## Pages

- `/` — formulaire universel : grande fenêtre de contexte (question 8 000 +
  contexte 200 000 caractères), loader, historique.
- `/keys` — admin clés multi-key : collage d'un lot, RPM par clé, état
  active / en pause (RPM) / inactive, stats.
- `/run/<id>` — loader du QCM, QCM interactif composé par l'IA, équipe
  recrutée, plan de production, article, journal des agents.
- `/run/<id>/article` — article mis en page + galerie IA SUPER TIME MAGAZINE
  + sources cliquables.
- `/run/<id>/animation` — player : diaporama SVG 1600×900 (hero, chiffre,
  dialogue LÉO/MANON, citation, image, fin), avance auto, play/pause, voix
  synchronisée, barre de progression.

## Architecture (`app/`)

| Module | Rôle |
|---|---|
| `config.py` | constantes, voix éditoriale, endpoints Agnes |
| `db.py` | SQLite (runs, qcm/answers, experts, sections, sources, images, events) |
| `dispatcher.py` | pool multi-clés : RPM glissant, pause, circuit breaker, bascule |
| `agents.py` | prompts : IA maître (QCM, recrutement), experts, éditeur, comité, DA, scénariste |
| `workflows.py` | bibliothèque des 9 procédures multi-agents |
| `sources.py` | leecher libre + retrieve-before-write |
| `writer.py` | production de l'article + garanties non-vide |
| `images.py` | direction artistique TIME + génération + couverture SVG de secours |
| `animation.py` | scénario du diaporama (~600 s) + fallback |
| `tts.py` | Piper local, voix fr_FR, WAV par scène |
| `md.py` | rendu Markdown sans dépendance |

Port : 8602. Données dans `data/`, médias dans `media/`, voix dans
`tts/voices/` (tout ignoré par git).

## Statut du projet

1. ✅ Squelette + design flat SVG LFI + dispatcher multi-clés + grande fenêtre de contexte
2. ✅ QCM dynamique défini par l'IA (8 questions, « tout remplir par défaut »)
3. ✅ Bibliothèque de workflows + recrutement des experts
4. ✅ Article complet (comité de lecture, garantie non-vide)
5. ✅ Images IA SUPER TIME MAGAZINE (+ couverture SVG de secours)
6. ✅ Animation SVG (player, ~10 min)
7. ✅ Émission audio (Piper local fr_FR, sync voix/diaporama)
8. ✅ Tests de bout en bout (flux réel simulé : question → émission prête)

Reste à faire côté machine locale : premier lancement de `lfi.bat` avec tes
vraies clés Agnes AI (le premier run complet teste toute la chaîne en réel).
