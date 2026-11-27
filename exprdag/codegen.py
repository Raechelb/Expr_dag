"""Code generation module for ExprDAG Optimizer.

Translates AST and value-numbered DAG into:
1. Optimized Three-Address Code (3AC) with collision-free temporaries (t1, t2, ...)
2. High-level normal-form statements with minimal parentheses
3. Before vs After comparison structure
"""

import re
from typing import Dict, List, Optional, Set, Tuple, Union

from exprdag.dag import DAG, DAGNode
from exprdag.parser import (
    ASTNode,
    AssignNode,
    BinOpNode,
    NumNode,
    UnaryOpNode,
    VarNode,
)


def get_precedence(op: str) -> int:
    """Returns operator precedence (higher number = tighter binding)."""
    if op in ("+", "-"):
        return 1
    if op in ("*", "/"):
        return 2
    if op in ("^",):
        return 4
    return 0


def format_normal_form(node: ASTNode, parent_op: Optional[str] = None, is_right: bool = False) -> str:
    """Formats an AST node into clean normal form arithmetic with minimal parentheses."""
    if isinstance(node, NumNode):
        return str(node.value)

    if isinstance(node, VarNode):
        return node.name

    if isinstance(node, UnaryOpNode):
        inner = format_normal_form(node.operand, parent_op=node.op, is_right=False)
        if isinstance(node.operand, BinOpNode):
            return f"{node.op}({inner})"
        return f"{node.op}{inner}"

    if isinstance(node, BinOpNode):
        cur_prec = get_precedence(node.op)
        left_str = format_normal_form(node.left, parent_op=node.op, is_right=False)
        right_str = format_normal_form(node.right, parent_op=node.op, is_right=True)

        expr_str = f"{left_str} {node.op} {right_str}"

        # Determine if parent requires parentheses around this node
        if parent_op is not None:
            parent_prec = get_precedence(parent_op)
            if cur_prec < parent_prec:
                return f"({expr_str})"
            if cur_prec == parent_prec:
                # Handle non-associative / left-associative right child cases:
                # e.g. a - (b - c), a / (b * c), a / (b / c), or (a ^ b) ^ c vs a ^ (b ^ c)
                if is_right and parent_op in ("-", "/"):
                    return f"({expr_str})"
                if not is_right and parent_op == "^":  # ^ is right-associative
                    return f"({expr_str})"

        return expr_str

    if isinstance(node, AssignNode):
        expr_str = format_normal_form(node.expr)
        return f"{node.target} = {expr_str}"

    return str(node)


def generate_3ac_from_dag(dag: DAG) -> List[str]:
    """Generates Three-Address Code (3AC) from the value-numbered DAG.
    Traverses nodes in topological order and assigns collision-free temporaries (t1, t2, ...)
    to shared or intermediate subexpressions, demonstrating Common Subexpression Elimination.
    """
    instructions: List[str] = []
    node_names: Dict[str, str] = {}

    # Collect all user-defined variable names across the DAG to prevent collisions
    user_vars: Set[str] = set()
    for n in dag.nodes:
        user_vars.update(n.labels)
        if n.is_variable and isinstance(n.value, str):
            user_vars.add(n.value)
    for v in dag.var_table.keys():
        user_vars.add(v)

    temp_counter = 1

    def get_next_temp() -> str:
        nonlocal temp_counter
        while f"t{temp_counter}" in user_vars:
            temp_counter += 1
        t = f"t{temp_counter}"
        temp_counter += 1
        return t

    ordered_nodes = dag.get_topological_order()

    # Assign names to leaf nodes first
    for n in ordered_nodes:
        if n.is_leaf:
            if n.is_constant or n.is_variable:
                node_names[n.id] = str(n.value)

    # Process internal operator nodes in topological order
    for n in ordered_nodes:
        if n.is_leaf:
            continue

        assigned_temp = get_next_temp()
        node_names[n.id] = assigned_temp

        if n.op in ("+", "-") and len(n.children) == 1:
            # Unary operator
            arg_name = node_names[n.children[0].id]
            instructions.append(f"{assigned_temp} = {n.op}{arg_name}")
        elif len(n.children) == 2:
            left_name = node_names[n.children[0].id]
            right_name = node_names[n.children[1].id]
            instructions.append(f"{assigned_temp} = {left_name} {n.op} {right_name}")

        # If this node has target labels from statements, emit copy assignments
        for lbl in n.labels:
            if lbl != assigned_temp:
                instructions.append(f"{lbl} = {assigned_temp}")

    # Direct leaf assignments (e.g. b = 5 or x = y)
    for stmt_ref in dag.statements:
        if stmt_ref.target and stmt_ref.node.is_leaf:
            val_str = node_names.get(stmt_ref.node.id, str(stmt_ref.node.value))
            assign_str = f"{stmt_ref.target} = {val_str}"
            if assign_str not in instructions:
                instructions.append(assign_str)

    return instructions


def generate_comparison_table(
    initial_ast: List[ASTNode],
    optimized_ast: List[ASTNode]
) -> List[Dict[str, str]]:
    """Generates a side-by-side statement comparison table."""
    rows: List[Dict[str, str]] = []
    max_len = max(len(initial_ast), len(optimized_ast))

    for i in range(max_len):
        orig_str = format_normal_form(initial_ast[i]) if i < len(initial_ast) else "—"
        opt_str = format_normal_form(optimized_ast[i]) if i < len(optimized_ast) else "— (Eliminated)"
        status = "Unchanged"
        if orig_str != opt_str:
            if opt_str.startswith("—"):
                status = "Dead Code Eliminated"
            else:
                status = "Simplified / Folded"
        rows.append({
            "Line": str(i + 1),
            "Original Statement": orig_str,
            "Optimized Statement": opt_str,
            "Status": status
        })

    return rows
