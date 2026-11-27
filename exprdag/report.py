"""Report generator module for ExprDAG Optimizer.

Calculates compiler optimization metrics:
- Redundant subexpressions and occurrence counts
- Operations saved and percentage reduction
- Step-by-step transformation rationale
- Export to Markdown and Plain Text
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from exprdag.codegen import format_normal_form, generate_3ac_from_dag
from exprdag.dag import DAG, DAGNode
from exprdag.optimizer import OptimizationResult


@dataclass
class RedundancyInfo:
    expression: str
    occurrences: int
    operations_saved: int
    reason: str


def format_dag_expr(node: DAGNode) -> str:
    """Recursively formats a DAG node's mathematical subexpression for reports."""
    if node.is_leaf:
        return str(node.value)
    if len(node.children) == 1:
        return f"{node.op}{format_dag_expr(node.children[0])}"
    if len(node.children) == 2:
        l_str = format_dag_expr(node.children[0])
        r_str = format_dag_expr(node.children[1])
        return f"{l_str} {node.op} {r_str}"
    return node.id


class ReportGenerator:
    """Produces educational optimization summaries and exportable reports."""

    def __init__(self, result: OptimizationResult):
        self.result = result

    def get_redundant_expressions(self) -> List[RedundancyInfo]:
        """Scans the initial and optimized DAG for shared nodes that represent CSE savings."""
        redundancies: List[RedundancyInfo] = []
        dag = self.result.initial_dag

        for node in dag.nodes:
            if not node.is_leaf and node.op is not None:
                # Count total uses: parents + labels referencing this node
                total_uses = max(len(node.parents), len(node.labels))
                if total_uses > 1:
                    # An operator node evaluated once instead of total_uses times saves (total_uses - 1) operations
                    saved = total_uses - 1
                    # Format human-readable expression string
                    expr_name = format_dag_expr(node)
                    labels_str = f" (labels: {', '.join(node.labels)})" if node.labels else ""
                    reason = f"Common subexpression elimination: evaluated once at node {node.id}{labels_str} and reused."
                    redundancies.append(
                        RedundancyInfo(
                            expression=expr_name,
                            occurrences=total_uses,
                            operations_saved=saved,
                            reason=reason
                        )
                    )

        return redundancies

    def generate_metrics(self) -> Dict[str, Any]:
        """Calculates operation counts and percentage reduction."""
        before = self.result.ops_before
        after = self.result.ops_after
        saved = max(0, before - after)
        pct = (saved / before * 100.0) if before > 0 else 0.0

        return {
            "ops_before": before,
            "ops_after": after,
            "ops_saved": saved,
            "pct_reduction": round(pct, 1),
            "step_count": len(self.result.steps),
            "warning_count": len(self.result.warnings)
        }

    def to_markdown(self) -> str:
        """Generates a comprehensive Markdown report."""
        metrics = self.generate_metrics()
        redundancies = self.get_redundant_expressions()
        lines: List[str] = [
            "# ExprDAG Optimizer - Compiler Optimization Report",
            "",
            "## 1. Executive Summary & Metrics",
            f"- **Operations Before Optimization**: {metrics['ops_before']}",
            f"- **Operations After Optimization**: {metrics['ops_after']}",
            f"- **Operations Saved**: {metrics['ops_saved']}",
            f"- **Optimization Percentage**: **{metrics['pct_reduction']}%**",
            f"- **Total Discrete Steps Applied**: {metrics['step_count']}",
            ""
        ]

        if self.result.warnings:
            lines.extend([
                "### Warnings & Diagnostic Notices",
                *[f"- ⚠️ {w}" for w in self.result.warnings],
                ""
            ])

        lines.extend([
            "## 2. Common Subexpression Elimination (CSE) Breakdown",
            "| Redundant Expression | Occurrences | Operations Saved | Compiler Reason |",
            "| :--- | :--- | :--- | :--- |"
        ])

        if redundancies:
            for r in redundancies:
                lines.append(f"| `{r.expression}` | {r.occurrences} | {r.operations_saved} | {r.reason} |")
        else:
            lines.append("| *None* | 0 | 0 | No redundant subexpressions detected |")

        lines.extend([
            "",
            "## 3. Step-by-Step Optimization Audit Log",
            "| Step | Phase | Rule | Before | After | Explanation |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |"
        ])

        for s in self.result.steps:
            lines.append(
                f"| {s.step_num} | {s.phase} | `{s.rule}` | `{s.before_expr}` | `{s.after_expr}` | {s.explanation} |"
            )

        # 3AC Output
        tac = generate_3ac_from_dag(self.result.optimized_dag)
        lines.extend([
            "",
            "## 4. Optimized Code Output",
            "### Normalized High-Level Statements",
            "```text",
            *[format_normal_form(stmt) for stmt in self.result.optimized_ast],
            "```",
            "",
            "### Three-Address Code (3AC)",
            "```text",
            *tac,
            "```"
        ])

        return "\n".join(lines)

    def to_plain_text(self) -> str:
        """Generates plain text report."""
        metrics = self.generate_metrics()
        redundancies = self.get_redundant_expressions()
        lines: List[str] = [
            "===========================================================",
            "       EXPRDAG OPTIMIZER - COMPILER OPTIMIZATION REPORT    ",
            "===========================================================",
            f"Operations Before : {metrics['ops_before']}",
            f"Operations After  : {metrics['ops_after']}",
            f"Operations Saved  : {metrics['ops_saved']}",
            f"Percentage Saved  : {metrics['pct_reduction']}%",
            f"Optimization Steps: {metrics['step_count']}",
            "-----------------------------------------------------------"
        ]

        if self.result.warnings:
            lines.append("DIAGNOSTICS & WARNINGS:")
            for w in self.result.warnings:
                lines.append(f"  [!] {w}")
            lines.append("-----------------------------------------------------------")

        lines.append("REDUNDANT EXPRESSIONS (CSE):")
        if redundancies:
            for r in redundancies:
                lines.append(f"  * Expr: {r.expression} (Seen {r.occurrences}x, Saved {r.operations_saved} ops)")
                lines.append(f"    Reason: {r.reason}")
        else:
            lines.append("  (None detected)")

        lines.append("-----------------------------------------------------------")
        lines.append("TRANSFORMATION STEPS LOG:")
        for s in self.result.steps:
            lines.append(f"  Step {s.step_num} [{s.phase}]: {s.rule}")
            lines.append(f"    {s.before_expr}  ==>  {s.after_expr}")
            lines.append(f"    Rationale: {s.explanation}")

        lines.append("-----------------------------------------------------------")
        lines.append("OPTIMIZED STATEMENTS:")
        for stmt in self.result.optimized_ast:
            lines.append(f"  {format_normal_form(stmt)}")

        lines.append("-----------------------------------------------------------")
        lines.append("THREE-ADDRESS CODE (3AC):")
        tac = generate_3ac_from_dag(self.result.optimized_dag)
        for t in tac:
            lines.append(f"  {t}")

        lines.append("===========================================================")
        return "\n".join(lines)
