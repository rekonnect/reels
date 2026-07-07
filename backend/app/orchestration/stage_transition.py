from typing import Optional
"""
stage_transition.py - Investigation stage transition validation and management.

The StageTransitionService handles validation and management of transitions between
investigation stages, ensuring that all requirements are met before allowing
an investigation to advance to the next stage.
"""

from typing import Tuple, Dict, Any
import logging

logger = logging.getLogger(__name__)

class StageTransitionService:
    """Handle transitions between investigation stages."""

    @staticmethod
    def can_transition(current_stage: str, target_stage: str) -> bool:
        """
        Check if transition to target stage is valid.

        Args:
            current_stage: Current stage of the investigation
            target_stage: Target stage for transition

        Returns:
            True if transition is valid, False otherwise
        """
        # Define valid stage transitions
        valid_transitions = {
            'draft': ['acquisition'],
            'acquisition': ['transcription'],
            'transcription': ['claim_extraction'],
            'claim_extraction': ['reasoning'],
            'reasoning': ['evidence_collection'],
            'evidence_collection': ['human_review'],
            'human_review': ['editorial'],
            'editorial': ['reel_generation'],
            'reel_generation': ['publishing'],
            'publishing': []  # No transitions from publishing (terminal stage)
        }

        return target_stage in valid_transitions.get(current_stage, [])

    @staticmethod
    def get_transition_requirements(current_stage: str, target_stage: str) -> Dict[str, Any]:
        """
        Get requirements for a stage transition.

        Args:
            current_stage: Current stage of the investigation
            target_stage: Target stage for transition

        Returns:
            Dictionary of requirements for the transition
        """
        # Define requirements for each target stage
        requirements = {
            'acquisition': {
                'min_videos': 0,  # Can start with no videos
                'required_fields': ['subject', 'topics', 'platforms'],
                'description': 'Requires subject, topics, and platforms configured'
            },
            'transcription': {
                'min_videos': 1,  # Need at least one video to transcribe
                'required_fields': ['acquisition_jobs'],
                'description': 'Requires at least one acquired video'
            },
            'claim_extraction': {
                'min_statements': 1,  # Need at least one statement to extract from
                'required_fields': ['transcription_jobs'],
                'description': 'Requires at least one transcribed statement'
            },
            'reasoning': {
                'min_statements': 3,  # Need multiple statements for comparison
                'required_fields': ['extracted_claims'],
                'description': 'Requires at least 3 extracted statements for analysis'
            },
            'evidence_collection': {
                'min_findings': 1,  # Need at least one finding to collect evidence for
                'required_fields': ['generated_findings'],
                'description': 'Requires at least one generated finding'
            },
            'human_review': {
                'min_findings': 1,  # Need findings to review
                'required_fields': ['collected_evidence'],
                'description': 'Requires findings with collected evidence'
            },
            'editorial': {
                'min_approved_findings': 1,  # Need approved findings
                'required_fields': ['review_results'],
                'description': 'Requires at least one approved finding'
            },
            'reel_generation': {
                'min_editorial_packages': 1,  # Need editorial packages
                'required_fields': ['editorial_packages'],
                'description': 'Requires at least one editorial package'
            },
            'publishing': {
                'min_approved_reels': 1,  # Need approved reels
                'required_fields': ['generated_reels'],
                'description': 'Requires at least one approved reel'
            }
        }

        return requirements.get(target_stage, {})

    @staticmethod
    def validate_transition(context: Dict[str, Any], current_stage: str, target_stage: str) -> Tuple[bool, str]:
        """
        Validate that transition requirements are met.

        Args:
            context: Current investigation context
            current_stage: Current stage of the investigation
            target_stage: Target stage for transition

        Returns:
            Tuple of (validation_result, message)
        """
        # First check if the transition is structurally valid
        if not StageTransitionService.can_transition(current_stage, target_stage):
            return False, f"Invalid transition: {current_stage} -> {target_stage}"

        # Get requirements for the target stage
        requirements = StageTransitionService.get_transition_requirements(current_stage, target_stage)

        if not requirements:
            return False, f"No requirements defined for transition to {target_stage}"

        # Check field requirements
        for field in requirements.get('required_fields', []):
            if field not in context or not context[field]:
                return False, f"Missing required field: {field}"

        # Check minimum data requirements
        collected_data = context.get('collected_data', {})

        if target_stage == 'transcription':
            videos = collected_data.get('videos', [])
            if len(videos) < requirements.get('min_videos', 0):
                return False, f"Need at least {requirements['min_videos']} videos for transcription"

        elif target_stage == 'claim_extraction':
            statements = collected_data.get('statements', [])
            if len(statements) < requirements.get('min_statements', 0):
                return False, f"Need at least {requirements['min_statements']} statements for extraction"

        elif target_stage == 'reasoning':
            statements = collected_data.get('statements', [])
            if len(statements) < requirements.get('min_statements', 0):
                return False, f"Need at least {requirements['min_statements']} statements for reasoning"

        elif target_stage == 'evidence_collection':
            findings = collected_data.get('findings', [])
            if len(findings) < requirements.get('min_findings', 0):
                return False, f"Need at least {requirements['min_findings']} findings for evidence collection"

        elif target_stage == 'human_review':
            findings = collected_data.get('findings', [])
            if len(findings) < requirements.get('min_findings', 0):
                return False, f"Need at least {requirements['min_findings']} findings for review"

        elif target_stage == 'editorial':
            editorial_packages = collected_data.get('editorial_packages', [])
            if len(editorial_packages) < requirements.get('min_editorial_packages', 0):
                return False, f"Need at least {requirements['min_editorial_packages']} editorial packages"

        elif target_stage == 'reel_generation':
            generated_reels = collected_data.get('reels', [])
            if len(generated_reels) < requirements.get('min_approved_reels', 0):
                return False, f"Need at least {requirements['min_approved_reels']} approved reels"

        elif target_stage == 'publishing':
            publishing_results = collected_data.get('publishing_results', [])
            if len(publishing_results) < requirements.get('min_approved_reels', 0):
                return False, f"Need at least {requirements['min_approved_reels']} approved reels for publishing"

        return True, "All requirements met"

    @staticmethod
    def get_next_stage(current_stage: str) -> Optional[str]:
        """
        Get the next valid stage after the current stage.

        Args:
            current_stage: Current stage of the investigation

        Returns:
            Next stage name, or None if current stage is terminal
        """
        stage_order = [
            'draft', 'acquisition', 'transcription', 'claim_extraction',
            'reasoning', 'evidence_collection', 'human_review',
            'editorial', 'reel_generation', 'publishing'
        ]

        try:
            current_index = stage_order.index(current_stage)
            if current_index + 1 < len(stage_order):
                return stage_order[current_index + 1]
            return None
        except ValueError:
            return None

    @staticmethod
    def get_stage_progress(current_stage: str) -> int:
        """
        Calculate progress percentage based on current stage.

        Args:
            current_stage: Current stage of the investigation

        Returns:
            Progress percentage (0-100)
        """
        stage_order = [
            'draft', 'acquisition', 'transcription', 'claim_extraction',
            'reasoning', 'evidence_collection', 'human_review',
            'editorial', 'reel_generation', 'publishing'
        ]

        try:
            current_index = stage_order.index(current_stage)
            return int((current_index + 1) / len(stage_order) * 100)
        except ValueError:
            return 0