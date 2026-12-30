"""In-memory validation for the action dependency graph."""

from collections.abc import Iterable
from uuid import UUID


class DependencyCycleError(ValueError):
    """An action would depend on itself directly or indirectly."""


def validate_dependency(
    action_id: UUID, depends_on_action_id: UUID, edges: Iterable[tuple[UUID, UUID]]
) -> None:
    """Reject a new edge when its prerequisite already reaches the action."""
    graph: dict[UUID, list[UUID]] = {}
    for action, prerequisite in edges:
        graph.setdefault(action, []).append(prerequisite)
    pending = [depends_on_action_id]
    visited: set[UUID] = set()
    while pending:
        current = pending.pop()
        if current == action_id:
            raise DependencyCycleError("Action dependency would create a cycle.")
        if current not in visited:
            visited.add(current)
            pending.extend(graph.get(current, ()))
