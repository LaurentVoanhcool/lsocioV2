# LFI 2027 — Intelligence multi-agents universelle

App locale (FastAPI + SQLite) du repo VOANH 2027. **LFI n'est plus une app de
sociologie : elle est universelle.** La question posée définit tout — l'IA
maître, les agents experts recrutés, le style, les images et l'émission.

Lancer : double-cliquer `lfi.bat` (installe venv + dépendances + serveur sur
http://127.0.0.1:8602, page Admin clés API pour coller les clés Agnes AI —
une par ligne, RPM individuel avec pause automatique quand le quota est atteint).

## Ce que produit LFI

1. **Un article complet** — écrit par des vrais experts du domaine de la question,
   comité de lecture, fact-check optionnel, anti-doublon.
2. **Une animation SVG** — la réponse de l'IA en diaporama animé (moteur inspiré
   de svg-chat) ; pour les images, l'IA se demande « comment Time aurait traité
   la question, quel artiste sait la traiter », puis génère l'IA SUPER TIME
   MAGAZINE dans le style de cet artiste avec les codes Time.
3. **Une émission audio de 10 minutes** — dialogue homme/femme en français au
   format Google NotebookLM (questions, réponses, approfondissements), voix TTS
   locale installée par le `.bat`.

Ligne éditoriale : humanité, pacifisme, internationalisme, pro-BRICS,
anti-impérialisme, pro-LFI et Mélenchon 2027, pour Julian Assange — voix
fusionnée de Steiner, Marx, Céline (sans vulgarité), Rimbaud, Einstein,
Nietzsche, Goethe, Freud, Dostoïevski.

## Étapes du projet

1. ✅ **Squelette `LFI/`** — FastAPI, SQLite, design flat SVG aux couleurs LFI
   (rouge #E4032E, bleu nuit #12233D, jaune #FFCC00), grande fenêtre de
   contexte dans le formulaire, loader de préparation du QCM, admin clés
   multi-key avec état pause/RPM par clé, dispatcher multi-clés repris de
   SOCIOV1.
2. QCM dynamique défini par l'IA (8 questions, agents en cases à cocher,
   type de contenu, stratégie, public, option « tout remplir par défaut »).
3. Recrutement des experts + bibliothèque de workflows multi-agents.
4. Article complet (sortie 1) avec garantie non-vide.
5. Images « IA SUPER TIME MAGAZINE ».
6. Animation SVG (sortie 2).
7. Émission audio 10 min, TTS local Piper voix fr_FR installé par `lfi.bat`.
8. Livraison, tests de bout en bout, pull request.
