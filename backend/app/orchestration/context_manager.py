"""
context_manager.py - Investigation context management system.

The InvestigationContextManager maintains the complete state and history of an investigation
as it progresses through various stages. It provides a centralized place to track all data,
metadata, and progress information.
"""

from datetime import datetime
from typing import Dict, Any, List, Optional
import logging
import json

logger = logging.getLogger(__name__)

class InvestigationContextManager:
    """Manage investigation context across all stages."""

    def __init__(self, investigation_id: int):
        """
        Initialize context manager for a specific investigation.

        Args:
            investigation_id: ID of the investigation
        """
        self.investigation_id = investigation_id
        self.context = self._initialize_context()

    def _initialize_context(self) -> Dict[str, Any]:
        """Initialize a new context for the investigation."""
        return {
            'investigation_id': self.investigation_id,
            'subject': '',
            'heading': '',
            'description': '',
            'topics': [],
            'keywords': [],
            'entities': [],
            'platforms': [],
            'sources': [],
            'date_range': (None, None),
            'priority': 1,
            'status': 'draft',
            'stage_history': [],
            'collected_data': {
                'videos': [],
                'statements': [],
                'findings': [],
                'evidence': [],
                'reels': []
            },
            'job_queue': {
                'acquisition': [],
                'transcription': [],
                'extraction': [],
                'reasoning': [],
                'evidence': [],
                'review': [],
                'editorial': [],
                'publishing': []
            },
            'created_at': datetime.utcnow().isoformat(),
            'updated_at': datetime.utcnow().isoformat()
        }

    def update_context(self, stage: str, data: Dict[str, Any]):
        """
        Update the context with stage-specific data.

        Args:
            stage: The stage being updated
            data: Data to merge into the context
        """
        if stage == 'acquisition':
            self.context['collected_data']['videos'].extend(data.get('videos', []))
            self.context['job_queue']['acquisition'].extend(data.get('jobs', []))
        elif stage == 'transcription':
            self.context['collected_data']['statements'].extend(data.get('statements', []))
            self.context['job_queue']['transcription'].extend(data.get('jobs', []))
        elif stage == 'claim_extraction':
            self.context['collected_data']['statements'] = data.get('statements', [])
            self.context['job_queue']['extraction'] = data.get('jobs', [])
        elif stage == 'reasoning':
            self.context['collected_data']['findings'].extend(data.get('findings', []))
            self.context['job_queue']['reasoning'].extend(data.get('jobs', []))
        elif stage == 'evidence_collection':
            self.context['collected_data']['evidence'].extend(data.get('evidence', []))
            self.context['job_queue']['evidence'].extend(data.get('jobs', []))
        elif stage == 'human_review':
            self.context['job_queue']['review'] = data.get('review_queue', [])
        elif stage == 'editorial':
            self.context['collected_data']['editorial_packages'] = data.get('editorial_packages', [])
            self.context['job_queue']['editorial'] = data.get('jobs', [])
        elif stage == 'reel_generation':
            self.context['collected_data']['reels'].extend(data.get('generated_reels', []))
            self.context['job_queue']['reel_generation'].extend(data.get('jobs', []))
        elif stage == 'publishing':
            self.context['collected_data']['publishing_results'] = data.get('publishing_results', [])
            self.context['job_queue']['publishing'].extend(data.get('jobs', []))

        # Record stage completion
        self.context['stage_history'].append({
            'stage': stage,
            'timestamp': datetime.utcnow().isoformat(),
            'data_summary': self._summarize_data(stage, data)
        })

        # Update timestamp
        self.context['updated_at'] = datetime.utcnow().isoformat()

    def _summarize_data(self, stage: str, data: Dict[str, Any]) -> str:
        """Create a summary of the stage data."""
        if stage == 'acquisition':
            return f"{len(data.get('videos', []))} videos acquired"
        elif stage == 'transcription':
            return f"{len(data.get('statements', []))} statements transcribed"
        elif stage == 'claim_extraction':
            return f"{len(data.get('statements', []))} claims extracted"
        elif stage == 'reasoning':
            return f"{len(data.get('findings', []))} findings generated"
        elif stage == 'evidence_collection':
            return f"{len(data.get('evidence', []))} evidence items collected"
        elif stage == 'human_review':
            return f"{len(data.get('review_queue', []))} items for review"
        elif stage == 'editorial':
            return f"{len(data.get('editorial_packages', []))} editorial packages created"
        elif stage == 'reel_generation':
            return f"{len(data.get('generated_reels', []))} reels generated"
        elif stage == 'publishing':
            return f"{len(data.get('publishing_results', []))} reels published"
        return f"Stage {stage} completed"

    def get_context(self) -> Dict[str, Any]:
        """Get the complete context."""
        return self.context

    def get_stage_history(self) -> List[Dict[str, Any]]:
        """Get the complete stage history."""
        return self.context['stage_history']

    def get_collected_data(self, data_type: Optional[str] = None) -> Any:
        """
        Get collected data by type.

        Args:
            data_type: Optional type filter (videos, statements, findings, etc.)

        Returns:
            Data of the specified type, or all collected data if no type specified
        """
        if data_type:
            return self.context['collected_data'].get(data_type, [])
        return self.context['collected_data']

    def get_job_queue(self, stage: Optional[str] = None) -> Any:
        """
        Get job queue by stage.

        Args:
            stage: Optional stage filter

        Returns:
            Job queue for the specified stage, or all job queues if no stage specified
        """
        if stage:
            return self.context['job_queue'].get(stage, [])
        return self.context['job_queue']

    def get_progress_summary(self) -> Dict[str, Any]:
        """Get a summary of investigation progress."""
        return {
            'videos_acquired': len(self.context['collected_data']['videos']),
            'statements_transcribed': len(self.context['collected_data']['statements']),
            'findings_generated': len(self.context['collected_data']['findings']),
            'evidence_collected': len(self.context['collected_data']['evidence']),
            'reels_generated': len(self.context['collected_data']['reels']),
            'stages_completed': len(self.context['stage_history']),
            'created_at': self.context['created_at'],
            'updated_at': self.context['updated_at']
        }

    def to_json(self) -> str:
        """Serialize context to JSON string."""
        return json.dumps(self.context, indent=2, default=str)

    def from_json(self, json_str: str):
        """Deserialize context from JSON string."""
        self.context = json.loads(json_str)