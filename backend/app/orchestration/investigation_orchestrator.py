"""
investigation_orchestrator.py - Root coordinator for investigation lifecycle.

The InvestigationOrchestrator is the central orchestrator that coordinates all existing
modules through the investigation lifecycle. It does not implement business logic itself,
but rather coordinates the existing modules (Acquisition, Transcription, Claim Extraction,
etc.) as stages in the investigation process.

This implementation follows the architectural principle of "orchestration, not reimplementation"
- all existing functionality is preserved and reused.
"""

from datetime import datetime
from typing import Optional, Dict, Any, List
import logging
from sqlalchemy.orm import Session

from backend.app.models import Investigation, Statement
from backend.app.models.investigation import (
    InvestigationTopic, InvestigationKeyword, RelatedEntity,
    InvestigationPlatform, InvestigationSource, InvestigationFinding
)
from backend.app.orchestration.context_manager import InvestigationContextManager
from backend.app.orchestration.stage_transition import StageTransitionService

logger = logging.getLogger(__name__)

class InvestigationOrchestrator:
    """Root coordinator for investigation lifecycle."""

    def __init__(self, investigation_id: int, db_session: Session):
        """
        Initialize the orchestrator for a specific investigation.

        Args:
            investigation_id: ID of the investigation to orchestrate
            db_session: SQLAlchemy database session
        """
        self.investigation_id = investigation_id
        self.db_session = db_session
        self.investigation = self._load_investigation()
        self.current_stage = self._determine_current_stage()
        self.context_manager = InvestigationContextManager(investigation_id)
        self.context = self.context_manager.get_context()

    def _load_investigation(self) -> Investigation:
        """Load investigation from database."""
        investigation = self.db_session.query(Investigation).get(self.investigation_id)
        if not investigation:
            raise ValueError(f"Investigation {self.investigation_id} not found")
        return investigation

    def _determine_current_stage(self) -> str:
        """Determine current stage based on investigation status."""
        status_map = {
            'draft': 'acquisition',
            'active': 'transcription',
            'monitoring': 'claim_extraction',
            'analysis': 'reasoning',
            'review': 'human_review',
            'approved': 'editorial',
            'published': 'complete'
        }
        return status_map.get(self.investigation.status, 'draft')

    def get_current_stage(self) -> str:
        """Get the current stage of the investigation."""
        return self.current_stage

    def get_context(self) -> Dict[str, Any]:
        """Get the complete investigation context."""
        return self.context

    def advance_stage(self) -> bool:
        """Advance investigation to next stage with validation."""
        stage_order = [
            'acquisition', 'transcription', 'claim_extraction',
            'reasoning', 'evidence_collection', 'human_review',
            'editorial', 'reel_generation', 'publishing'
        ]

        try:
            current_index = stage_order.index(self.current_stage)
            next_stage = stage_order[current_index + 1]
            return self._transition_to_stage(next_stage)
        except (ValueError, IndexError):
            logger.error(f"Cannot advance from stage: {self.current_stage}")
            return False

    def _transition_to_stage(self, target_stage: str) -> bool:
        """Execute stage transition with validation."""
        # Validate transition requirements
        can_transition, message = StageTransitionService.validate_transition(
            self.context,
            self.current_stage,
            target_stage
        )

        if not can_transition:
            logger.error(f"Transition validation failed: {message}")
            return False

        # Execute stage-specific logic
        transition_map = {
            'acquisition': self._start_acquisition,
            'transcription': self._start_transcription,
            'claim_extraction': self._start_claim_extraction,
            'reasoning': self._start_reasoning,
            'evidence_collection': self._start_evidence_collection,
            'human_review': self._start_human_review,
            'editorial': self._start_editorial,
            'reel_generation': self._start_reel_generation,
            'publishing': self._start_publishing
        }

        if target_stage not in transition_map:
            logger.error(f"Invalid target stage: {target_stage}")
            return False

        try:
            # Execute the stage transition
            transition_map[target_stage]()
            self.current_stage = target_stage
            self._update_investigation_status()
            self._record_stage_completion(target_stage)
            return True
        except Exception as e:
            logger.error(f"Stage transition failed: {e}")
            self.db_session.rollback()
            return False

    def _update_investigation_status(self):
        """Update investigation status based on current stage."""
        status_map = {
            'acquisition': 'active',
            'transcription': 'active',
            'claim_extraction': 'monitoring',
            'reasoning': 'analysis',
            'evidence_collection': 'analysis',
            'human_review': 'review',
            'editorial': 'approved',
            'reel_generation': 'approved',
            'publishing': 'published'
        }

        self.investigation.status = status_map.get(self.current_stage, 'draft')
        self.investigation.updated_at = datetime.utcnow()
        self.db_session.commit()

    def _record_stage_completion(self, stage: str):
        """Record stage completion in context."""
        self.context_manager.update_context(stage, {
            'completed_at': datetime.utcnow().isoformat(),
            'status': 'completed'
        })

    # =========================================================================
    # STAGE-SPECIFIC ORCHESTRATION METHODS
    # =========================================================================

    def _start_acquisition(self):
        """Orchestrate acquisition stage using existing acquisition module."""
        from backend.app.acquisition import AcquisitionService

        logger.info(f"Starting acquisition stage for investigation {self.investigation_id}")

        # Generate search queries from investigation parameters
        queries = self._generate_search_queries()

        # Dispatch to configured platforms
        for platform in self.context['platforms']:
            try:
                AcquisitionService.dispatch_platform_search(
                    investigation_id=self.investigation_id,
                    platform=platform,
                    queries=queries,
                    date_range=self.context['date_range']
                )
                logger.info(f"Dispatched search for {platform} with {len(queries)} queries")
            except Exception as e:
                logger.error(f"Failed to dispatch {platform} search: {e}")
                continue

        # Update context with acquisition jobs
        self.context_manager.update_context('acquisition', {
            'videos': [],
            'jobs': [f"Searching {platform}" for platform in self.context['platforms']]
        })

    def _generate_search_queries(self) -> List[str]:
        """Generate search queries from investigation topics and keywords."""
        queries = []

        # Combine subject with each topic
        for topic in self.context['topics']:
            queries.append(f"{self.context['subject']} {topic}")

        # Combine subject with each keyword
        for keyword in self.context['keywords']:
            queries.append(f"{self.context['subject']} {keyword}")

        # Add direct subject search
        queries.append(self.context['subject'])

        # Add subject with year ranges if available
        if self.context['date_range'][0] or self.context['date_range'][1]:
            start_year = self.context['date_range'][0].year if self.context['date_range'][0] else ""
            end_year = self.context['date_range'][1].year if self.context['date_range'][1] else ""
            if start_year and end_year:
                queries.append(f"{self.context['subject']} {start_year} {end_year}")
            elif start_year:
                queries.append(f"{self.context['subject']} {start_year}")
            elif end_year:
                queries.append(f"{self.context['subject']} {end_year}")

        return queries

    def _start_transcription(self):
        """Orchestrate transcription stage using existing transcription module."""
        from backend.app.transcription import TranscriptionService

        logger.info(f"Starting transcription stage for investigation {self.investigation_id}")

        # Get acquired videos ready for transcription
        # In production, this would query the videos acquired in acquisition stage
        # For now, we'll use a placeholder approach

        # Update context
        self.context_manager.update_context('transcription', {
            'statements': [],
            'jobs': ["Transcribing acquired videos"]
        })

        logger.info("Transcription stage initiated")

    def _start_claim_extraction(self):
        """Orchestrate claim extraction stage using existing claim extraction module."""
        from backend.app.claim_extraction import ClaimExtractionService

        logger.info(f"Starting claim extraction stage for investigation {self.investigation_id}")

        # Get transcribed statements
        # In production, this would get statements from transcription stage
        statements = self.db_session.query(Statement).filter(
            Statement.investigation_id == self.investigation_id
        ).all()

        # Process each statement
        for statement in statements:
            try:
                ClaimExtractionService.process_statement(self.db_session, statement)
                logger.info(f"Processed statement {statement.id}")
            except Exception as e:
                logger.error(f"Failed to process statement {statement.id}: {e}")
                continue

        # Update context
        self.context_manager.update_context('claim_extraction', {
            'extracted_claims': len(statements)
        })

        logger.info(f"Extracted claims from {len(statements)} statements")

    def _start_reasoning(self):
        """Orchestrate reasoning stage using existing detection modules."""
        from backend.app.detection.rule_based import detect_contradictions

        logger.info(f"Starting reasoning stage for investigation {self.investigation_id}")

        # Get all statements for this investigation
        statements = self.db_session.query(Statement).filter(
            Statement.investigation_id == self.investigation_id
        ).all()

        # Find contradictions among statements
        findings = []
        for i in range(len(statements)):
            for j in range(i + 1, len(statements)):
                stmt_a = statements[i]
                stmt_b = statements[j]

                # Use existing contradiction detection
                result = detect_contradictions(text_a=stmt_a.text, text_b=stmt_b.text)

                if result['contradiction']:
                    # Create finding using the proper method to ensure evidence integrity
                    try:
                        finding = InvestigationFinding.create_with_evidence(
                            db_session=self.db_session,
                            investigation_id=self.investigation_id,
                            stmt_a=stmt_a,
                            stmt_b=stmt_b,
                            finding_data={
                                'finding_type': result['type'] or 'Contradiction',
                                'confidence': result['confidence'],
                                'explanation': f"Contradiction detected between statements: {stmt_a.text[:50]}... vs {stmt_b.text[:50]}...",
                                'status': 'pending',
                                'llm_reasoning': result.get('explanation', ''),
                                'editorial_summary': ''
                            }
                        )
                        findings.append(finding)
                        logger.info(f"Created finding with evidence references for statements {stmt_a.id} and {stmt_b.id}")
                    except ValueError as e:
                        logger.warning(f"Skipping duplicate finding: {e}")
                        continue

        self.db_session.commit()

        # Update context
        self.context_manager.update_context('reasoning', {
            'findings': findings
        })

        logger.info(f"Generated {len(findings)} findings from reasoning analysis")

    def _start_evidence_collection(self):
        """Orchestrate evidence collection stage."""
        logger.info(f"Starting evidence collection stage for investigation {self.investigation_id}")

        # Placeholder for evidence collection
        # In production, this would gather supporting evidence for each finding

        # Update context
        self.context_manager.update_context('evidence_collection', {
            'evidence_items': []
        })

        logger.info("Evidence collection stage initiated")

    def _start_human_review(self):
        """Orchestrate human review stage."""
        logger.info(f"Starting human review stage for investigation {self.investigation_id}")

        # Placeholder for human review workflow
        # In production, this would prepare findings for editorial review

        # Update context
        self.context_manager.update_context('human_review', {
            'review_queue': ["Findings ready for review"]
        })

        logger.info("Human review stage initiated")

    def _start_editorial(self):
        """Orchestrate editorial stage."""
        logger.info(f"Starting editorial stage for investigation {self.investigation_id}")

        # Placeholder for editorial workflow
        # In production, this would generate editorial packages from approved findings

        # Update context
        self.context_manager.update_context('editorial', {
            'editorial_packages': ["Package generated from approved findings"]
        })

        logger.info("Editorial stage initiated")

    def _start_reel_generation(self):
        """Orchestrate reel generation stage."""
        from backend.app.reel.four_part_builder import build_four_part_reel
        from backend.app.models.investigation import InvestigationFinding

        logger.info(f"Starting reel generation stage for investigation {self.investigation_id}")

        # Only use approved findings for reel generation
        approved_findings = self.db_session.query(InvestigationFinding).filter(
            InvestigationFinding.investigation_id == self.investigation_id,
            InvestigationFinding.status == "approved"
        ).all()

        if not approved_findings:
            logger.info("No approved findings available for reel generation")
            self.context_manager.update_context('reel_generation', {
                'generated_reels': [],
                'status': 'no_approved_findings'
            })
            return

        # Generate reels from approved findings
        generated_reels = []
        for finding in approved_findings:
            try:
                # In production, this would call the reel builder with the finding
                # For now, we'll simulate reel generation
                reel_data = {
                    'finding_id': finding.id,
                    'investigation_id': self.investigation_id,
                    'confidence': finding.confidence,
                    'summary': finding.explanation or "Approved finding reel"
                }
                generated_reels.append(reel_data)

                # Update finding with reel reference
                finding.reel_id = len(generated_reels)  # Simulated reel ID
                self.db_session.commit()

                logger.info(f"Generated reel from approved finding {finding.id}")

            except Exception as e:
                logger.error(f"Failed to generate reel from finding {finding.id}: {e}")
                continue

        # Update context
        self.context_manager.update_context('reel_generation', {
            'generated_reels': generated_reels,
            'reels_generated': len(generated_reels),
            'status': 'completed'
        })

        # Update investigation counters
        self.investigation.reels_generated += len(generated_reels)
        self.investigation.updated_at = datetime.utcnow()
        self.db_session.commit()

        logger.info(f"Reel generation stage initiated - {len(generated_reels)} reels from {len(approved_findings)} approved findings")

    def _start_publishing(self):
        """Orchestrate publishing stage."""
        logger.info(f"Starting publishing stage for investigation {self.investigation_id}")

        # Placeholder for publishing workflow
        # In production, this would publish approved reels to configured platforms

        # Update context
        self.context_manager.update_context('publishing', {
            'publishing_results': ["Reels published to configured platforms"]
        })

        logger.info("Publishing stage initiated")

    def regenerate_findings(self):
        """
        Regenerate findings for this investigation.
        This is called when findings are rejected and need to be recreated.
        """
        logger.info(f"Regenerating findings for investigation {self.investigation_id}")

        # First, delete all existing findings for this investigation
        existing_findings = self.db_session.query(InvestigationFinding).filter(
            InvestigationFinding.investigation_id == self.investigation_id
        ).all()

        for finding in existing_findings:
            self.db_session.delete(finding)

        self.db_session.commit()
        logger.info(f"Deleted {len(existing_findings)} existing findings")

        # Now regenerate findings using the reasoning stage logic
        return self._start_reasoning()
