"""Comprehensive unit tests for DAG construction and value numbering.

Verifies:
- Common subexpression sharing via hash consing (single node for c*2 and b+c*2)
- Commutative operator normalization (+, *)
- Non-commutative operators preserve operand order (-, /, ^)
- Variable reassignment invalidation & versioning (Case C)
- Reassignment involving previous self-value (b = b + 1)
- Topological order traversal (children before parents)
- Acyclic property verification
- Node inspection APIs (shared nodes, bindings, reference counts)
- Deep immutable cloning for step snapshots
"""

import pytest
from exprdag.dag import DAG, build_dag_from_ast
from exprdag.parser import parse_source


def test_dag_common_subexpression_sharing():
    """Verify Case A: 'a = b + c * 2; d = b + c * 2' shares both c*2 and b+c*2 into single nodes."""
    code = """
    a = b + c * 2
    d = b + c * 2
    """
    stmts = parse_source(code)
    dag = build_dag_from_ast(stmts)

    # 1. Both statements point to the exact same root addition node
    assert dag.statements[0].node is dag.statements[1].node
    shared_add = dag.statements[0].node
    assert set(shared_add.labels) == {"a", "d"}
    assert shared_add.op == "+"
    assert shared_add.is_shared

    # 2. In the DAG, there must be exactly ONE '*' node and ONE '+' node (reused via value numbering)
    mul_nodes = [n for n in dag.nodes if n.op == "*"]
    assert len(mul_nodes) == 1
    add_nodes = [n for n in dag.nodes if n.op == "+"]
    assert len(add_nodes) == 1

    # 3. If an explicit third statement also computes c * 2:
    code2 = """
    a = b + c * 2
    d = b + c * 2
    e = c * 2
    """
    dag2 = build_dag_from_ast(parse_source(code2))
    mul_nodes2 = [n for n in dag2.nodes if n.op == "*"]
    assert len(mul_nodes2) == 1
    assert mul_nodes2[0].is_shared


def test_dag_commutative_sharing():
    """Verify commutative operators (+, *) normalize operand order to share nodes."""
    code = """
    x = a + b
    y = b + a
    p = c * d
    q = d * c
    """
    stmts = parse_source(code)
    dag = build_dag_from_ast(stmts)

    # a + b and b + a share identical node
    assert dag.statements[0].node is dag.statements[1].node
    assert set(dag.statements[0].node.labels) == {"x", "y"}

    # c * d and d * c share identical node
    assert dag.statements[2].node is dag.statements[3].node
    assert set(dag.statements[2].node.labels) == {"p", "q"}


def test_dag_non_commutative_not_shared():
    """Verify non-commutative operators (-, /, ^) do not merge reversed operands."""
    code = """
    x = a - b
    y = b - a
    w = p / q
    z = q / p
    u = m ^ n
    v = n ^ m
    """
    stmts = parse_source(code)
    dag = build_dag_from_ast(stmts)

    # Subtractions must NOT be identical
    assert dag.statements[0].node is not dag.statements[1].node
    # Divisions must NOT be identical
    assert dag.statements[2].node is not dag.statements[3].node
    # Powers must NOT be identical
    assert dag.statements[4].node is not dag.statements[5].node


def test_dag_variable_reassignment_invalidation():
    """Verify Case C: Reassignment of 'b' prevents illegal sharing of 'b + c'."""
    code = """
    a = b + c
    b = 5
    d = b + c
    """
    stmts = parse_source(code)
    dag = build_dag_from_ast(stmts)

    first_add = dag.statements[0].node
    reassigned_b = dag.statements[1].node
    second_add = dag.statements[2].node

    # Nodes must be distinct
    assert first_add is not second_add
    assert reassigned_b.value == 5

    # Second addition has constant 5 and variable c as operands
    second_child_values = {c.value for c in second_add.children}
    assert 5 in second_child_values
    assert "c" in second_child_values


def test_dag_reassignment_self_increment():
    """Verify b = b + 1 correctly updates b's active node without creating a cycle."""
    code = """
    b = 10
    b = b + 1
    """
    stmts = parse_source(code)
    dag = build_dag_from_ast(stmts)

    assert dag.is_acyclic()
    bindings = dag.get_variable_bindings()
    assert bindings["b"].op == "+"
    assert bindings["b"].labels == ["b"]


def test_dag_topological_order():
    """Verify topological order yields all children before their parent nodes."""
    code = "a = (b + c) * (d - e)"
    dag = build_dag_from_ast(parse_source(code))
    ordered = dag.get_topological_order()

    seen_ids = set()
    for n in ordered:
        for child in n.children:
            assert child.id in seen_ids, f"Child {child.id} appeared after parent {n.id}"
        seen_ids.add(n.id)


def test_dag_acyclic_check():
    """Verify acyclic validator returns True for valid programs."""
    code = "a = 1; b = a + 2; c = b * 3; d = c - a"
    dag = build_dag_from_ast(parse_source(code))
    assert dag.is_acyclic()


def test_dag_shared_nodes_and_ref_counts():
    """Verify inspection APIs: get_shared_nodes and reference_count."""
    code = "x = a + b; y = a + b; z = x * 2"
    dag = build_dag_from_ast(parse_source(code))
    shared = dag.get_shared_nodes()

    # The addition node is shared (referenced by x, y, and child of z)
    shared_ops = [n for n in shared if n.op == "+"]
    assert len(shared_ops) == 1
    assert shared_ops[0].reference_count >= 2


def test_dag_cloning():
    """Verify deep cloning produces independent instances."""
    code = "a = b + 1; c = a * 2"
    dag = build_dag_from_ast(parse_source(code))
    cloned = dag.clone()

    assert len(cloned.nodes) == len(dag.nodes)
    assert cloned.statements[0].node.id == dag.statements[0].node.id
    assert cloned.statements[0].node is not dag.statements[0].node
