"""Ghost cluster resolution service.

Clears is_ghost when all tickets in a connected cluster reach INSPECTED or RESOLVED.
"""

import uuid
from collections import deque

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.ticket import Ticket, TicketStatus


async def resolve_ghost_cluster_if_complete(
    session: AsyncSession,
    ticket: Ticket,
    org_id: uuid.UUID,
) -> int:
    """Check if the ghost cluster containing this ticket is fully resolved.

    Uses BFS over ghost_related_ids to discover the full connected cluster,
    then clears is_ghost on all members if every ticket is INSPECTED or RESOLVED.

    Returns the number of tickets that had is_ghost flipped to False.
    """
    if not ticket.is_ghost:
        return 0

    # Load all ghost tickets for this org to build the adjacency graph
    ghost_query = select(Ticket).where(
        Ticket.org_id == org_id,
        Ticket.is_ghost == True,  # noqa: E712
    )
    result = await session.execute(ghost_query)
    ghost_tickets = {str(t.id): t for t in result.scalars().all()}

    if str(ticket.id) not in ghost_tickets:
        return 0

    # Build adjacency graph from ghost_related_ids
    adjacency: dict[str, set[str]] = {}
    for tid, t in ghost_tickets.items():
        if tid not in adjacency:
            adjacency[tid] = set()
        related_data = t.ghost_related_ids or {}
        related = related_data.get("related", []) if isinstance(related_data, dict) else related_data
        for rid in related:
            rid_str = str(rid)
            adjacency[tid].add(rid_str)
            if rid_str not in adjacency:
                adjacency[rid_str] = set()
            adjacency[rid_str].add(tid)

    # BFS from the current ticket to find connected cluster
    cluster: set[str] = set()
    queue = deque([str(ticket.id)])

    while queue:
        current = queue.popleft()
        if current in cluster:
            continue
        cluster.add(current)
        for neighbor in adjacency.get(current, set()):
            if neighbor not in cluster:
                queue.append(neighbor)

    if len(cluster) < 2:
        return 0

    # Check if ALL cluster members are INSPECTED or RESOLVED
    # We need to check non-ghost tickets too (they may have been part of the cluster)
    terminal = {TicketStatus.INSPECTED, TicketStatus.VERIFIED, TicketStatus.RESOLVED}

    for tid in cluster:
        if tid in ghost_tickets:
            if ghost_tickets[tid].status not in terminal:
                return 0
        else:
            # Ticket not in ghost set — need to fetch it
            t_result = await session.execute(
                select(Ticket).where(Ticket.id == uuid.UUID(tid))
            )
            t = t_result.scalar_one_or_none()
            if t is None or t.status not in terminal:
                return 0

    # All cluster tickets are terminal — flip is_ghost to False
    ghost_ids_in_cluster = [
        uuid.UUID(tid) for tid in cluster if tid in ghost_tickets
    ]

    if not ghost_ids_in_cluster:
        return 0

    await session.execute(
        update(Ticket)
        .where(Ticket.id.in_(ghost_ids_in_cluster))
        .values(is_ghost=False)
    )

    # Update in-memory objects
    for tid in cluster:
        if tid in ghost_tickets:
            ghost_tickets[tid].is_ghost = False

    return len(ghost_ids_in_cluster)
