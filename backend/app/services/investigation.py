"""
investigation.py - Investigation management service.

The InvestigationService provides core functionality for creating, managing,
and advancing investigations through their lifecycle. It serves as the primary
interface for investigation operations.
"""

from datetime import datetime
from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session

from backend.app.models.investigation import Investigation
from backend.app.models import Statement
from backend.app.models.investigation import (
    InvestigationTopic, InvestigationKeyword, RelatedEntity,
    InvestigationPlatform, InvestigationSource, InvestigationFinding
)
from backend.app.orchestration.investigation_orchestrator import InvestigationOrchestrator
from backend.app.orchestration.context_manager import InvestigationContextManager
from backend.app.orchestration.stage_transition import StageTransitionService

class InvestigationService:
    """Core investigation management service."""

    @staticmethod
    def create_investigation(investigation_data: Dict[str, Any], db_session: Session) -> Investigation:
        """
        Create a new investigation.

        Args:
            investigation_data: Dictionary containing investigation parameters
            db_session: SQLAlchemy database session

        Returns:
            Created Investigation object

        Raises:
            ValueError: If required fields are missing
        """
        # Validate required fields
        if not investigation_data.get('subject'):
            raise ValueError("Subject is required")
        if not investigation_data.get('heading'):
            raise ValueError("Heading is required")

        # Create investigation
        investigation = Investigation(
            subject=investigation_data['subject'],
            heading=investigation_data['heading'],
            description=investigation_data.get('description', ''),
            start_date=investigation_data.get('start_date'),
            end_date=investigation_data.get('end_date'),
            status='draft',
            priority=investigation_data.get('priority', 1),
            created_by=investigation_data.get('created_by', 'system'),
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )

        db_session.add(investigation)
        db_session.commit()
        db_session.refresh(investigation)

        # Create orchestrator to initialize context
        orchestrator = InvestigationOrchestrator(investigation.id, db_session)

        # Add topics if provided
        for topic_data in investigation_data.get('topics', []):
            topic = InvestigationTopic(
                investigation_id=investigation.id,
                topic=topic_data['topic'],
                weight=topic_data.get('weight', 1.0)
            )
            db_session.add(topic)

        # Add keywords if provided
        for keyword_data in investigation_data.get('keywords', []):
            keyword = InvestigationKeyword(
                investigation_id=investigation.id,
                keyword=keyword_data['keyword'],
                semantic_variants=keyword_data.get('semantic_variants'),
                is_primary=keyword_data.get('is_primary', False)
            )
            db_session.add(keyword)

        # Add related entities if provided
        for entity_data in investigation_data.get('entities', []):
            entity = RelatedEntity(
                investigation_id=investigation.id,
                entity_name=entity_data['entity_name'],
                entity_type=entity_data.get('entity_type'),
                relationship=entity_data.get('relationship')
            )
            db_session.add(entity)

        # Add platforms if provided
        for platform_data in investigation_data.get('platforms', []):
            platform = InvestigationPlatform(
                investigation_id=investigation.id,
                platform=platform_data['platform'],
                priority=platform_data.get('priority', 1)
            )
            db_session.add(platform)

        # Add sources if provided
        for source_data in investigation_data.get('sources', []):
            source = InvestigationSource(
                investigation_id=investigation.id,
                source_name=source_data['source_name'],
                source_type=source_data.get('source_type'),
                trust_score=source_data.get('trust_score', 0.7),
                is_preferred=source_data.get('is_preferred', False)
            )
            db_session.add(source)

        db_session.commit()

        return investigation

    @staticmethod
    def get_investigation(investigation_id: int, db_session: Session) -> Optional[Investigation]:
        """
        Get an investigation by ID.

        Args:
            investigation_id: ID of the investigation
            db_session: SQLAlchemy database session

        Returns:
            Investigation object or None if not found
        """
        return db_session.query(Investigation).get(investigation_id)

    @staticmethod
    def update_investigation(investigation: Investigation, update_data: Dict[str, Any], db_session: Session) -> Investigation:
        """
        Update an investigation.

        Args:
            investigation: Investigation object to update
            update_data: Dictionary containing fields to update
            db_session: SQLAlchemy database session

        Returns:
            Updated Investigation object
        """
        if 'subject' in update_data:
            investigation.subject = update_data['subject']
        if 'heading' in update_data:
            investigation.heading = update_data['heading']
        if 'description' in update_data:
            investigation.description = update_data['description']
        if 'start_date' in update_data:
            investigation.start_date = update_data['start_date']
        if 'end_date' in update_data:
            investigation.end_date = update_data['end_date']
        if 'priority' in update_data:
            investigation.priority = update_data['priority']
        if 'status' in update_data:
            investigation.status = update_data['status']

        investigation.updated_at = datetime.utcnow()
        db_session.commit()
        db_session.refresh(investigation)

        return investigation

    @staticmethod
    def advance_investigation_stage(investigation_id: int, db_session: Session) -> Investigation:
        """
        Advance an investigation to the next stage.

        Args:
            investigation_id: ID of the investigation
            db_session: SQLAlchemy database session

        Returns:
            Updated Investigation object

        Raises:
            ValueError: If transition is not valid or fails
        """
        investigation = InvestigationService.get_investigation(investigation_id, db_session)
        if not investigation:
            raise ValueError(f"Investigation {investigation_id} not found")

        orchestrator = InvestigationOrchestrator(investigation_id, db_session)

        # Validate transition
        can_transition, message = StageTransitionService.validate_transition(
            orchestrator.get_context(),
            orchestrator.get_current_stage(),
            orchestrator._get_next_stage()
        )

        if not can_transition:
            raise ValueError(f"Cannot transition: {message}")

        # Perform transition
        success = orchestrator.advance_stage()
        if not success:
            raise ValueError("Stage transition failed")

        # Refresh investigation
        db_session.refresh(investigation)
        return investigation

    @staticmethod
    def get_investigation_status(investigation_id: int, db_session: Session) -> Dict[str, Any]:
        """
        Get the status and progress of an investigation.

        Args:
            investigation_id: ID of the investigation
            db_session: SQLAlchemy database session

        Returns:
            Dictionary containing status information
        """
        investigation = InvestigationService.get_investigation(investigation_id, db_session)
        if not investigation:
            raise ValueError(f"Investigation {investigation_id} not found")

        orchestrator = InvestigationOrchestrator(investigation_id, db_session)
        context_manager = InvestigationContextManager(investigation_id)

        return {
            'id': investigation.id,
            'subject': investigation.subject,
            'status': investigation.status,
            'current_stage': orchestrator.get_current_stage(),
            'priority': investigation.priority,
            'created_at': investigation.created_at.isoformat() if investigation.created_at else None,
            'updated_at': investigation.updated_at.isoformat() if investigation.updated_at else None,
            'progress_percentage': StageTransitionService.get_stage_progress(orchestrator.get_current_stage()),
            'progress_summary': context_manager.get_progress_summary(),
            'stage_history': orchestrator.get_context()['stage_history']
        }

    @staticmethod
    def list_investigations(db_session: Session, status: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """
        List investigations with optional filtering.

        Args:
            db_session: SQLAlchemy database session
            status: Optional status filter
            limit: Maximum number of investigations to return

        Returns:
            List of investigation dictionaries
        """
        query = db_session.query(Investigation)

        if status:
            query = query.filter(Investigation.status == status)

        investigations = query.order_by(Investigation.created_at.desc()).limit(limit).all()

        result = []
        for investigation in investigations:
            orchestrator = InvestigationOrchestrator(investigation.id, db_session)
            context_manager = InvestigationContextManager(investigation.id)

            result.append({
                'id': investigation.id,
                'subject': investigation.subject,
                'heading': investigation.heading,
                'status': investigation.status,
                'current_stage': orchestrator.get_current_stage(),
                'priority': investigation.priority,
                'created_at': investigation.created_at.isoformat() if investigation.created_at else None,
                'updated_at': investigation.updated_at.isoformat() if investigation.updated_at else None,
                'progress': StageTransitionService.get_stage_progress(orchestrator.get_current_stage())
            })

        return result

    @staticmethod
    def add_investigation_topic(investigation_id: int, topic_data: Dict[str, Any], db_session: Session) -> InvestigationTopic:
        """
        Add a topic to an investigation.

        Args:
            investigation_id: ID of the investigation
            topic_data: Dictionary containing topic data
            db_session: SQLAlchemy database session

        Returns:
            Created InvestigationTopic object
        """
        investigation = InvestigationService.get_investigation(investigation_id, db_session)
        if not investigation:
            raise ValueError(f"Investigation {investigation_id} not found")

        topic = InvestigationTopic(
            investigation_id=investigation.id,
            topic=topic_data['topic'],
            weight=topic_data.get('weight', 1.0)
        )

        db_session.add(topic)
        db_session.commit()
        db_session.refresh(topic)

        return topic

    @staticmethod
    def add_investigation_keyword(investigation_id: int, keyword_data: Dict[str, Any], db_session: Session) -> InvestigationKeyword:
        """
        Add a keyword to an investigation.

        Args:
            investigation_id: ID of the investigation
            keyword_data: Dictionary containing keyword data
            db_session: SQLAlchemy database session

        Returns:
            Created InvestigationKeyword object
        """
        investigation = InvestigationService.get_investigation(investigation_id, db_session)
        if not investigation:
            raise ValueError(f"Investigation {investigation_id} not found")

        keyword = InvestigationKeyword(
            investigation_id=investigation.id,
            keyword=keyword_data['keyword'],
            semantic_variants=keyword_data.get('semantic_variants'),
            is_primary=keyword_data.get('is_primary', False)
        )

        db_session.add(keyword)
        db_session.commit()
        db_session.refresh(keyword)

        return keyword

    @staticmethod
    def add_related_entity(investigation_id: int, entity_data: Dict[str, Any], db_session: Session) -> RelatedEntity:
        """
        Add a related entity to an investigation.

        Args:
            investigation_id: ID of the investigation
            entity_data: Dictionary containing entity data
            db_session: SQLAlchemy database session

        Returns:
            Created RelatedEntity object
        """
        investigation = InvestigationService.get_investigation(investigation_id, db_session)
        if not investigation:
            raise ValueError(f"Investigation {investigation_id} not found")

        entity = RelatedEntity(
            investigation_id=investigation.id,
            entity_name=entity_data['entity_name'],
            entity_type=entity_data.get('entity_type'),
            relationship=entity_data.get('relationship')
        )

        db_session.add(entity)
        db_session.commit()
        db_session.refresh(entity)

        return entity

    @staticmethod
    def add_investigation_platform(investigation_id: int, platform_data: Dict[str, Any], db_session: Session) -> InvestigationPlatform:
        """
        Add a platform to an investigation.

        Args:
            investigation_id: ID of the investigation
            platform_data: Dictionary containing platform data
            db_session: SQLAlchemy database session

        Returns:
            Created InvestigationPlatform object
        """
        investigation = InvestigationService.get_investigation(investigation_id, db_session)
        if not investigation:
            raise ValueError(f"Investigation {investigation_id} not found")

        platform = InvestigationPlatform(
            investigation_id=investigation.id,
            platform=platform_data['platform'],
            priority=platform_data.get('priority', 1)
        )

        db_session.add(platform)
        db_session.commit()
        db_session.refresh(platform)

        return platform

    @staticmethod
    def add_investigation_source(investigation_id: int, source_data: Dict[str, Any], db_session: Session) -> InvestigationSource:
        """
        Add a source to an investigation.

        Args:
            investigation_id: ID of the investigation
            source_data: Dictionary containing source data
            db_session: SQLAlchemy database session

        Returns:
            Created InvestigationSource object
        """
        investigation = InvestigationService.get_investigation(investigation_id, db_session)
        if not investigation:
            raise ValueError(f"Investigation {investigation_id} not found")

        source = InvestigationSource(
            investigation_id=investigation.id,
            source_name=source_data['source_name'],
            source_type=source_data.get('source_type'),
            trust_score=source_data.get('trust_score', 0.7),
            is_preferred=source_data.get('is_preferred', False)
        )

        db_session.add(source)
        db_session.commit()
        db_session.refresh(source)

        return source