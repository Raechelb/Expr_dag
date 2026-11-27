"""Comprehensive unit tests for the Visualizer module.

Verifies:
- DOT graph synthesis for unshared AST
- DOT graph synthesis for value-numbered DAG
- Amber/gold styling attributes present for shared subexpression nodes
- Label escaping to prevent DOT injection or syntax breakage
- Graceful handling of empty ASTs and empty DAGs
- Graphviz availability checker
"""

import pytest
from exprdag.dag import build_dag_from_ast
from exprdag.parser import parse_source
from exprdag.visualizer import (
    escape_dot,
    generate_ast_dot,
    generate_dag_dot,
    is_graphviz_installed,
)


def test_escape_dot():
    """Verify special characters are escaped for Graphviz DOT strings."""
    assert escape_dot('hello "world"') == 'hello \\"world\\"'
    assert escape_dot('line1\nline2') == 'line1\\nline2'
    assert escape_dot('path\\to') == 'path\\\\to'


def test_generate_ast_dot_valid():
    """Verify DOT generation for Abstract Syntax Tree."""
    stmts = parse_source("a = b + c * 2")
    dot = generate_ast_dot(stmts, title="Test AST")

    assert "digraph AST {" in dot
    assert "Test AST" in dot
    assert "Assign: a" in dot
    assert "Op: +" in dot
    assert "Op: *" in dot
    assert "Var: b" in dot
    assert "Var: c" in dot
    assert "Num: 2" in dot


def test_generate_dag_dot_shared_node_highlighting():
    """Verify Case A: shared operator subexpression receives amber/gold highlighting in DOT."""
    code = """
    a = b + c * 2
    d = b + c * 2
    """
    dag = build_dag_from_ast(parse_source(code))
    dot = generate_dag_dot(dag, title="Test DAG")

    assert "digraph DAG {" in dot
    assert "Test DAG" in dot
    # Amber/Gold fill and orange border for shared subexpression
    assert "#FFE082" in dot
    assert "#E65100" in dot
    # Variable labels [a, d] attached to root node
    assert "[a, d]" in dot or "[d, a]" in dot


def test_generate_empty_ast_and_dag_dot():
    """Verify empty AST and empty DAG produce valid DOT graphs without crashing."""
    ast_dot = generate_ast_dot([], title="Empty AST")
    assert "digraph AST {" in ast_dot
    assert "Empty AST" in ast_dot

    dag = build_dag_from_ast([])
    dag_dot = generate_dag_dot(dag, title="Empty DAG")
    assert "digraph DAG {" in dag_dot
    assert "Empty DAG" in dag_dot


def test_is_graphviz_installed_returns_bool():
    """Verify Graphviz availability checker returns a boolean."""
    installed = is_graphviz_installed()
    assert isinstance(installed, bool)
