#!/usr/bin/env python3
"""Verify structured notes against source section skeleton, anchor provenance,
condition/limitation coverage, and /input/case.json output contract.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


VALID_STATUSES = {"success", "partial", "failed", "unable_to_determine", "refused"}
REQUIRED_CARD_SLOTS = ("research_question", "data", "methods_and_conditions", "key_findings", "limitations")


def configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:
                pass


def safe_print_json(obj: Any) -> None:
    configure_utf8_stdio()
    try:
        sys.stdout.write(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")
    except UnicodeEncodeError:
        sys.stdout.write(json.dumps(obj, ensure_ascii=True, indent=2) + "\n")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\u4e00-\u9fff.%±≤≥≈≠]+", " ", s)).strip().lower()


def _extract_contract_keys(case_data: Dict[str, Any]) -> List[str]:
    oc = case_data.get("output_contract")
    if isinstance(oc, dict):
        for k in ("required", "required_fields", "fields"):
            if isinstance(oc.get(k), list):
                return [str(x) for x in oc[k]]
        if isinstance(oc.get("properties"), dict):
            return [str(x) for x in oc["properties"].keys()]
        return [str(x) for x in oc.keys() if str(x) not in {"type", "format", "description", "title"}]
    if isinstance(oc, list):
        return [str(x) for x in oc]
    return []


def verify_notes(result_path: Path, skeleton_path: Optional[Path] = None, case_path: Optional[Path] = None, strict: bool = False) -> Dict[str, Any]:
    errors: List[str] = []
    warnings: List[str] = []

    if not result_path.is_file():
        return {"valid": False, "error_count": 1, "errors": [f"Missing result file: {result_path}"], "warnings": []}

    try:
        res = json.loads(result_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"valid": False, "error_count": 1, "errors": [f"Invalid UTF-8 JSON: {exc}"], "warnings": []}

    if not isinstance(res, dict):
        return {"valid": False, "error_count": 1, "errors": ["Root must be JSON object."], "warnings": []}

    req_keys: List[str] = []
    if case_path and case_path.is_file():
        cdata = json.loads(case_path.read_text(encoding="utf-8"))
        if cdata.get("case_id") and res.get("case_id") != cdata["case_id"]:
            errors.append(f"case_id mismatch: expected {cdata['case_id']!r}, got {res.get('case_id')!r}")
        req_keys = _extract_contract_keys(cdata)
        for k in req_keys:
            if k not in res:
                errors.append(f"Missing output_contract field: {k!r}")

    if not res.get("case_id"):
        errors.append("Missing 'case_id'.")
    status = res.get("status")
    if status not in VALID_STATUSES:
        errors.append(f"Invalid status: {status!r}")
    if not any(k in res for k in ("uncertainty", "uncertainties", "limitations", "unreported")):
        if not req_keys or any(k in req_keys for k in ("uncertainty", "uncertainties", "limitations", "unreported")):
            errors.append("Missing honesty/uncertainty field.")
        else:
            warnings.append("Recommended adding an explicit 'uncertainty' field.")

    enforce_default_schema = strict or (not req_keys) or bool(set(req_keys) & {"paper_card", "section_notes", "knowledge_items"})

    # Check paper card completeness
    card = res.get("paper_card") or {}
    if isinstance(card, dict) and card:
        for slot in REQUIRED_CARD_SLOTS:
            if slot not in card:
                warnings.append(f"paper_card missing recommended slot: {slot!r}")
    elif "paper_card" in res:
        errors.append("paper_card is empty or non-dict.")

    # Load source skeleton for anchor and section alignment checks
    para_map: Dict[str, Dict[str, Any]] = {}
    expected_sections: List[str] = []
    if skeleton_path and skeleton_path.is_file():
        skel = json.loads(skeleton_path.read_text(encoding="utf-8"))
        for p in skel.get("paragraphs", []):
            para_map[p["para_id"]] = p
        exempt = {"front matter", "references", "bibliography", "参考文献", "appendix"}
        expected_sections = [
            s["section"] for s in skel.get("section_outline", [])
            if s.get("paragraph_count", 0) > 0 and s["section"].strip().lower() not in exempt
        ]

    # Check section_notes alignment (tolerant of numbering/punctuation differences like "1 Introduction" vs "1. Introduction")
    def _sec_key(title: str) -> str:
        return re.sub(r"^(?:\d+(?:\.\d+)*|[ivxlcdm]+)\s+", "", _norm(title), flags=re.I).strip()

    sec_notes = res.get("section_notes") or []
    covered_raw = [str(sn.get("section", "")) for sn in sec_notes if isinstance(sn, dict)]
    covered_norm = {_norm(c) for c in covered_raw if c} | {_sec_key(c) for c in covered_raw if c}
    if expected_sections:
        missing_secs = [s for s in expected_sections if _norm(s) not in covered_norm and _sec_key(s) not in covered_norm]
        if missing_secs and status == "success":
            (errors if enforce_default_schema else warnings).append(f"Section notes omit non-empty source sections: {missing_secs}")
        elif missing_secs:
            warnings.append(f"Section notes partial; missing sections: {missing_secs}")

    # Verify anchors anywhere in result
    anchors_checked = 0
    unanchored_items: List[str] = []

    def check_anchors(obj: Any, path: str = "$") -> None:
        nonlocal anchors_checked
        if isinstance(obj, dict):
            if "para_id" in obj and isinstance(obj["para_id"], str):
                anchors_checked += 1
                pid = obj["para_id"]
                if para_map and pid not in para_map:
                    errors.append(f"{path}.para_id={pid!r} does not exist in source skeleton")
                elif para_map and isinstance(obj.get("quote"), str) and len(obj["quote"].strip()) >= 10:
                    nq = _norm(obj["quote"])
                    if nq and nq not in _norm(para_map[pid]["text"]):
                        warnings.append(f"{path}: quote not matched verbatim inside {pid}: {obj['quote'][:80]!r}")
            for k, v in obj.items():
                check_anchors(v, f"{path}.{k}")
        elif isinstance(obj, list):
            for idx, it in enumerate(obj):
                if isinstance(it, dict) and path in ("$.section_notes", "$.knowledge_items"):
                    has_anc = bool(it.get("anchors") or it.get("para_id") or it.get("evidence"))
                    if not has_anc:
                        unanchored_items.append(f"{path}[{idx}]")
                check_anchors(it, f"{path}[{idx}]")

    check_anchors(res)
    if unanchored_items:
        errors.append(f"Notes/knowledge items lack source anchors: {unanchored_items}")
    if anchors_checked == 0 and status in ("success", "partial"):
        warnings.append("No para_id anchors verified in result.")

    return {
        "valid": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "anchors_checked": anchors_checked,
        "errors": errors,
        "warnings": warnings,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify section-aligned notes, paper card, knowledge items, and anchors.")
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--skeleton", type=Path, default=None)
    parser.add_argument("--case", type=Path, default=None)
    parser.add_argument("--strict", action="store_true", help="Enforce strict default schema checks even under custom contracts.")
    args = parser.parse_args()

    rep = verify_notes(args.result, skeleton_path=args.skeleton, case_path=args.case, strict=args.strict)
    safe_print_json(rep)
    if not rep["valid"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
