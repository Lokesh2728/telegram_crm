"""Repository for MetaPlaygroundSnapshot database operations."""

from datetime import datetime
from typing import Optional
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.meta_playground_snapshot import MetaPlaygroundSnapshot


class PlaygroundRepository:
    """Handles persistence and filtered pagination for saved playground snapshots."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_snapshot(self, snapshot: MetaPlaygroundSnapshot) -> MetaPlaygroundSnapshot:
        """Persist a new saved playground calculation snapshot."""
        self.session.add(snapshot)
        await self.session.flush()
        await self.session.refresh(snapshot)
        return snapshot

    async def get_by_id(self, snapshot_id: int) -> Optional[MetaPlaygroundSnapshot]:
        """Fetch a single saved snapshot by ID."""
        stmt = select(MetaPlaygroundSnapshot).where(MetaPlaygroundSnapshot.id == snapshot_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def list_snapshots(
        self,
        search: Optional[str] = None,
        campaign_id: Optional[str] = None,
        channel_id: Optional[int] = None,
        start_utc: Optional[datetime] = None,
        end_utc: Optional[datetime] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[list[MetaPlaygroundSnapshot], int]:
        """Return paginated saved snapshots filtered by search, campaign, channel, and created_at range."""
        stmt = select(MetaPlaygroundSnapshot)
        count_stmt = select(func.count(MetaPlaygroundSnapshot.id))

        filters = []
        if campaign_id:
            filters.append(MetaPlaygroundSnapshot.campaign_id == campaign_id)
        if channel_id is not None:
            filters.append(MetaPlaygroundSnapshot.channel_id == channel_id)
        if start_utc is not None:
            filters.append(MetaPlaygroundSnapshot.created_at >= start_utc)
        if end_utc is not None:
            filters.append(MetaPlaygroundSnapshot.created_at <= end_utc)
        if search and search.strip():
            term = f"%{search.strip()}%"
            filters.append(
                or_(
                    MetaPlaygroundSnapshot.title.ilike(term),
                    MetaPlaygroundSnapshot.campaign_name.ilike(term),
                    MetaPlaygroundSnapshot.campaign_id.ilike(term),
                    MetaPlaygroundSnapshot.channel_title.ilike(term),
                    MetaPlaygroundSnapshot.notes.ilike(term),
                )
            )

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total_res = await self.session.execute(count_stmt)
        total = int(total_res.scalar() or 0)

        stmt = stmt.order_by(MetaPlaygroundSnapshot.created_at.desc(), MetaPlaygroundSnapshot.id.desc())
        stmt = stmt.offset(skip).limit(limit)
        items_res = await self.session.execute(stmt)
        return list(items_res.scalars().all()), total

    async def delete_snapshot(self, snapshot_id: int) -> bool:
        """Delete a saved snapshot by ID. Returns False if not found."""
        snapshot = await self.get_by_id(snapshot_id)
        if not snapshot:
            return False
        await self.session.delete(snapshot)
        await self.session.flush()
        return True
