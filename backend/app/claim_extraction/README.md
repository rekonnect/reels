# Claim & Position Extraction – Phase 3 Design

Phase 3 transforms raw `Statement` rows (produced in Phase 2) into structured
`Position` objects that capture the political meaning of a statement.  The
pipeline will:

1. Load statements from the database.
2. Filter out non‑claim text (greetings, questions, etc.).
3. Extract fields such as speaker, entity, topic, policy, stance, certainty,
   timeframe, and confidence.
4. Persist the result in the new `positions` table.

The current scaffold provides the ORM model (`models.py`), a FastAPI router
(`api.py` – placeholder), and a relationship from `Statement` to `Position`.
Implementation details (NLP extraction, async processing) will be added in
later sprints.
