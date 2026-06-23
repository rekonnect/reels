# Reels Plan

## Purpose
Create a simple step-by-step workflow for the reels project. The goal is to turn a topic, name, or entity into a structured reel plan with research, comparison, and final presentation.

## Technical Approach
The project will be organized as a small modular workflow. Each stage should be easy to understand and update separately.

## Main Stages

### 1. Input Stage
The user enters a topic, name, or entity.

### 2. Research Stage
The project gathers and organizes public notes, positions, claims, and contradictions.

### 3. Comparison Stage
The project compares the researched claims and positions against available context.

### 4. Reel Structure Stage (The Three-Part Flow)
The project compiles the researched material into **one single reel** divided into three distinct, high-contrast presentation chapters:
- **Part 1: The Original Claim:** Presenting the target's initial position, quote, or media clip clearly.
- **Part 2: The Contradiction / Misleading Reveal (Mehdi Hasan / Bwala Style):** A rapid, sharp, evidence-heavy confrontation with intense pacing and direct cross-examination of facts to expose the flip-flop.
- **Part 3: The Reality Check (Khaby Lame Style):** A total shift in tone to a quiet, minimal, silent presentation format. No voiceover, no preaching—just a deadpan display of the physical reality or data.

### 5. Output Stage
The project saves a structured reel plan in the project folder.

## File Expectations
The project should keep its working files inside the current repo.
It should remain modular, readable, and easy to extend later.
It should not overwrite files without warning.

## Implementation Notes
- Keep the workflow simple.
- Use plain language.
- Make each stage clear.
- Preserve the idea that all three parts belong to one reel.
- Keep the system suitable for future automation.

## Success Criteria
The plan is successful when the project can:
- accept an input,
- organize research notes,
- compare claims and positions,
- and output one structured reel workflow.

## Tasks Stage
To implement the 5 main stages of the Reels project, development will be broken down into the following independent, step-by-step tasks:

### Task 1: Project Scaffolding
- Initialize a clean, local Python virtual environment (`.venv`) to isolate dependencies.
- Create empty module entrypoints inside the project root: `src/input.py`, `src/research.py`, `src/compare.py`, and `src/structure.py`.

### Task 2: Input Payload Engine
- Implement `src/input.py` to capture a raw string input (topic, name, or entity).
- Sanitize the text input and save it into a localized tracking file: `.specify/memory/current_target.json`.

### Task 3: Research Ingestion Module
- Implement `src/research.py` using a local Ollama connection to aggregate public notes, timelines, and explicit public statements.
- Format the aggregated data chronologically and output it to `src/data/research_notes.md`.

### Task 4: Contradiction Analytics Engine
- Implement `src/compare.py` to read `research_notes.md` and parse contrasting arguments or timeline shifts.
- Isolate explicit points of friction and save them into a structured data layout.

### Task 5: Multi-Style Script Compilation Engine
- Implement `src/structure.py` to translate the parsed contradictions into your explicit 3-part layout:
  - Part 1: The Original Position/Claim.
  - Part 2: The Mehdi Hasan / Bwala Confrontation Style (sharp, fast pacing, evidence-heavy receipts).
  - Part 3: The Khaby Lame Style Reality Check (quiet, minimal, deadpan silent observation frame).
- Output a completed script sheet to `final_reel_blueprint.md`.
