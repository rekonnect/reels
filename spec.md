# Hypocrisy Machine Project Specification

## Overview
A video analysis tool that detects and highlights contradictions in public figures' statements and actions using structured video reels.

## Core Principles
1. **Contradiction Detection**  
   Primary logic to identify inconsistent statements/actions by public figures over time.

2. **Silent Method (Khaby Style)**  
   Visuals, clips, text overlays, and pacing should let the comparison and reality check speak for themselves without narration/voiceover.

3. **Structured Video Format**  
   Reels must follow this sequence:
   - Part 1: Initial statement/action
   - Part 2: Contradictory statement/action
   - Part 3: Silent factual reality check
   - Part 4: Final question slide asking viewers to judge

## Video Processing
- **FFmpeg** for all video editing tasks (trimming, alignment, overlays, MP4 export)
- Precision syncing required to 0.1 second accuracy

## Backend
- Python implementation under `/backend` directory
- Server-side processing and file handling

## Frontend
- Vanilla JavaScript UI under `/frontend` directory
- HTML/CSS/JS only (no external frameworks)

## Testing
- Test-Driven Development (TDD) required
- Automated tests under `/tests` directory before implementation

## Workflow
Must progress in order:
Idea → Specification (`spec.md`) → Architecture Plan → Tasks (`tasks.md`) → Implementation

## Quality Requirements
- Support MP4, MOV, AVI inputs
- Preserve source quality where possible
- Clear English messaging and error handling for timing conflicts

## Governance
This specification governs project workflow and overrides other working notes. Any changes must be documented and approved before implementation.