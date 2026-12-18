"""Preserve full citations and count every omitted record."""

import copy
import json

from ..._mcp.context_budget import measurement


def priority(row):
    if row["kind"] == "guardrail":
        return {"violation": -6, "review_required": -5, "unknown": -3, "info": -1}.get(row.get("outcome"), -1)
    if row["kind"] == "reintroduced_change":
        return -5
    if row["kind"] == "risk":
        return {"high": -4, "unknown": -3, "medium": -2, "low": -1}[row["level"]]
    if row.get("status") == "needs_review":
        return 0
    return {
        "decision": 1,
        "diff_dependency": 1,
        "error": 2,
        "revert": 3,
        "inverse": 3,
        "diff_change": 4,
        "manifest": 4,
        "package_context": 4,
        "dependent": 5,
        "related_test": 5,
        "test": 5,
        "ci": 5,
        "package": 5,
        "pair": 6,
        "rename": 4,
        "hotspot": 7,
        "package_edge": 5,
        "recent": 7,
        "missing": 4,
    }.get(row["kind"], 8)


def size(data):
    return len(json.dumps(data, ensure_ascii=False, indent=2).encode())


def _indented_bytes(item, spaces=4):
    """Exact UTF-8 byte length of one JSON element indented by `spaces`."""
    text = json.dumps(item, ensure_ascii=False, indent=2)
    return len(text.encode()) + spaces * (text.count("\n") + 1)


def _item_bytes(item):
    """Exact UTF-8 byte length of one item indented by 4 spaces inside `items`."""
    return _indented_bytes(item, 4)


def _compact_gaps(report, compact_label="Limited coverage."):
    """Replace verbose gaps list with a compact notice while preserving omitted gap count."""
    orig_gaps = report.get("gaps")
    if not isinstance(orig_gaps, list) or not orig_gaps or report.get("gaps_truncated"):
        return False
    candidate = dict(
        report,
        gaps=[compact_label],
        gaps_truncated=True,
        omitted_gaps=len(orig_gaps),
    )
    if size(candidate) < size(report):
        report["gaps"] = [compact_label]
        report["gaps_truncated"] = True
        report["omitted_gaps"] = len(orig_gaps)
        return True
    return False


def _budget_manifest_issues(report, target_bytes):
    """Independently pack diff_coverage.manifest_issues in O(M) while keeping aggregate coverage."""
    dc = report.get("diff_coverage")
    if not isinstance(dc, dict):
        return
    orig_issues = dc.get("manifest_issues")
    if not isinstance(orig_issues, list) or not orig_issues:
        return
    total = len(orig_issues)
    issue_costs = [_indented_bytes(issue, 6) for issue in orig_issues]

    # Measure zero-issues coverage skeleton with aggregate count and omitted_manifest_issues.
    base_dc = {k: v for k, v in dc.items() if k != "manifest_issues"}
    base_dc["manifest_issue_count"] = total
    base_dc["omitted_manifest_issues"] = total
    probe = dict(report, diff_coverage=base_dc)
    if size(probe) > target_bytes:
        report["diff_coverage"] = base_dc
        return

    # Pack as many manifest_issues as fit incrementally in O(M).
    with_empty = dict(base_dc, manifest_issues=[])
    probe_empty = dict(report, diff_coverage=with_empty)
    current = size(probe_empty)
    kept = []
    omitted_issues = total
    for issue, cost in zip(orig_issues, issue_costs):
        next_omitted = omitted_issues - 1
        if next_omitted == 0:
            # Dropping omitted_manifest_issues frees one key line; measure exact final size once.
            full_dc = dict(base_dc, manifest_issues=[*kept, issue])
            full_dc.pop("omitted_manifest_issues", None)
            if size(dict(report, diff_coverage=full_dc)) <= target_bytes:
                report["diff_coverage"] = full_dc
                return
            break
        elem_delta = cost + (6 if not kept else 2)
        omitted_delta = len(str(next_omitted)) - len(str(omitted_issues))
        if current + elem_delta + omitted_delta <= target_bytes:
            kept.append(issue)
            omitted_issues = next_omitted
            current += elem_delta + omitted_delta
        else:
            break

    final_dc = dict(base_dc, omitted_manifest_issues=omitted_issues)
    if kept:
        final_dc["manifest_issues"] = kept
    report["diff_coverage"] = final_dc


def _enforce_envelope_budget(report, budget):
    """Guarantee an empty-items envelope fits inside `budget` without erasing incomplete status."""
    if size(report) <= budget:
        return

    report.pop("scope", None)
    report.pop("inventory", None)
    if size(report) <= budget:
        return

    _compact_gaps(report)
    if size(report) <= budget:
        return

    # Compact manifest_issues independently first while preserving aggregate counts & reasons.
    _budget_manifest_issues(report, budget)
    if size(report) <= budget:
        return

    # Compact redundant diff summary aliases without losing excluded/truncated/unavailable markers.
    if isinstance(report.get("diff"), dict):
        compact_diff = dict(report["diff"])
        for redundant in ("changed_files", "total_changed", "eligible_changes", "inspected_changes"):
            compact_diff.pop(redundant, None)
        if compact_diff.get("manifest_analysis") == "complete":
            compact_diff.pop("manifest_analysis", None)
        report["diff"] = compact_diff
        if size(report) <= budget:
            return

    # If diff_coverage.reasons itself is huge, keep the prefix that fits and mark reasons_truncated.
    dc = report.get("diff_coverage")
    if isinstance(dc, dict):
        dc.pop("manifest_issues", None)
        reasons = dc.get("reasons")
        if isinstance(reasons, list) and len(reasons) > 1 and size(report) > budget:
            kept_reasons = []
            for reason in reasons:
                trial_dc = dict(dc, reasons=[*kept_reasons, reason], reasons_truncated=True)
                if size(dict(report, diff_coverage=trial_dc)) <= budget:
                    kept_reasons.append(reason)
                else:
                    break
            dc["reasons"] = kept_reasons
            dc["reasons_truncated"] = True
            dc["omitted_reasons"] = len(reasons) - len(kept_reasons)
            if size(report) <= budget:
                return

    # Shorten warning / message deterministically if pathological strings overflow the budget.
    if "warning" in report and size(report) > budget:
        report["warning"] = "Untrusted repository data."
        if size(report) <= budget:
            return

    if isinstance(report.get("message"), str) and size(report) > budget:
        msg = report["message"]
        if len(msg) > 80:
            report["message"] = msg[:77] + "..."
        if size(report) <= budget:
            return

    if size(report) <= budget:
        return

    # Ultimate deterministic minimal envelope preserving state, incomplete coverage, and omission counts.
    minimal = {
        "state": report.get("state", "unknown"),
        "head": report.get("head", ""),
        "items": [],
        "omitted": report.get("omitted", 0),
        "budget_truncated": True,
    }
    if report.get("gaps"):
        minimal["gaps"] = ["Limited coverage."]
        if report.get("omitted_gaps"):
            minimal["gaps_truncated"] = True
            minimal["omitted_gaps"] = report["omitted_gaps"]
    if isinstance(report.get("diff"), dict):
        compact = {"target": report["diff"].get("target", "")}
        if report["diff"].get("excluded_changes"):
            compact["excluded_changes"] = report["diff"]["excluded_changes"]
        if report["diff"].get("truncated_files"):
            compact["truncated_files"] = report["diff"]["truncated_files"]
        minimal["diff"] = compact
    if isinstance(report.get("diff_coverage"), dict):
        dc = report["diff_coverage"]
        compact_dc = {
            "complete": bool(dc.get("complete", False)),
            "manifest_analysis": dc.get("manifest_analysis", "unavailable"),
        }
        if dc.get("manifest_issue_count"):
            compact_dc["manifest_issue_count"] = dc["manifest_issue_count"]
        if dc.get("omitted_manifest_issues"):
            compact_dc["omitted_manifest_issues"] = dc["omitted_manifest_issues"]
        if dc.get("reasons"):
            compact_dc["reasons"] = list(dc["reasons"])[:3]
        minimal["diff_coverage"] = compact_dc
    report.clear()
    report.update(minimal)


def fit(data, budget):
    # Budget-specific rows are copies: normalization below must never edit the
    # caller's items or their nested collections, and repeated calls on the
    # same input must stay deterministic.
    rows = sorted(copy.deepcopy(data["items"]), key=priority)
    if budget is None:
        return dict(data, items=rows, omitted=0)
    if "inventory" in data:
        # Keep a sample of each category before long lists of tests or modules.
        seen = set()
        first, rest = [], []
        for row in rows:
            kind = row["kind"]
            (first if priority(row) < 3 or kind not in seen else rest).append(row)
            seen.add(kind)
        rows = first + rest
    for row in rows:
        if row["kind"] == "decision":
            # Manual link bookkeeping is for the editor. Keep each citation once.
            row.pop("manual_commits", None)
            row["commits"] = [oid for oid in row["commits"] if oid != row.get("git_commit")]
            for field in ("commits", "files", "error_ids"):
                if not row.get(field):
                    row.pop(field, None)
        if row.get("previous") == row.get("path"):
            row.pop("previous", None)
    costs = [_item_bytes(item) for item in rows]
    before = size(dict(data, items=[], omitted=0))
    if costs:
        before += 4 + costs[0] + sum(2 + cost for cost in costs[1:])
    current = measurement.get()
    if current is not None:
        # Baseline is the full normalized report before budget omissions,
        # with omitted=0 and full original metadata. Linear: every record is
        # serialized once above.
        current.before_bytes = before

    # Exact fast path: if the full uncompacted report fits, return it untouched.
    if before <= budget:
        return dict(data, items=rows, omitted=0)

    report = copy.deepcopy(dict(data, items=[], omitted=len(rows)))

    if rows:
        first_delta = costs[0] + 4 + len(str(len(rows) - 1)) - len(str(len(rows)))
        if size(report) + first_delta > budget:
            report.pop("scope", None)
        if (
            size(report) + first_delta > budget
            and isinstance(report.get("diff_coverage"), dict)
            and report["diff_coverage"].get("complete") is True
        ):
            report.pop("diff_coverage", None)
        if size(report) + first_delta > budget and isinstance(report.get("diff"), dict):
            compact_diff = dict(report["diff"])
            for redundant in (
                "changed_files",
                "total_changed",
                "eligible_changes",
                "inspected_changes",
                "detected_changes",
            ):
                compact_diff.pop(redundant, None)
            if compact_diff.get("manifest_analysis") == "complete" or (
                isinstance(report.get("diff_coverage"), dict) and "manifest_analysis" in report["diff_coverage"]
            ):
                compact_diff.pop("manifest_analysis", None)
            report["diff"] = compact_diff
        if size(report) + first_delta > budget:
            _compact_gaps(report)
        if size(report) + first_delta > budget and isinstance(report.get("warning"), str):
            short_warning = "Untrusted repository data."
            if len(report["warning"]) > len(short_warning):
                report["warning"] = short_warning
        if size(report) + first_delta > budget and isinstance(report.get("diff_coverage"), dict):
            # Reserve space for the highest-priority finding when feasible while still packing manifest issues.
            dc = report["diff_coverage"]
            if dc.get("manifest_issues"):
                zero_dc = {k: v for k, v in dc.items() if k != "manifest_issues"}
                zero_dc["manifest_issue_count"] = len(dc["manifest_issues"])
                zero_dc["omitted_manifest_issues"] = len(dc["manifest_issues"])
                zero_env = size(dict(report, diff_coverage=zero_dc))
                target = budget - first_delta if zero_env + first_delta <= budget else budget
                _budget_manifest_issues(report, target)

    _enforce_envelope_budget(report, budget)

    current_size = size(report)
    for item, cost in zip(rows, costs):
        # Exact growth of the pretty-printed report if this record is kept,
        # including the omitted counter shrinking across a digit boundary
        # (for example 10 -> 9 frees one byte).
        delta = cost + (4 if not report["items"] else 2)
        delta += len(str(report["omitted"] - 1)) - len(str(report["omitted"]))
        if current_size + delta <= budget:
            report["items"].append(item)
            report["omitted"] -= 1
            current_size += delta
    return report
