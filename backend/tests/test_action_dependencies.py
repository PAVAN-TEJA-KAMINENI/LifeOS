from uuid import uuid4

import pytest

from app.services.action_dependencies import DependencyCycleError, validate_dependency


def test_rejects_direct_and_indirect_cycles():
    first, second, third = uuid4(), uuid4(), uuid4()
    with pytest.raises(DependencyCycleError):
        validate_dependency(first, first, [])
    with pytest.raises(DependencyCycleError):
        validate_dependency(third, first, [(first, second), (second, third)])


def test_accepts_acyclic_edges_and_terminates_on_existing_cycles():
    first, second, third, fourth = uuid4(), uuid4(), uuid4(), uuid4()
    validate_dependency(first, second, [(second, third), (third, second), (fourth, first)])
