#!/usr/bin/env python3
"""Parse scientific paper (PDF/Markdown/TXT/JSON) into a section-aligned skeleton
with numbered paragraph anchors (para_id, page, section) for structured note-taking.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


ILLEGAL_XML_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
SECTION_RE = re.compile(
    r"^(?:#{1,4}\s+\S+|(?:\d+(?:\.\d+){0,3}\.?|[IVXLCDM]+\.)\s+[A-Z\u4e00-\u9fff]\S*|(?:Abstract|Introduction|Methods?|Experiments?|Results?|Discussion|Conclusion|Limitations?|References|Appendix)\s*[:.]?\s*$)",
    re.IGNORECASE,
)
LIMIT_CUE_RE = re.compile(r"\b(limitation|drawback|assumption|constraint|only\s+valid|fail(?:s|ed)?|degrades?|outside\s+(?:the\s+)?\S+\s+domain|however|although|caveat|future\s+work|scope)\b|(局限|限制|前提|假设|适用条件|不足)", re.IGNORECASE)
QUANT_CUE_RE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:%|eV|ms|s|Hz|nm|mm|cm|kg|K|°C|BLEU|F1|AUC|RMSE|MAE)\b", re.IGNORECASE)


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


def _load_paragraphs(path: Path) -> Tuple[List[Dict[str, Any]], str, List[Dict[str, Any]]]:
    anomalies: List[Dict[str, Any]] = []
    suf = path.suffix.lower()
    if suf == ".pdf":
        if importlib.util.find_spec("pymupdf") is not None or importlib.util.find_spec("fitz") is not None:
            try:
                import pymupdf as fitz  # type: ignore
            except ImportError:
                import fitz  # type: ignore

            doc = fitz.open(str(path))
            if doc.is_encrypted and not doc.authenticate(""):
                raise PermissionError("PDF is password-encrypted.")
            out = []
            for pno in range(len(doc)):
                page = doc[pno]
                blks = [b for b in page.get_text("blocks", sort=True) if len(b) >= 7 and b[6] == 0]
                if not blks:
                    anomalies.append({"type": "scanned_or_empty_page", "page": pno + 1})
                w_pg = float(page.rect.width)
                rot_mat = page.rotation_matrix if page.rotation % 360 != 0 else None
                for b in blks:
                    r = fitz.Rect(b[:4])
                    if rot_mat is not None:
                        r = r * rot_mat
                    if (r.y1 - r.y0) > 2.5 * max(1.0, r.x1 - r.x0) and (r.x1 <= 0.09 * w_pg or r.x0 >= 0.91 * w_pg):
                        continue
                    t = re.sub(r"\s+", " ", (b[4] or "").replace("-\n", "").replace("\n", " ")).strip()
                    if t:
                        out.append({"page": pno + 1, "text": t})
            doc.close()
            return out, "fitz", anomalies
        if shutil.which("pdftotext"):
            proc = subprocess.run(["pdftotext", "-bbox-layout", "-enc", "UTF-8", str(path), "-"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
            if proc.returncode != 0:
                if "encrypted" in (proc.stderr or "").lower():
                    raise PermissionError(proc.stderr)
                raise RuntimeError(proc.stderr)
            root = ET.fromstring(ILLEGAL_XML_RE.sub("", proc.stdout))
            out = []
            for pno, pg in enumerate((e for e in root.iter() if e.tag.rsplit("}", 1)[-1] == "page"), 1):
                pg_cnt = 0
                for blk in pg.iter():
                    if blk.tag.rsplit("}", 1)[-1] != "block":
                        continue
                    lines_t = []
                    for ln in blk:
                        if ln.tag.rsplit("}", 1)[-1] == "line":
                            ws = ["".join(w.itertext()).strip() for w in ln if w.tag.rsplit("}", 1)[-1] == "word"]
                            if ws:
                                lines_t.append(" ".join(ws))
                    if not lines_t:
                        continue
                    txt = lines_t[0]
                    for nxt in lines_t[1:]:
                        if txt.endswith("-") and len(txt) >= 2 and txt[-2].isalpha() and nxt[0].islower():
                            txt = txt[:-1] + nxt
                        else:
                            txt += " " + nxt
                    txt = re.sub(r"\s+", " ", txt).strip()
                    by0 = float(blk.attrib.get("yMin", "0"))
                    by1 = float(blk.attrib.get("yMax", "0"))
                    ph = float(pg.attrib.get("height", "792"))
                    if txt and not ((by0 <= 0.08 * ph or by1 >= 0.92 * ph) and re.match(r"^(?:-?\s*\d{1,4}\s*-?|page\s+\d+(?:\s+of\s+\d+)?)$", txt, re.I)):
                        out.append({"page": pno, "text": txt})
                        pg_cnt += 1
                if pg_cnt == 0:
                    anomalies.append({"type": "scanned_or_empty_page", "page": pno})
            return out, "pdftotext_bbox", anomalies
        raise RuntimeError("No PDF text backend available.")

    if suf == ".docx":
        with zipfile.ZipFile(path) as zf:
            if "word/document.xml" not in zf.namelist():
                return [], "docx_xml", anomalies
            root = ET.fromstring(zf.read("word/document.xml"))
        out = []
        for p_el in root.iter():
            if p_el.tag.rsplit("}", 1)[-1] == "p":
                t = "".join(x.text or "" for x in p_el.iter() if x.tag.rsplit("}", 1)[-1] == "t").strip()
                if t:
                    out.append({"page": None, "text": t})
        return out, "docx_xml", anomalies

    raw = path.read_text(encoding="utf-8", errors="replace")
    if suf == ".json":
        data = json.loads(raw)
        if isinstance(data, dict) and not (data.get("paragraphs") or data.get("blocks")):
            out = []
            for tk in ("paper", "manuscript", "text", "document", "content", "body", "abstract", "prompt"):
                v = data.get(tk)
                if isinstance(v, str) and v.strip():
                    for c in re.split(r"\r?\n\s*\r?\n", v.strip()):
                        if c.strip():
                            out.append({"page": None, "section": tk, "text": re.sub(r"\s*\r?\n\s*", " ", c).strip()})
            if out:
                return out, "json", anomalies
        items = data if isinstance(data, list) else data.get("paragraphs") or data.get("blocks") or []
        out = []
        for it in items:
            if isinstance(it, str) and it.strip():
                out.append({"page": None, "text": it.strip()})
            elif isinstance(it, dict) and str(it.get("text", "")).strip():
                out.append({"page": it.get("page"), "section": it.get("section"), "text": str(it["text"]).strip()})
        return out, "json", anomalies

    chunks = re.split(r"\r?\n\s*\r?\n", raw.strip())
    return [{"page": None, "text": re.sub(r"\s*\r?\n\s*", " ", c).strip()} for c in chunks if c.strip()], "plain_text", anomalies


def _resolve_input_source(input_path: Path) -> Optional[Path]:
    if input_path.is_file():
        return input_path
    if input_path.is_dir():
        for ext in (".pdf", ".docx", ".md", ".txt", ".tex", ".json"):
            cands = sorted(p for p in input_path.rglob(f"*{ext}") if p.is_file() and p.name not in ("case.json", "task.md", "resources.yaml"))
            if cands:
                return cands[0]
        if (input_path / "case.json").is_file():
            ps, _, _ = _load_paragraphs(input_path / "case.json")
            if ps:
                return input_path / "case.json"
        if (input_path / "task.md").is_file():
            return input_path / "task.md"
    return None


def build_section_skeleton(input_path: Path) -> Dict[str, Any]:
    resolved = _resolve_input_source(input_path)
    if resolved is None:
        return {"status": "missing_file", "error": f"File not found: {input_path}"}
    input_path = resolved
    try:
        raw_paras, backend, anomalies = _load_paragraphs(input_path)
    except PermissionError as exc:
        return {"status": "encrypted", "error": str(exc)}
    except Exception as exc:
        return {"status": "parse_failed", "error": str(exc)}

    sections: List[Dict[str, Any]] = []
    cur_sec_title = "Front Matter"
    cur_sec_paras: List[str] = []
    paragraphs: List[Dict[str, Any]] = []
    limitation_candidates: List[str] = []
    quantitative_candidates: List[str] = []

    def flush_sec() -> None:
        if cur_sec_paras or cur_sec_title != "Front Matter":
            sections.append({"section": cur_sec_title, "para_ids": list(cur_sec_paras), "paragraph_count": len(cur_sec_paras)})

    for idx, rp in enumerate(raw_paras, 1):
        txt = rp["text"]
        pid = f"P{idx:03d}"
        is_doc_title = (idx == 1 and txt.startswith("# ") and not re.match(r"^#\s*(?:\d+\.|Abstract|Introduction|Methods?|Results?|Conclusion|Limitations?|References|Appendix)\b", txt, re.I))
        is_heading = (not is_doc_title) and bool(SECTION_RE.match(txt) and len(txt.split()) <= 16)
        if is_heading:
            flush_sec()
            cur_sec_title = txt.lstrip("# ").strip()
            cur_sec_paras = []
        else:
            cur_sec_paras.append(pid)

        has_limit = bool(LIMIT_CUE_RE.search(txt))
        has_quant = bool(QUANT_CUE_RE.search(txt))
        if has_limit:
            limitation_candidates.append(pid)
        if has_quant:
            quantitative_candidates.append(pid)

        paragraphs.append({
            "para_id": pid,
            "page": rp.get("page"),
            "section": rp.get("section") or cur_sec_title,
            "is_heading": is_heading,
            "has_limitation_cue": has_limit,
            "has_quantitative_cue": has_quant,
            "text": txt,
        })
    flush_sec()

    return {
        "status": "ok" if not anomalies else "ok_with_anomalies",
        "source_file": str(input_path),
        "backend": backend,
        "anomalies": anomalies,
        "total_paragraphs": len(paragraphs),
        "section_outline": sections,
        "limitation_candidate_para_ids": limitation_candidates,
        "quantitative_candidate_para_ids": quantitative_candidates,
        "paragraphs": paragraphs,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build section-aligned reading skeleton and anchor index for structured notes.")
    parser.add_argument("input_file", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    res = build_section_skeleton(args.input_file)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    safe_print_json({"status": res.get("status"), "sections": len(res.get("section_outline", [])), "paragraphs": res.get("total_paragraphs", 0)})


if __name__ == "__main__":
    main()
