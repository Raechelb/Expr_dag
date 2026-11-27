"""Visualizer module for ExprDAG Optimizer.

Generates Graphviz DOT representations for:
1. Abstract Syntax Trees (unshared baseline)
2. Value-Numbered Directed Acyclic Graphs (with shared nodes & variable badges)
3. Step-by-step optimization graph snapshots
"""

import shutil
import subprocess
from typing import Dict, List, Optional, Set

from exprdag.dag import DAG, DAGNode
from exprdag.parser import (
    ASTNode,
    AssignNode,
    BinOpNode,
    NumNode,
    UnaryOpNode,
    VarNode,
)


def escape_dot(text: str) -> str:
    """Escapes special characters for Graphviz DOT labels."""
    return text.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')


def is_graphviz_installed() -> bool:
    """Checks whether the system Graphviz 'dot' executable is available on PATH."""
    return shutil.which("dot") is not None


def generate_ast_dot(statements: List[ASTNode], title: str = "Abstract Syntax Tree (AST)") -> str:
    """Renders a traditional unshared AST where identical subexpressions are not merged.
    Used for side-by-side comparison with the DAG.
    """
    lines: List[str] = [
        "digraph AST {",
        "  rankdir=TB;",
        '  graph [bgcolor="transparent", fontname="Arial", fontsize=12];',
        '  node [fontname="Arial", fontsize=11, margin="0.15,0.08"];',
        '  edge [fontname="Arial", fontsize=9, color="#546E7A", arrowsize=0.75, penwidth=1.2];',
        f'  labelloc="t"; label="{escape_dot(title)}"; fontsize=14; fontcolor="#263238";'
    ]

    if not statements:
        lines.append('  empty [label="Empty AST", shape=plaintext, fontcolor="#78909C"];')
        lines.append("}")
        return "\n".join(lines)

    counter = 1

    def draw_node(node: ASTNode) -> str:
        nonlocal counter
        nid = f"ast_node_{counter}"
        counter += 1

        if isinstance(node, NumNode):
            lbl = f"Num: {node.value}"
            lines.append(f'  {nid} [label="{escape_dot(lbl)}", shape=box, style="filled,rounded", fillcolor="#E8F5E9", color="#43A047", fontcolor="#1B5E20"];')
            return nid

        if isinstance(node, VarNode):
            lbl = f"Var: {node.name}"
            lines.append(f'  {nid} [label="{escape_dot(lbl)}", shape=box, style="filled,rounded", fillcolor="#EDE7F6", color="#5E35B1", fontcolor="#311B92"];')
            return nid

        if isinstance(node, UnaryOpNode):
            lbl = f"Unary {node.op}"
            lines.append(f'  {nid} [label="{escape_dot(lbl)}", shape=circle, style="filled", fillcolor="#E3F2FD", color="#1E88E5", fontcolor="#0D47A1"];')
            child_id = draw_node(node.operand)
            lines.append(f"  {nid} -> {child_id};")
            return nid

        if isinstance(node, BinOpNode):
            lbl = f"Op: {node.op}"
            lines.append(f'  {nid} [label="{escape_dot(lbl)}", shape=circle, style="filled", fillcolor="#E3F2FD", color="#1E88E5", fontcolor="#0D47A1"];')
            left_id = draw_node(node.left)
            right_id = draw_node(node.right)
            lines.append(f'  {nid} -> {left_id} [label="L", fontcolor="#78909C"];')
            lines.append(f'  {nid} -> {right_id} [label="R", fontcolor="#78909C"];')
            return nid

        if isinstance(node, AssignNode):
            lbl = f"Assign: {node.target}"
            lines.append(f'  {nid} [label="{escape_dot(lbl)}", shape=hexagon, style="filled", fillcolor="#FFF3E0", color="#FB8C00", fontcolor="#E65100"];')
            child_id = draw_node(node.expr)
            lines.append(f"  {nid} -> {child_id};")
            return nid

        lbl = str(node)
        lines.append(f'  {nid} [label="{escape_dot(lbl)}", shape=box];')
        return nid

    for stmt in statements:
        draw_node(stmt)

    lines.append("}")
    return "\n".join(lines)


def generate_dag_dot(dag: DAG, title: str = "Directed Acyclic Graph (DAG)") -> str:
    """Generates a DOT graph for the value-numbered DAG.
    Highlights shared subexpressions in amber/gold,
    labels leaves with constants/variables, and displays assigned variable badges.
    """
    lines: List[str] = [
        "digraph DAG {",
        "  rankdir=TB;",
        '  graph [bgcolor="transparent", fontname="Arial", fontsize=12];',
        '  node [fontname="Arial", fontsize=11, margin="0.18,0.1"];',
        '  edge [fontname="Arial", fontsize=9, color="#455A64", arrowsize=0.8, penwidth=1.4];',
        f'  labelloc="t"; label="{escape_dot(title)}"; fontsize=14; fontcolor="#263238";'
    ]

    if not dag.nodes:
        lines.append('  empty [label="Empty DAG", shape=plaintext, fontcolor="#78909C"];')
        lines.append("}")
        return "\n".join(lines)

    for n in dag.nodes:
        is_shared = n.is_shared
        lbl_parts: List[str] = []

        if n.is_constant or n.is_variable:
            lbl_parts.append(f"{n.value}")
        else:
            lbl_parts.append(f"{n.op}")

        if n.labels:
            lbl_parts.append(f"[{', '.join(n.labels)}]")

        node_label = "\n".join(lbl_parts)

        # Styling
        if not n.is_leaf and is_shared:
            # Highlight shared operator subexpressions prominently
            shape = "circle"
            style = "filled,bold"
            fillcolor = "#FFE082"  # Amber / Gold
            color = "#E65100"      # Deep Orange border
            fontcolor = "#BF360C"
            penwidth = "2.5"
            tooltip = f"Shared Operator {n.id} (Reused computation)"
        elif n.is_constant:
            shape = "box"
            style = "filled,rounded"
            fillcolor = "#E8F5E9"  # Mint green
            color = "#43A047"
            fontcolor = "#1B5E20"
            penwidth = "1.5"
            tooltip = f"Constant {n.value}"
        elif n.is_variable:
            shape = "box"
            style = "filled,rounded"
            fillcolor = "#EDE7F6"  # Soft lavender
            color = "#5E35B1"
            fontcolor = "#311B92"
            penwidth = "1.5"
            tooltip = f"Variable {n.value}"
        else:
            # Normal internal operator node
            shape = "circle"
            style = "filled"
            fillcolor = "#E3F2FD"  # Sky blue
            color = "#1E88E5"
            fontcolor = "#0D47A1"
            penwidth = "1.5"
            tooltip = f"Operator {n.op}"

        lines.append(
            f'  {n.id} ['
            f'label="{escape_dot(node_label)}", '
            f'shape={shape}, '
            f'style="{style}", '
            f'fillcolor="{fillcolor}", '
            f'color="{color}", '
            f'fontcolor="{fontcolor}", '
            f'penwidth={penwidth}, '
            f'tooltip="{escape_dot(tooltip)}"'
            f'];'
        )

    # Edges from parent to children
    for n in dag.nodes:
        if not n.is_leaf:
            if len(n.children) == 1:
                child = n.children[0]
                lines.append(f"  {n.id} -> {child.id};")
            elif len(n.children) == 2:
                left = n.children[0]
                right = n.children[1]
                lines.append(f'  {n.id} -> {left.id} [label="L", fontcolor="#78909C"];')
                lines.append(f'  {n.id} -> {right.id} [label="R", fontcolor="#78909C"];')

    lines.append("}")
    return "\n".join(lines)
