"""DAG construction and Value Numbering module for ExprDAG Optimizer.

Constructs a Directed Acyclic Graph (DAG) from parsed AST statements using
value numbering (hash consing). Detects common subexpressions, normalizes
commutative operators (+, *), and properly tracks variable reassignment and versioning.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from exprdag.parser import (
    ASTNode,
    AssignNode,
    BinOpNode,
    NumNode,
    UnaryOpNode,
    VarNode,
)


@dataclass
class DAGNode:
    """Represents a node in the Directed Acyclic Graph."""
    id: str                                         # Unique ID, e.g. "N1", "N2"
    op: Optional[str] = None                        # Operator symbol for internal nodes ('+', '*', etc.)
    value: Optional[Union[int, float, str]] = None  # Literal value (int/float) or initial variable name
    children: List[DAGNode] = field(default_factory=list)
    labels: List[str] = field(default_factory=list) # Variables currently assigned to this node
    parents: List[DAGNode] = field(default_factory=list) # In-degree / parent reference tracking
    node_type: str = "op"                           # "const", "var", or "op"
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if self.op is not None:
            self.node_type = "op"
        elif isinstance(self.value, (int, float)):
            self.node_type = "const"
        elif isinstance(self.value, str):
            self.node_type = "var"

    @property
    def is_leaf(self) -> bool:
        return self.op is None

    @property
    def is_constant(self) -> bool:
        return self.is_leaf and isinstance(self.value, (int, float))

    @property
    def is_variable(self) -> bool:
        return self.is_leaf and isinstance(self.value, str)

    @property
    def is_shared(self) -> bool:
        """A node is shared if it has multiple uses across parent expressions and/or variable bindings."""
        return (len(self.parents) + len(self.labels)) > 1

    @property
    def reference_count(self) -> int:
        """Total uses of this node across expressions and statement bindings."""
        return len(self.parents) + len(self.labels)

    def display_label(self) -> str:
        """Textual display representation for the node."""
        if self.is_constant:
            text = f"{self.value}"
        elif self.is_variable:
            text = f"{self.value}"
        else:
            text = f"{self.op}"
        if self.labels:
            text += f"\n[{', '.join(self.labels)}]"
        return text

    def __repr__(self) -> str:
        if self.is_leaf:
            lbl = f" [{', '.join(self.labels)}]" if self.labels else ""
            return f"DAGNode({self.id}, value={self.value!r}{lbl})"
        lbl = f" [{', '.join(self.labels)}]" if self.labels else ""
        c_ids = [c.id for c in self.children]
        return f"DAGNode({self.id}, op={self.op!r}, children={c_ids}{lbl})"


@dataclass
class StatementRef:
    """Links an original statement to its root DAGNode and target variable name."""
    target: Optional[str]  # None if standalone expression
    node: DAGNode
    original_ast: ASTNode


class DAG:
    """Directed Acyclic Graph constructed from a series of statements."""

    COMMUTATIVE_OPS = {"+", "*"}

    def __init__(self):
        self.nodes: List[DAGNode] = []
        self.node_table: Dict[Tuple[Any, ...], DAGNode] = {}  # Value numbering table: signature -> DAGNode
        self.var_table: Dict[str, DAGNode] = {}              # Current variable name -> current active DAGNode
        self.statements: List[StatementRef] = []
        self._next_id = 1

    def _generate_id(self) -> str:
        nid = f"N{self._next_id}"
        self._next_id += 1
        return nid

    def _register_node(self, node: DAGNode, signature: Optional[Tuple[Any, ...]] = None) -> DAGNode:
        self.nodes.append(node)
        if signature is not None:
            self.node_table[signature] = node
        # Update parents of children
        for child in node.children:
            if node not in child.parents:
                child.parents.append(node)
        return node

    def get_or_create_constant(self, value: Union[int, float]) -> DAGNode:
        """Fetches existing constant node or creates a new one using value numbering."""
        # Standardize int floats like 5.0 to 5 for consistent value numbering
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        sig = ("CONST", value)
        if sig in self.node_table:
            return self.node_table[sig]
        node = DAGNode(id=self._generate_id(), value=value)
        return self._register_node(node, sig)

    def get_or_create_variable_use(self, name: str) -> DAGNode:
        """Looks up the current active value of the variable.
        If it has been defined or reassigned, returns its current node.
        If it has never been defined, creates a new initial leaf node for it.
        """
        if name in self.var_table:
            return self.var_table[name]

        # Initial variable lookup before any assignment: create leaf node
        sig = ("VAR_INIT", name)
        if sig in self.node_table:
            node = self.node_table[sig]
        else:
            node = DAGNode(id=self._generate_id(), value=name, labels=[name])
            self._register_node(node, sig)

        self.var_table[name] = node
        return node

    def get_or_create_unary_op(self, op: str, operand: DAGNode) -> DAGNode:
        """Fetches existing unary op node or creates a new one."""
        sig = ("UNARY", op, operand.id)
        if sig in self.node_table:
            return self.node_table[sig]
        node = DAGNode(id=self._generate_id(), op=op, children=[operand])
        return self._register_node(node, sig)

    def get_or_create_bin_op(self, op: str, left: DAGNode, right: DAGNode) -> DAGNode:
        """Fetches existing binary op node or creates a new one.
        Canonicalizes commutative operators (+, *) so order of operands is unified.
        """
        # Canonical order for commutative operators (+, *)
        # Sort children by node ID so `a + b` and `b + a` produce identical signatures
        if op in self.COMMUTATIVE_OPS:
            if left.id > right.id:
                left, right = right, left

        sig = ("BINOP", op, left.id, right.id)
        if sig in self.node_table:
            return self.node_table[sig]

        node = DAGNode(id=self._generate_id(), op=op, children=[left, right])
        return self._register_node(node, sig)

    def build_expr(self, ast_expr: ASTNode) -> DAGNode:
        """Recursively builds or finds DAG nodes for an AST expression."""
        if isinstance(ast_expr, NumNode):
            return self.get_or_create_constant(ast_expr.value)

        if isinstance(ast_expr, VarNode):
            return self.get_or_create_variable_use(ast_expr.name)

        if isinstance(ast_expr, UnaryOpNode):
            operand_node = self.build_expr(ast_expr.operand)
            return self.get_or_create_unary_op(ast_expr.op, operand_node)

        if isinstance(ast_expr, BinOpNode):
            left_node = self.build_expr(ast_expr.left)
            right_node = self.build_expr(ast_expr.right)
            return self.get_or_create_bin_op(ast_expr.op, left_node, right_node)

        raise ValueError(f"Unsupported AST node type: {type(ast_expr)}")

    def add_statement(self, stmt: ASTNode) -> DAGNode:
        """Processes an assignment statement or standalone expression into the DAG."""
        if isinstance(stmt, AssignNode):
            target = stmt.target
            # 1. Build expression DAG node
            expr_node = self.build_expr(stmt.expr)

            # 2. Invalidate previous association of target variable if any
            if target in self.var_table:
                prev_node = self.var_table[target]
                if target in prev_node.labels:
                    prev_node.labels.remove(target)

            # 3. Attach label to current expr_node and update var_table
            if target not in expr_node.labels:
                expr_node.labels.append(target)
            self.var_table[target] = expr_node

            self.statements.append(StatementRef(target=target, node=expr_node, original_ast=stmt))
            return expr_node
        else:
            # Standalone expression
            expr_node = self.build_expr(stmt)
            self.statements.append(StatementRef(target=None, node=expr_node, original_ast=stmt))
            return expr_node

    # =========================================================================
    # DAG Inspection API
    # =========================================================================

    def count_operations(self) -> int:
        """Count total operator nodes currently in the DAG."""
        return sum(1 for n in self.nodes if n.op is not None)

    def get_shared_nodes(self) -> List[DAGNode]:
        """Returns all DAG nodes that are shared across multiple expressions or aliases."""
        return [n for n in self.nodes if n.is_shared]

    def get_variable_bindings(self) -> Dict[str, DAGNode]:
        """Returns the current active symbol table mapping variable names to DAGNodes."""
        return dict(self.var_table)

    def get_topological_order(self) -> List[DAGNode]:
        """Returns DAG nodes in a valid topological order (children before parents)."""
        ordered: List[DAGNode] = []
        visited: Set[str] = set()

        def visit(n: DAGNode):
            if n.id in visited:
                return
            for child in n.children:
                visit(child)
            visited.add(n.id)
            ordered.append(n)

        for stmt_ref in self.statements:
            visit(stmt_ref.node)

        # Include any remaining orphan nodes if any
        for n in self.nodes:
            if n.id not in visited:
                visit(n)

        return ordered

    def is_acyclic(self) -> bool:
        """Validates that the graph contains no cycles (directed acyclic property)."""
        visited: Set[str] = set()
        rec_stack: Set[str] = set()

        def has_cycle(n: DAGNode) -> bool:
            visited.add(n.id)
            rec_stack.add(n.id)
            for child in n.children:
                if child.id not in visited:
                    if has_cycle(child):
                        return True
                elif child.id in rec_stack:
                    return True
            rec_stack.remove(n.id)
            return False

        for n in self.nodes:
            if n.id not in visited:
                if has_cycle(n):
                    return False
        return True

    def clone(self) -> DAG:
        """Creates a deep copy of this DAG for step-by-step history snapshots."""
        cloned = DAG()
        cloned._next_id = self._next_id
        node_map: Dict[str, DAGNode] = {}

        # 1. Clone nodes
        for n in self.nodes:
            new_node = DAGNode(
                id=n.id,
                op=n.op,
                value=n.value,
                labels=list(n.labels),
                children=[],
                parents=[],
                node_type=n.node_type,
                metadata=dict(n.metadata)
            )
            node_map[n.id] = new_node
            cloned.nodes.append(new_node)

        # 2. Reconnect children and parents
        for n in self.nodes:
            new_node = node_map[n.id]
            new_node.children = [node_map[c.id] for c in n.children]
            new_node.parents = [node_map[p.id] for p in n.parents]

        # 3. Clone node_table
        for sig, node in self.node_table.items():
            cloned.node_table[sig] = node_map[node.id]

        # 4. Clone var_table
        for var, node in self.var_table.items():
            cloned.var_table[var] = node_map[node.id]

        # 5. Clone statements
        for s in self.statements:
            cloned.statements.append(
                StatementRef(
                    target=s.target,
                    node=node_map[s.node.id],
                    original_ast=s.original_ast
                )
            )

        return cloned


def build_dag_from_ast(statements: List[ASTNode]) -> DAG:
    """Builds a DAG from a sequence of parsed AST statements."""
    dag = DAG()
    for stmt in statements:
        dag.add_statement(stmt)
    return dag
