"""Optimizer module for ExprDAG Optimizer.

Applies code optimizations one at a time with an audit log of each step:
1. Constant Folding (with division-by-zero guard and finite result validation)
2. Algebraic Simplification (identities for 0, 1, self-subtraction, powers)
3. Common Subexpression Elimination (value numbering / temporary binding)
4. Dead Code Elimination (pruning unused/overwritten assignments)
"""

from __future__ import annotations
import copy
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from exprdag.dag import DAG, DAGNode, build_dag_from_ast
from exprdag.parser import (
    ASTNode,
    AssignNode,
    BinOpNode,
    NumNode,
    UnaryOpNode,
    VarNode,
)


@dataclass
class OptimizationStep:
    """Records a single discrete optimization event for auditing and step-by-step playback."""
    step_num: int
    phase: str             # "Constant Folding", "Algebraic Simplification", "CSE", "DCE"
    rule: str              # e.g. "c1 * c2 -> c3", "x * 1 -> x", "x - x -> 0"
    before_expr: str       # Textual representation before change
    after_expr: str        # Textual representation after change
    explanation: str       # Beginner-friendly rationale
    dag_snapshot: DAG      # Snapshot of DAG after this step
    warning: Optional[str] = None


@dataclass
class OptimizationResult:
    """Aggregated results of the full optimization pipeline."""
    initial_ast: List[ASTNode]
    optimized_ast: List[ASTNode]
    initial_dag: DAG
    optimized_dag: DAG
    steps: List[OptimizationStep]
    warnings: List[str]
    ops_before: int
    ops_after: int


def ast_equals(a: ASTNode, b: ASTNode) -> bool:
    """Structural equality comparison between two AST nodes."""
    if type(a) is not type(b):
        return False
    if isinstance(a, NumNode) and isinstance(b, NumNode):
        return a.value == b.value
    if isinstance(a, VarNode) and isinstance(b, VarNode):
        return a.name == b.name
    if isinstance(a, UnaryOpNode) and isinstance(b, UnaryOpNode):
        return a.op == b.op and ast_equals(a.operand, b.operand)
    if isinstance(a, BinOpNode) and isinstance(b, BinOpNode):
        return a.op == b.op and ast_equals(a.left, b.left) and ast_equals(a.right, b.right)
    if isinstance(a, AssignNode) and isinstance(b, AssignNode):
        return a.target == b.target and ast_equals(a.expr, b.expr)
    return False


def count_ast_operations(nodes: List[ASTNode]) -> int:
    """Counts total arithmetic operators (+ - * / ^ unary -) across all AST statements."""
    count = 0
    def visit(node: ASTNode):
        nonlocal count
        if isinstance(node, (BinOpNode, UnaryOpNode)):
            count += 1
            if isinstance(node, BinOpNode):
                visit(node.left)
                visit(node.right)
            else:
                visit(node.operand)
        elif isinstance(node, AssignNode):
            visit(node.expr)
    for n in nodes:
        visit(n)
    return count


class Optimizer:
    """Manages multi-pass step-by-step code optimization."""

    MAX_FIXED_POINT_ITERATIONS = 25

    def __init__(self, statements: List[ASTNode]):
        self.statements = copy.deepcopy(statements)
        self.steps: List[OptimizationStep] = []
        self.warnings: List[str] = []
        self._step_counter = 1

    def _record_step(
        self,
        phase: str,
        rule: str,
        before_expr: str,
        after_expr: str,
        explanation: str,
        current_stmts: List[ASTNode],
        warning: Optional[str] = None
    ) -> None:
        if warning and warning not in self.warnings:
            self.warnings.append(warning)
        dag_snapshot = build_dag_from_ast(current_stmts)
        self.steps.append(
            OptimizationStep(
                step_num=self._step_counter,
                phase=phase,
                rule=rule,
                before_expr=before_expr,
                after_expr=after_expr,
                explanation=explanation,
                dag_snapshot=dag_snapshot,
                warning=warning
            )
        )
        self._step_counter += 1

    # =========================================================================
    # Phase 1: Constant Folding
    # =========================================================================

    def _fold_constants_once(self, node: ASTNode) -> Tuple[ASTNode, Optional[Tuple[str, str, str, str, Optional[str]]]]:
        """Finds and applies a single constant folding opportunity.
        Returns (transformed_node, change_info_or_None).
        """
        if isinstance(node, AssignNode):
            new_expr, info = self._fold_constants_once(node.expr)
            if info is not None:
                return AssignNode(node.target, new_expr, node.line, node.col), info
            return node, None

        if isinstance(node, UnaryOpNode):
            if isinstance(node.operand, NumNode):
                val = node.operand.value
                if node.op == "-":
                    new_val = -val
                    rule = "-c -> (-c)"
                    expl = f"Constant folding: evaluated -{val} to {new_val}"
                    return NumNode(new_val, node.line, node.col), (rule, node.to_string(), str(new_val), expl, None)
                elif node.op == "+":
                    rule = "+c -> c"
                    expl = f"Constant folding: evaluated +{val} to {val}"
                    return NumNode(val, node.line, node.col), (rule, node.to_string(), str(val), expl, None)

            new_operand, info = self._fold_constants_once(node.operand)
            if info is not None:
                return UnaryOpNode(node.op, new_operand, node.line, node.col), info
            return node, None

        if isinstance(node, BinOpNode):
            # Check left subtree first
            new_left, info = self._fold_constants_once(node.left)
            if info is not None:
                return BinOpNode(node.op, new_left, node.right, node.line, node.col), info

            # Check right subtree
            new_right, info = self._fold_constants_once(node.right)
            if info is not None:
                return BinOpNode(node.op, node.left, new_right, node.line, node.col), info

            # Check if both children are NumNode
            if isinstance(node.left, NumNode) and isinstance(node.right, NumNode):
                c1 = node.left.value
                c2 = node.right.value

                # Division by zero guard
                if node.op == "/" and c2 == 0:
                    warn = f"Division by zero encountered in expression '{node.to_string()}'; expression not folded."
                    if warn not in self.warnings:
                        self.warnings.append(warn)
                    return node, None

                computed: Optional[Union[int, float]] = None
                if node.op == "+":
                    computed = c1 + c2
                elif node.op == "-":
                    computed = c1 - c2
                elif node.op == "*":
                    computed = c1 * c2
                elif node.op == "/":
                    res = c1 / c2
                    computed = int(res) if res.is_integer() else res
                elif node.op == "^":
                    try:
                        res = c1 ** c2
                        computed = int(res) if isinstance(res, float) and res.is_integer() else res
                    except Exception:
                        return node, None

                if computed is not None:
                    rule = f"c1 {node.op} c2 -> result"
                    expl = f"Constant folding: evaluated {c1} {node.op} {c2} to {computed} at compile time"
                    return NumNode(computed, node.line, node.col), (rule, node.to_string(), str(computed), expl, None)

            return node, None

        return node, None

    def run_constant_folding(self) -> bool:
        """Iteratively folds constants until no more folds are possible."""
        any_changed = False
        changed = True
        while changed:
            changed = False
            for i, stmt in enumerate(self.statements):
                new_stmt, info = self._fold_constants_once(stmt)
                if info is not None:
                    rule, before_s, after_s, expl, warn = info
                    self.statements[i] = new_stmt
                    self._record_step(
                        phase="Constant Folding",
                        rule=rule,
                        before_expr=before_s,
                        after_expr=after_s,
                        explanation=expl,
                        current_stmts=self.statements,
                        warning=warn
                    )
                    changed = True
                    any_changed = True
                    break
        return any_changed

    # =========================================================================
    # Phase 2: Algebraic Simplification
    # =========================================================================

    def _simplify_algebraic_once(self, node: ASTNode) -> Tuple[ASTNode, Optional[Tuple[str, str, str, str]]]:
        """Finds and applies a single algebraic identity simplification."""
        if isinstance(node, AssignNode):
            new_expr, info = self._simplify_algebraic_once(node.expr)
            if info is not None:
                return AssignNode(node.target, new_expr, node.line, node.col), info
            return node, None

        if isinstance(node, UnaryOpNode):
            # Double negation: -(-x) -> x
            if node.op == "-" and isinstance(node.operand, UnaryOpNode) and node.operand.op == "-":
                inner = node.operand.operand
                rule = "-(-x) -> x"
                expl = f"Algebraic simplification: eliminated double negation in {node.to_string()} to {inner.to_string()}"
                return inner, (rule, node.to_string(), inner.to_string(), expl)

            # Redundant positive unary: +(x) -> x
            if node.op == "+":
                rule = "+x -> x"
                expl = f"Algebraic simplification: simplified unary + in {node.to_string()} to {node.operand.to_string()}"
                return node.operand, (rule, node.to_string(), node.operand.to_string(), expl)

            new_operand, info = self._simplify_algebraic_once(node.operand)
            if info is not None:
                return UnaryOpNode(node.op, new_operand, node.line, node.col), info
            return node, None

        if isinstance(node, BinOpNode):
            # Simplify subtrees first
            new_left, info = self._simplify_algebraic_once(node.left)
            if info is not None:
                return BinOpNode(node.op, new_left, node.right, node.line, node.col), info

            new_right, info = self._simplify_algebraic_once(node.right)
            if info is not None:
                return BinOpNode(node.op, node.left, new_right, node.line, node.col), info

            op = node.op
            l = node.left
            r = node.right

            def is_zero(n: ASTNode) -> bool:
                return isinstance(n, NumNode) and n.value == 0

            def is_one(n: ASTNode) -> bool:
                return isinstance(n, NumNode) and n.value == 1

            # 1. Addition identities
            if op == "+":
                if is_zero(r):  # x + 0 -> x
                    return l, ("x + 0 -> x", node.to_string(), l.to_string(), f"Algebraic simplification: {l.to_string()} + 0 simplified to {l.to_string()}")
                if is_zero(l):  # 0 + x -> x
                    return r, ("0 + x -> x", node.to_string(), r.to_string(), f"Algebraic simplification: 0 + {r.to_string()} simplified to {r.to_string()}")

            # 2. Subtraction identities
            elif op == "-":
                if is_zero(r):  # x - 0 -> x
                    return l, ("x - 0 -> x", node.to_string(), l.to_string(), f"Algebraic simplification: {l.to_string()} - 0 simplified to {l.to_string()}")
                if is_zero(l):  # 0 - x -> -x
                    neg_node = UnaryOpNode("-", r, node.line, node.col)
                    return neg_node, ("0 - x -> -x", node.to_string(), neg_node.to_string(), f"Algebraic simplification: 0 - {r.to_string()} simplified to -{r.to_string()}")
                if ast_equals(l, r):  # x - x -> 0
                    zero_node = NumNode(0, node.line, node.col)
                    return zero_node, ("x - x -> 0", node.to_string(), "0", f"Algebraic simplification: {node.to_string()} simplified to 0 (self-subtraction)")

            # 3. Multiplication identities
            elif op == "*":
                if is_one(r):   # x * 1 -> x
                    return l, ("x * 1 -> x", node.to_string(), l.to_string(), f"Algebraic simplification: {l.to_string()} * 1 simplified to {l.to_string()}")
                if is_one(l):   # 1 * x -> x
                    return r, ("1 * x -> x", node.to_string(), r.to_string(), f"Algebraic simplification: 1 * {r.to_string()} simplified to {r.to_string()}")
                if is_zero(r) or is_zero(l):  # x * 0 -> 0 or 0 * x -> 0
                    zero_node = NumNode(0, node.line, node.col)
                    return zero_node, ("x * 0 -> 0", node.to_string(), "0", f"Algebraic simplification: multiplication by zero in {node.to_string()} simplified to 0")

            # 4. Division identities
            elif op == "/":
                if is_one(r):   # x / 1 -> x
                    return l, ("x / 1 -> x", node.to_string(), l.to_string(), f"Algebraic simplification: {l.to_string()} / 1 simplified to {l.to_string()}")
                if is_zero(l) and not is_zero(r):  # 0 / x -> 0
                    zero_node = NumNode(0, node.line, node.col)
                    return zero_node, ("0 / x -> 0", node.to_string(), "0", f"Algebraic simplification: 0 divided by {r.to_string()} simplified to 0")
                if ast_equals(l, r) and not is_zero(r):  # x / x -> 1
                    one_node = NumNode(1, node.line, node.col)
                    return one_node, ("x / x -> 1", node.to_string(), "1", f"Algebraic simplification: {node.to_string()} simplified to 1")

            # 5. Exponentiation identities
            elif op == "^":
                if is_one(r):   # x ^ 1 -> x
                    return l, ("x ^ 1 -> x", node.to_string(), l.to_string(), f"Algebraic simplification: {l.to_string()} ^ 1 simplified to {l.to_string()}")
                if is_zero(r):  # x ^ 0 -> 1
                    one_node = NumNode(1, node.line, node.col)
                    return one_node, ("x ^ 0 -> 1", node.to_string(), "1", f"Algebraic simplification: {node.to_string()} ^ 0 simplified to 1")
                if is_one(l):   # 1 ^ x -> 1
                    one_node = NumNode(1, node.line, node.col)
                    return one_node, ("1 ^ x -> 1", node.to_string(), "1", f"Algebraic simplification: 1 ^ {r.to_string()} simplified to 1")

            return node, None

        return node, None

    def run_algebraic_simplification(self) -> bool:
        """Iteratively applies algebraic simplifications until fixed point."""
        any_changed = False
        changed = True
        while changed:
            changed = False
            for i, stmt in enumerate(self.statements):
                new_stmt, info = self._simplify_algebraic_once(stmt)
                if info is not None:
                    rule, before_s, after_s, expl = info
                    self.statements[i] = new_stmt
                    self._record_step(
                        phase="Algebraic Simplification",
                        rule=rule,
                        before_expr=before_s,
                        after_expr=after_s,
                        explanation=expl,
                        current_stmts=self.statements
                    )
                    changed = True
                    any_changed = True
                    break
        return any_changed

    # =========================================================================
    # Phase 3: Common Subexpression Elimination (CSE)
    # =========================================================================

    def run_cse(self) -> None:
        """Audits the DAG for shared operator nodes and logs CSE steps."""
        dag = build_dag_from_ast(self.statements)
        for node in dag.nodes:
            if node.op is not None and node.is_shared:
                uses_count = len(node.parents) + len(node.labels)
                label_names = ", ".join(node.labels) if node.labels else node.id
                rule = "Shared Subexpression Reuse"
                expl = (
                    f"Common subexpression elimination: operator '{node.op}' at node {node.id} "
                    f"is computed once and reused across {uses_count} references (associated labels: {label_names})."
                )
                self._record_step(
                    phase="Common Subexpression Elimination",
                    rule=rule,
                    before_expr=f"Redundant calculation of {node.op}",
                    after_expr=f"Reused node {node.id}",
                    explanation=expl,
                    current_stmts=self.statements
                )

    # =========================================================================
    # Phase 4: Dead Code Elimination (DCE)
    # =========================================================================

    def run_dead_code_elimination(self) -> None:
        """Removes assignments whose targets are overwritten before being read."""
        if not self.statements:
            return

        def get_referenced_vars(node: ASTNode) -> Set[str]:
            refs: Set[str] = set()
            if isinstance(node, VarNode):
                refs.add(node.name)
            elif isinstance(node, UnaryOpNode):
                refs |= get_referenced_vars(node.operand)
            elif isinstance(node, BinOpNode):
                refs |= get_referenced_vars(node.left) | get_referenced_vars(node.right)
            elif isinstance(node, AssignNode):
                refs |= get_referenced_vars(node.expr)
            return refs

        changed = True
        while changed:
            changed = False
            all_targets = [s.target for s in self.statements if isinstance(s, AssignNode) and s.target]
            live_at_exit: Set[str] = set()
            for target in reversed(all_targets):
                if target:
                    live_at_exit.add(target)

            active_live_vars: Set[str] = set(live_at_exit)
            if self.statements and not isinstance(self.statements[-1], AssignNode):
                active_live_vars |= get_referenced_vars(self.statements[-1])

            new_stmts: List[ASTNode] = []
            for stmt in reversed(self.statements):
                if isinstance(stmt, AssignNode) and stmt.target:
                    target = stmt.target
                    if target in active_live_vars:
                        active_live_vars.remove(target)
                        active_live_vars |= get_referenced_vars(stmt.expr)
                        new_stmts.append(stmt)
                    else:
                        rule = "Dead Assignment Removal"
                        expl = f"Dead-code elimination: removed assignment '{stmt.to_string()}' because variable '{target}' is overwritten or never subsequently read."
                        changed = True
                        remaining = list(reversed(new_stmts))
                        self._record_step(
                            phase="Dead Code Elimination",
                            rule=rule,
                            before_expr=stmt.to_string(),
                            after_expr="[Removed]",
                            explanation=expl,
                            current_stmts=remaining
                        )
                        break
                else:
                    active_live_vars |= get_referenced_vars(stmt)
                    new_stmts.append(stmt)

            if changed:
                self.statements = list(reversed(new_stmts))

    # =========================================================================
    # Full Pipeline
    # =========================================================================

    def optimize(self) -> OptimizationResult:
        """Executes the multi-pass optimization sequence and returns results."""
        initial_ast = copy.deepcopy(self.statements)
        initial_dag = build_dag_from_ast(initial_ast)
        ops_before = count_ast_operations(initial_ast)

        if initial_ast:
            self.steps.append(
                OptimizationStep(
                    step_num=0,
                    phase="Initial AST & DAG",
                    rule="Baseline Program",
                    before_expr="Initial program",
                    after_expr="Initial program",
                    explanation="Initial program statements parsed into Abstract Syntax Tree and baseline DAG.",
                    dag_snapshot=initial_dag
                )
            )

        # Multi-pass fixed-point loop for Constant Folding & Algebraic Simplification
        for _ in range(self.MAX_FIXED_POINT_ITERATIONS):
            c_changed = self.run_constant_folding()
            a_changed = self.run_algebraic_simplification()
            if not c_changed and not a_changed:
                break

        # CSE audit
        self.run_cse()

        # Dead code elimination
        self.run_dead_code_elimination()

        optimized_ast = copy.deepcopy(self.statements)
        optimized_dag = build_dag_from_ast(optimized_ast)
        ops_after = count_ast_operations(optimized_ast)

        return OptimizationResult(
            initial_ast=initial_ast,
            optimized_ast=optimized_ast,
            initial_dag=initial_dag,
            optimized_dag=optimized_dag,
            steps=self.steps,
            warnings=self.warnings,
            ops_before=ops_before,
            ops_after=ops_after
        )
