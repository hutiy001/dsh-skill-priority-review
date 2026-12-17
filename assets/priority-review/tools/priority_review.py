#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""优先审查符合性评判工具 priority_review.py

依据：
  《专利优先审查管理办法》（2026-07-28 国家知识产权局令第85号，2026-09-01 施行）
  《绿色技术专利分类体系》（IPC 2023 参照）
  《战略性新兴产业分类与国际专利分类参照关系表（2021）（试行）》（IPC 2020.01）
  《关键数字技术专利分类体系（2023）》（IPC 2022）

设计原则：
  1. 只做“可机械判定”的部分：IPC 与三张分类表的匹配、排除式、关键词命中、办法条款的形式校验。
  2. 不可机械判定的部分（创新价值、转化运用前景、是否属于“新兴产业和未来产业”的实质认定）
     一律标注“需人工/大模型判断”，不得由脚本给出确定性结论。
  3. 证据强度分级、不夸大：IPC 命中“部分涉及”或仅关键词命中都是弱证据。
  4. 缺信息必须报错或标“未核实”，绝不用默认值糊弄。

子命令：
  tables   列出三张表的分类体系与统计
  lookup   按分类号/名称查表内条目
  match    对给定专利文本做分类表匹配
  judge    做完整的优先审查符合性评判

用法示例：
  python priority_review.py tables
  python priority_review.py lookup --table digital --code 4.1.2
  python priority_review.py match --case 申请文件.docx --ipc "H04L9/40"
  python priority_review.py judge --case 申请文件.docx --ipc "H04L9/40" --type 发明 --stage 实审未处理 \
      --grounds 1 --recommended yes --electronic yes --applicants-agree yes
  python priority_review.py judge --case 申请文件.txt --ipc "G06F9/00" --type 实用新型 --stage 未审查 \
      --json out.json --md out.md
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE.parent / "data"

TABLE_FILES = {
    "green": "green.json",
    "strategic": "strategic.json",
    "digital": "digital.json",
}

GREEN_TOP = {
    "1": "化石能源降碳", "2": "清洁能源", "3": "储能", "4": "节能节水",
    "5": "温室气体捕集利用封存", "6": "循环利用", "7": "环保材料",
    "8": "污染控制与治理", "9": "绿色交通", "10": "绿色农业/林业",
    "11": "绿色建筑", "12": "绿色管理和设计",
}
DIGITAL_TOP = {
    "一": "人工智能", "二": "高端芯片", "三": "量子信息", "四": "物联网",
    "五": "区块链", "六": "工业互联网", "七": "元宇宙",
}
DIGITAL_FIELD_ORDINAL = {
    "人工智能": "（一）人工智能技术专利分类体系表",
    "高端芯片": "（二）高端芯片技术专利分类体系表",
    "量子信息": "（三）量子信息技术专利分类体系表",
    "物联网": "（四）物联网技术专利分类体系表",
    "区块链": "（五）区块链技术专利分类体系表",
    "工业互联网": "（六）工业互联网技术专利分类体系",
    "元宇宙": "（七）元宇宙技术专利分类体系",
}
STRATEGIC_TOP = {
    "1": "新一代信息技术产业", "2": "高端装备制造产业", "3": "新材料产业",
    "4": "生物产业", "5": "新能源汽车产业", "6": "新能源产业",
    "7": "节能环保产业", "8": "数字创意产业", "9": "相关服务业",
}
STRATEGIC_SCOPE = "新一代信息技术产业、高端装备制造产业、新材料产业、生物产业、新能源汽车产业、新能源产业、节能环保产业、数字创意产业、相关服务业等 9 大战略性新兴产业领域以及脑科学、量子信息和区块链等关键核心技术领域"

# ---------------------------------------------------------------------------
# IPC expression parsing
# ---------------------------------------------------------------------------

# A code token: section letter + 2 digits + optional subclass letter
# + optional (main group digits) + optional (/subgroup digits) + optional '*'
TOKEN_RE = re.compile(r"[A-H]\d{2}[A-Z]?(?:\d+/\d+|\d+)?\*?")
# A pure IPC code for the published code (no '*')
CODE_RE = re.compile(r"^[A-H]\d{2}[A-Z]?(?:\d+/\d+)?$")


def is_valid_ipc(code: str) -> bool:
    """Loose IPC sanity check on a published code (e.g. G06F9/455, H04L9/40)."""
    if not code:
        return False
    return bool(CODE_RE.match(code)) or bool(re.match(r"^[A-H]\d{2}[A-Z]$", code))


def norm_code(code: str) -> str:
    """Normalize a published IPC code: uppercase, no spaces."""
    c = re.sub(r"\s+", "", str(code)).upper()
    return c


def split_group(code: str):
    """Return (base_without_slash, main_int, sub_int or None)."""
    c = norm_code(code).rstrip("*")
    if "/" in c:
        grp, sub = c.split("/", 1)
    else:
        grp, sub = c, None
    m = re.match(r"^([A-H]\d{2}[A-Z]?)(\d*)$", grp)
    if not m:
        return grp, None, None
    base, main = m.group(1), m.group(2)
    return base, int(main) if main else None, int(sub) if sub else None


def code_matches_tok(tok: str, code: str) -> bool:
    """Does a published IPC `code` match a table token `tok`?

    Rules (consistent with the three tables' notes):
      - token with '*' : the token level and everything below it.
          * class-level token (e.g. "G06F*"): code starts with "G06F"
          * group-level token (e.g. "G06F9*"): code's base starts with "G06F9"
            and the next char after the main number is NOT a digit (so
            G06F9* does not swallow G06F90/00; it does match G06F9/455)
          * subgroup token with '*' (rare): prefix with the same guard
      - token without '*' : exact code match, or code is a lower subgroup
        of the token group (same base, same main number, token group < code group)
    """
    t = tok.rstrip("*")
    star = tok.endswith("*")
    c = norm_code(code)
    if not c:
        return False
    # exact
    if c == t:
        return True
    tb, tmain, tsub = split_group(t)
    cb, cmain, csub = split_group(c)
    if tb is None or cb is None:
        return c.startswith(t) if (star or len(t) <= 4) else False
    # class / subclass level token (no main number):
    #   'B03' (3 chars) = section+class; covers the whole class.
    #   'H02B' (4 chars, 小类) without '/' = the whole subclass (e.g. F02B, H02B, H02J).
    #   with '*' the same, prefix match.
    if tmain is None:
        if len(tb) == 3:
            return c.startswith(tb)
        if len(tb) == 4:
            if c == tb:
                return True
            return c.startswith(tb) and (len(c) == 4 or c[4].isdigit())
        return c.startswith(tb)
    if cb != tb:
        return False
    if star:
        if cmain != tmain:
            return False
        if tsub is None:
            # 大组级 '*'：该大组及其下所有小组
            return True
        # 小组级 '*'（罕见）：该小组本身及更深小组
        if csub is None:
            return False
        cs, ts = str(csub), str(tsub)
        return cs == ts or (cs.startswith(ts) and len(cs) > len(ts))
    # token without star
    if tsub is None:
        # token is a main group written without "/00" e.g. G06F9 : accept itself and its subgroups
        return cmain == tmain
    # token is a subgroup: exact only (or deeper subgroups under it)
    if cmain != tmain:
        return False
    if csub == tsub:
        return True
    if csub is not None and tsub is not None:
        # deeper subgroup: csub's leading digits equal tsub and longer
        cs, ts = str(csub), str(tsub)
        return cs.startswith(ts) and len(cs) > len(ts)
    return False


class Expr:
    """Parsed IPC expression: list of (include_tokens, exclude_tokens) groups."""

    def __init__(self, segments):
        # segments: [{'scope':..., 'ipc': '...'}]
        self.groups = []  # list of dict(scope, includes=[tok], excludes=[tok])
        for seg in segments or []:
            scope = seg.get("scope", "") or ""
            raw = seg.get("ipc", "") or ""
            for inc, exc in _parse_ipc_expr(raw):
                self.groups.append({"scope": scope, "includes": inc, "excludes": exc})

    def match(self, ipc_list):
        """Return list of hits: dict(scope, matched_tok, code, excluded?)."""
        hits = []
        for g in self.groups:
            for code in ipc_list:
                matched = None
                for tok in g["includes"]:
                    if code_matches_tok(tok, code):
                        matched = tok
                        break
                if matched is None:
                    continue
                # excluded?
                excl = None
                for etok in g["excludes"]:
                    if code_matches_tok(etok, code):
                        excl = etok
                        break
                hits.append({
                    "scope": g["scope"], "token": matched, "code": code,
                    "excluded": bool(excl), "exclude_token": excl,
                })
        return hits


def _parse_ipc_expr(raw: str):
    """Parse an IPC cell text into [(includes, excludes)] groups.

    Understands:
      - separators , ， ; 、
      - '不含...' inside parentheses after a token
      - '(NOT:...)' / '(X NOT Y)' / 'X NOT Y' where Y is excluded from X
      - fused tokens without separators, e.g. 'F22B35/12F01K25/10'
    """
    s = re.sub(r"\s+", "", raw)
    if not s:
        return []
    # remove wrapper parens that are not NOT groups
    # Strategy: scan the string, extract tokens with their exclude-expressions.
    # First, split into top-level chunks by separators outside parentheses.
    chunks = []
    depth = 0
    cur = []
    i = 0
    seps = ",;、，；"
    while i < len(s):
        ch = s[i]
        if ch in "(（":
            depth += 1
            cur.append(ch)
        elif ch in ")）":
            depth = max(0, depth - 1)
            cur.append(ch)
        elif ch in seps and depth == 0:
            chunks.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
        i += 1
    if cur:
        chunks.append("".join(cur))

    groups = []
    for ch in chunks:
        if not ch:
            continue
        includes, excludes = [], []
        # 1) 'XNOTY' or 'XNOT(Y OR Z)' form
        m = re.match(r"^(.*?)NOT(.*)$", ch)
        if m:
            left = m.group(1)
            right = m.group(2)
            # left may be wrapped in parens: '(X' -> strip
            left = left.strip("()（）")
            right = right.strip("()（）")
            lt = TOKEN_RE.findall(left)
            rt = TOKEN_RE.findall(right)
            # the include is the last token of left (or all tokens of left)
            inc = lt[-1] if lt else None
            if inc:
                includes.append(inc)
                excludes.extend(rt)
                groups.append((includes, excludes))
                continue
        # 2) normal: tokens + optional '(不含...)' after a token
        # tokenize positions
        pos = 0
        while pos < len(ch):
            m = TOKEN_RE.search(ch, pos)
            if not m:
                break
            tok = m.group(0)
            end = m.end()
            # look ahead for 不含/不含 in parens
            rest = ch[end:]
            nm = re.match(r"[(（]不含([^)）]*)[)）]", rest)
            if nm:
                excl_toks = TOKEN_RE.findall(nm.group(1))
                groups.append(([tok], excl_toks))
                pos = end + nm.end()
            else:
                groups.append(([tok], []))
                pos = end
    # merge consecutive pure includes into one group (same scope)
    return groups


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def _load_json(name):
    path = DATA_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"数据文件缺失：{path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


_CACHE = {}


def load_table(name):
    if name not in _CACHE:
        _CACHE[name] = _load_json(TABLE_FILES[name])
    return _CACHE[name]


def _norm_name(s):
    """Normalize entry names: remove all whitespace (PDF extraction inserts spaces in Chinese)."""
    return re.sub(r"\s+", "", s or "")


def build_entries():
    """Return a list of unified entries with parsed Expr."""
    out = []
    g = load_table("green")["entries"]
    for e in g:
        segs = e.get("segments") or ([{"scope": e.get("scope", ""), "ipc": e.get("ipc", "")}] if e.get("ipc") else [])
        out.append({
            "table": "green", "table_label": "绿色技术专利分类体系",
            "code": e["code"], "name": _norm_name(e["name"]),
            "top": GREEN_TOP.get(e["code"].split(".")[0], ""),
            "ipc_raw": e.get("ipc", ""), "keywords_raw": e.get("keywords", ""),
            "keywords": [], "scope": e.get("scope", ""),
            "expr": Expr(segs),
            "page": e.get("page"),
        })
    s = load_table("strategic")["entries"]
    for e in s:
        segs = [{"scope": "", "ipc": e.get("ipc", "")}] if e.get("ipc") else []
        out.append({
            "table": "strategic", "table_label": "战略性新兴产业分类与国际专利分类参照关系表（2021）（试行）",
            "code": e["code"] if "." in e["code"] else e["code"],
            "name": _norm_name(e.get("name", "")),
            "top": STRATEGIC_TOP.get(e["code"].split(".")[0], ""),
            "ipc_raw": e.get("ipc", ""), "keywords_raw": e.get("keywords", ""),
            "keywords": _split_keywords(e.get("keywords", ""), "strategic"),
            "scope": "", "expr": Expr(segs), "page": e.get("page"),
        })
    d = load_table("digital")["entries"]
    for e in d:
        segs = [{"scope": "", "ipc": e.get("ipc", "")}] if e.get("ipc") else []
        out.append({
            "table": "digital", "table_label": "关键数字技术专利分类体系（2023）",
            "code": e["code"], "name": _norm_name(e.get("name", "")),
            "top": e.get("field", ""),
            "ipc_raw": e.get("ipc", ""), "keywords_raw": e.get("keywords", ""),
            "keywords": _split_keywords(e.get("keywords", ""), "digital"),
            "scope": "", "expr": Expr(segs), "page": e.get("page"),
        })
    return out


def _split_keywords(raw, kind):
    """Split a keyword cell into normalized keyword strings.

    green: 附件2“绿色技术关键词”检索式列，不是可逐词命中的关键词——返回 []（仅作展示）。
    digital: 顿号分隔的短语（如 “智能芯片、AI芯片、…等”）。
    strategic: 关键词概述多为描述性长句，只作辅助，不做机械命中判定（返回 []）。
    """
    if not raw or kind != "digital":
        return []
    s = re.sub(r"\s+", "", raw)
    s = re.sub(r"[等]+$", "", s)
    parts = re.split(r"[、，,；;。]", s)
    out = []
    for p in parts:
        p = p.strip().strip("等")
        if not p:
            continue
        if p not in out:
            out.append(p)
    return out


# ---------------------------------------------------------------------------
# Patent text extraction
# ---------------------------------------------------------------------------

IPC_LINE_RE = re.compile(r"(?:IPC|国际专利分类号?|分类号)\s*[:：]?\s*([A-H]\d{2}[A-Z]?(?:\d+/\d+)?(?:\s*[,，、;；\s]\s*[A-H]\d{2}[A-Z]?(?:\d+/\d+)?)*)")


def read_patent_file(path: str) -> str:
    """Read .docx / .pdf / .txt / .md into plain text."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"文件不存在：{path}")
    suf = p.suffix.lower()
    if suf == ".docx":
        try:
            import docx
        except ImportError as e:
            raise RuntimeError("读取 .docx 需要 python-docx：pip install python-docx") from e
        doc = docx.Document(str(p))
        parts = [para.text for para in doc.paragraphs]
        for t in doc.tables:
            for row in t.rows:
                parts.append("\t".join(c.text for c in row.cells))
        return "\n".join(parts)
    if suf == ".pdf":
        try:
            import pymupdf
        except ImportError:
            try:
                import fitz as pymupdf  # type: ignore
            except ImportError as e:
                raise RuntimeError("读取 .pdf 需要 pymupdf：pip install pymupdf") from e
        doc = pymupdf.open(str(p))
        return "\n".join(page.get_text() for page in doc)
    return p.read_text(encoding="utf-8", errors="replace")


def extract_ipc_from_text(text: str):
    """Extract IPC codes only from lines explicitly labeling IPC/分类号. Returns (codes, labeled)."""
    found = []
    labeled = False
    for line in text.splitlines():
        if re.search(r"IPC|国际专利分类|分类号", line):
            for m in re.finditer(r"[A-H]\d{2}[A-Z]?(?:\d+/\d+)?", line):
                code = norm_code(m.group(0))
                if is_valid_ipc(code):
                    labeled = True
                    if code not in found:
                        found.append(code)
    return found, labeled


# ---------------------------------------------------------------------------
# Keyword / phrase matching
# ---------------------------------------------------------------------------

def _boundary_ok(text, start, end, kw):
    """For pure-ASCII keywords require no adjacent alnum."""
    if not re.fullmatch(r"[A-Za-z0-9+\-]+", kw):
        return True
    left = text[start - 1] if start > 0 else ""
    right = text[end] if end < len(text) else ""
    return not (left.isalnum() and left.isascii()) and not (right.isalnum() and right.isascii())


def find_keywords(text, keywords):
    """Case-insensitive search in whitespace-free text. Returns list of hits."""
    if not text or not keywords:
        return []
    norm_text = re.sub(r"\s+", "", text)
    low = norm_text.lower()
    hits = []
    for kw in keywords:
        k = re.sub(r"\s+", "", kw).lower()
        if not k or len(k) < 2:
            continue
        pos = 0
        cnt = 0
        first = None
        while True:
            i = low.find(k, pos)
            if i < 0:
                break
            if _boundary_ok(norm_text, i, i + len(k), k):
                cnt += 1
                if first is None:
                    first = norm_text[max(0, i - 12): i + len(k) + 12]
            pos = i + len(k)
        if cnt:
            hits.append({"keyword": kw, "count": cnt, "context": first})
    hits.sort(key=lambda h: (-h["count"], -len(h["keyword"])))
    return hits


# ---------------------------------------------------------------------------
# Matching
# ---------------------------------------------------------------------------

def run_match(entries, ipc_list, text):
    """Match IPC codes and keywords against all entries. Returns list of hit dicts."""
    results = []
    ipc_list = [norm_code(c) for c in ipc_list if c]
    for e in entries:
        if not e["ipc_raw"] and not e["keywords"]:
            continue  # category heading row
        ipc_hits = e["expr"].match(ipc_list) if ipc_list else []
        kw_hits = find_keywords(text, e["keywords"]) if e["keywords"] else []
        if not ipc_hits and not kw_hits:
            continue
        valid = [h for h in ipc_hits if not h["excluded"]]
        excluded = [h for h in ipc_hits if h["excluded"]]
        results.append({
            "table": e["table"], "table_label": e["table_label"],
            "code": e["code"], "name": e["name"], "top": e["top"],
            "ipc_raw": e["ipc_raw"], "keywords_raw": e["keywords_raw"],
            "ipc_hits": valid, "ipc_excluded": excluded,
            "keyword_hits": kw_hits,
            "grade": grade(e, valid, excluded, kw_hits),
        })
    results.sort(key=lambda r: (GRADE_ORDER.get(r["grade"], 9), r["table"], r["code"]))
    return results


GRADE_ORDER = {"A": 0, "B": 1, "C": 2, "X_excluded": 3}


def grade(entry, valid, excluded, kw_hits):
    """证据等级。

    green（分类表说明：全部涉及=该分类号下所有专利都涉及绿色技术；部分涉及=仅部分专利涉及）：
      A = 命中“全部涉及”分类号（统计口径上该IPC即属该绿色技术分支）
      B = 命中“部分涉及”分类号（仅是线索，须结合技术方案语义确认）
      X = 命中但被“不含”排除
    digital（说明：IPC 后加 * 表示该层级及以下；关键词概述是对分类的进一步限定）：
      A = IPC 命中且专利文本命中该分支关键词（双重校验）
      B = IPC 命中但未命中关键词（范围宽，必须语义再核）
      C = 仅关键词命中
      X = IPC 命中但被排除
    strategic：关键词概述多为描述性长句、不可机械命中，只以 IPC 为准：
      B = IPC 命中；X = 被“不含”排除
    """
    t = entry["table"]
    if t == "green":
        if valid:
            scopes = {h["scope"] for h in valid}
            return "A" if "全部涉及" in scopes else "B"
        if excluded:
            return "X_excluded"
        return "C"
    if t == "digital":
        if valid:
            return "A" if kw_hits else "B"
        if kw_hits:
            return "C"
        if excluded:
            return "X_excluded"
        return "C"
    # strategic
    if valid:
        return "B"
    if excluded:
        return "X_excluded"
    return "C"


# ---------------------------------------------------------------------------
# 办法条款校验
# ---------------------------------------------------------------------------

GROUND_NAMES = {
    1: "涉及新兴产业和未来产业，或者关键核心技术攻关",
    2: "涉及省级或者设区的市级人民政府重点鼓励的产业",
    3: "已经产业化实施或者已经做好产业化实施准备，或者有证据证明他人正在实施其发明创造",
    4: "相同主题首次在中国提出专利申请后，又向其他国家或者地区提出实质审查请求的该中国专利申请",
    5: "对国家利益或者公共利益具有重大意义的其他情形",
}

# 第4条适用案件类型
ARTICLE4_TYPES = {
    "发明": "（一）处于实质审查阶段且未作出首次处理的发明专利申请",
    "实用新型": "（二）实用新型和外观设计专利申请",
    "外观设计": "（二）实用新型和外观设计专利申请",
    "复审": "（三）发明、实用新型和外观设计专利申请的复审案件",
    "无效": "（四）发明、实用新型和外观设计专利的无效宣告案件",
}


def _tri(v):
    """'yes' / 'no' / None -> True / False / None"""
    if v is None:
        return None
    v = str(v).strip().lower()
    if v in ("yes", "y", "true", "1", "是"):
        return True
    if v in ("no", "n", "false", "0", "否"):
        return False
    return None


def check_case(facts):
    """Formal checks. Returns list of dict(item, status, detail).

    status: "ok" / "fail" / "unknown" / "na"
    """
    out = []

    # --- 第4条 适用范围 / 第2款 不适用 ---
    pre = _tri(facts.get("pre_review"))
    bila = _tri(facts.get("bilateral"))
    if pre or bila:
        out.append({"item": "第四条第二款：保护中心预审或双边协议快速审查",
                    "status": "na",
                    "detail": "已适用预审/双边协议快速审查的，按有关规定处理，不适用本办法。"})
    t = facts.get("type")
    if not t:
        out.append({"item": "第四条：案件类型", "status": "unknown", "detail": "未提供 --type（发明/实用新型/外观设计/复审/无效）"})
    elif t not in ARTICLE4_TYPES:
        out.append({"item": "第四条：案件类型", "status": "fail", "detail": f"未知类型 {t!r}，应为 发明/实用新型/外观设计/复审/无效"})
    else:
        if t == "发明":
            fa = _tri(facts.get("first_action"))
            if fa is True:
                out.append({"item": "第四条第（一）项：发明处于实审阶段且未作出首次处理", "status": "fail",
                            "detail": "审查员已发出通知书（已作出首次处理），不属于第（一）项。首次处理指审查员已开始审查并发出通知书。"})
            elif fa is False:
                out.append({"item": "第四条第（一）项：发明处于实审阶段且未作出首次处理", "status": "ok",
                            "detail": "尚未作出首次处理。"})
            else:
                out.append({"item": "第四条第（一）项：发明处于实审阶段且未作出首次处理", "status": "unknown",
                            "detail": "未提供 --first-action yes/no（是否已收到实审通知书/已作出首次处理）"})
        else:
            out.append({"item": "第四条：案件类型", "status": "ok", "detail": f"{t}：属于{ARTICLE4_TYPES[t]}。"})

    # --- 第8条 一般不予优先审查 ---
    checks8 = [
        ("divisional", "第八条第（一）项：分案申请且原申请已被准予加快审查"),
        ("same_day_utility", "第八条第（二）项：同日对同样的发明创造又申请实用新型"),
        ("already_accelerated", "第八条第（三）项：本审查程序内已被优先审查或其他加快审查"),
    ]
    for key, label in checks8:
        v = _tri(facts.get(key))
        if v is True:
            out.append({"item": label, "status": "fail", "detail": "命中排除情形：一般不予优先审查。"})
        elif v is False:
            out.append({"item": label, "status": "ok", "detail": "未命中。"})
        else:
            out.append({"item": label, "status": "unknown", "detail": f"未提供 --{key.replace('_', '-')} yes/no"})
    # 第8条(四) only for ground 4
    if facts.get("grounds") and 4 in facts["grounds"]:
        oa = _tri(facts.get("clearly_not_allowable"))
        if oa is True:
            out.append({"item": "第八条第（四）项：依第五条第（四）项请求，明显不具备授权前景", "status": "fail",
                        "detail": "命中排除情形。"})
        elif oa is False:
            out.append({"item": "第八条第（四）项：依第五条第（四）项请求，明显不具备授权前景", "status": "ok", "detail": "未命中。"})
        else:
            out.append({"item": "第八条第（四）项：依第五条第（四）项请求，明显不具备授权前景", "status": "unknown",
                        "detail": "未提供 --clearly-not-allowable yes/no"})

    # --- 第9条 全体申请人同意 ---
    n = facts.get("applicants_count")
    agree = _tri(facts.get("applicants_agree"))
    if n is not None and n > 1:
        if agree is True:
            out.append({"item": "第九条：全体申请人同意", "status": "ok", "detail": f"共 {n} 名申请人，已确认全体同意。"})
        else:
            out.append({"item": "第九条：全体申请人同意", "status": "fail" if agree is False else "unknown",
                        "detail": "申请人有两个以上的，应当经全体申请人同意；未确认。"})
    elif agree is True:
        out.append({"item": "第九条：全体申请人同意", "status": "ok", "detail": "已确认。"})
    else:
        out.append({"item": "第九条：全体申请人同意", "status": "na", "detail": "单一申请人（或未提供申请人数量），该条为多名申请人时的要求。"})

    # --- 第10条 电子申请 ---
    el = _tri(facts.get("electronic"))
    if el is True:
        out.append({"item": "第十条：符合要求的电子申请方式", "status": "ok", "detail": "已确认。"})
    elif el is False:
        out.append({"item": "第十条：符合要求的电子申请方式", "status": "fail", "detail": "应当采用符合要求的电子申请方式。"})
    else:
        out.append({"item": "第十条：符合要求的电子申请方式", "status": "unknown", "detail": "未提供 --electronic yes/no"})

    # --- 第11条 请求书 + 推荐意见 (第5条(四)除外) ---
    grounds = facts.get("grounds") or []
    if grounds and set(grounds) == {4}:
        out.append({"item": "第十一条：推荐意见", "status": "na",
                    "detail": "第（四）项情形除外，请求书无需签署推荐意见。"})
    else:
        rec = _tri(facts.get("recommended"))
        if rec is True:
            out.append({"item": "第十一条：国务院有关主管部门或省级知识产权局推荐意见", "status": "ok", "detail": "已确认。"})
        else:
            out.append({"item": "第十一条：国务院有关主管部门或省级知识产权局推荐意见",
                        "status": "fail" if rec is False else "unknown",
                        "detail": "除第（四）项外，请求书应由国务院有关主管部门或者省级知识产权局签署推荐意见。"})

    # --- 施行日期 ---
    if facts.get("request_date"):
        d = str(facts["request_date"])
        if d < "2026-09-01":
            out.append({"item": "施行日期", "status": "fail",
                        "detail": f"请求日 {d} 早于 2026-09-01，适用旧办法（2017 年令第 76 号）。"})
        else:
            out.append({"item": "施行日期", "status": "ok", "detail": f"请求日 {d}，适用 2026-09-01 施行的新办法。"})
    return out


def judge(facts, hits, ipc_list, text):
    """Produce the overall verdict and grounds assessment."""
    formal = check_case(facts)
    grounds = facts.get("grounds") or []
    strong = [h for h in hits if h["grade"] in ("A", "B")]
    weak = [h for h in hits if h["grade"] == "C"]

    # ---- ground support ----
    g_assess = {}
    for g in grounds:
        if g == 1:
            if strong:
                g_assess[g] = ("supported", f"三张分类表命中 {len(strong)} 条（A/B 级）；仍需人工认定技术方案是否属于“新兴产业和未来产业”或“关键核心技术攻关”的实质含义。")
            elif weak:
                g_assess[g] = ("weak", "仅有 C 级线索（仅关键词命中，或 IPC 命中“部分涉及”类目且无关键词）：证据偏弱，建议补文义对应论述。")
            else:
                g_assess[g] = ("unsupported", "三张分类表均未命中：不能仅凭本办法第（一）项主张，需改走其他理由或补齐对应关系。")
        elif g == 2:
            ok = bool(str(facts.get("policy") or "").strip())
            g_assess[g] = ("supported" if ok else "needs_material",
                           "需提交省级或设区的市级人民政府重点鼓励产业的政策文件/目录作为证明。" +
                           (f"已提供：{facts['policy']}" if ok else "未提供 --policy"))
        elif g == 3:
            ok = bool(str(facts.get("evidence") or "").strip())
            g_assess[g] = ("supported" if ok else "needs_material",
                           "需提交产业化实施、实施准备或他人实施的证据。" +
                           (f"已提供：{facts['evidence']}" if ok else "未提供 --evidence"))
        elif g == 4:
            ok = _tri(facts.get("abroad"))
            g_assess[g] = ("supported" if ok else "needs_material",
                           "需说明就相同主题首次在中国提出申请后又向其他国家或地区提出实质审查请求。" +
                           ("已确认。" if ok else "未确认 --abroad yes/no"))
        elif g == 5:
            ok = bool(str(facts.get("public_interest") or "").strip())
            g_assess[g] = ("supported" if ok and ok != "no" else ("supported" if ok else "needs_material"),
                           "对国家利益或公共利益具有重大意义需充分说明与佐证。" +
                           (f"已说明：{facts['public_interest']}" if ok else "未提供 --public-interest"))

    # ---- verdict ----
    statuses = [f["status"] for f in formal]
    hard_fail = [f for f in formal if f["status"] == "fail"]
    unknowns = [f for f in formal if f["status"] == "unknown"]
    if any(f["item"] == "第四条第二款：保护中心预审或双边协议快速审查" for f in formal):
        verdict = "不适用本办法（按预审/双边协议规定处理）"
        level = "NA"
    elif any(f["item"] == "施行日期" and f["status"] == "fail" for f in formal):
        verdict = "不适用新办法"
        level = "FAIL"
    elif hard_fail:
        verdict = "不符合（存在硬性排除/不满足项）"
        level = "FAIL"
    elif not grounds:
        verdict = "待定（未指定请求理由）"
        level = "UNKNOWN"
    else:
        any_sup = any(v[0] == "supported" for v in g_assess.values())
        any_weak = any(v[0] == "weak" for v in g_assess.values())
        if unknowns:
            verdict = "可能符合（形式要件或理由支撑尚待核实）"
            level = "MAYBE"
        elif any_sup:
            verdict = "符合（形式条件通过；创新价值与转化运用前景须人工认定）"
            level = "PASS"
        elif any_weak:
            verdict = "可能符合但证据偏弱（建议补强）"
            level = "MAYBE"
        else:
            verdict = "不符合（所主张理由缺少材料支撑）"
            level = "FAIL"

    return {
        "verdict": verdict, "level": level,
        "formal": formal, "grounds": g_assess,
        "strong_hits": strong, "weak_hits": weak,
        "manual_items": MANUAL_ITEMS,
    }


MANUAL_ITEMS = [
    "第五条前提“具有重要的创新价值以及转化运用前景”：题录/权利要求文本无法认定，必须人工（或结合技术方案与产业证据）判断，不得由工具代判。",
    "第（一）项“涉及新兴产业和未来产业，或者关键核心技术攻关”：三张分类表是统计参照关系，不是法律上的资格名单；IPC 命中只说明该分类号与相关产业“相关”，最终是否属于新兴产业和未来产业，仍需结合技术方案实质认定。",
    "绿色技术分类表的“部分涉及”指该分类号下只有部分专利涉及绿色技术，“全部涉及”指该分类号下全部专利涉及绿色技术；命中“部分涉及”只能作为线索。",
    "第（一）项的 IPC 命中以申请文件著录的分类号为准；若分类号未确定（如尚未分类、仅由申请人自填），应注明“待分类号确认”。",
    "三张表的说明均载明“关键词概述是对国际专利分类的进一步限定，应结合实际在统计分析中使用”，故关键词命中只能增强证据，不能单独替代 IPC 对应。",
    "办法为 2026-07-28 令第 85 号公布、2026-09-01 施行，2026-09-01 前的请求适用旧办法（2017 年令第 76 号）。",
]


# ---------------------------------------------------------------------------
# Proof statement (可直接抄进请求书的证明文件表述)
# ---------------------------------------------------------------------------

def proof_statements(hits, limit=8):
    lines = []
    ordered = sorted([x for x in hits if x["grade"] in ("A", "B")],
                     key=lambda h: (GRADE_ORDER.get(h["grade"], 9), -_hit_specificity(h)))
    for h in ordered[:limit]:
        ipc_txt = "、".join(sorted({x["code"] for x in h["ipc_hits"]})) or "—"
        head = "（A 级：IPC 与关键词双命中）" if h["grade"] == "A" else "（B 级：仅 IPC 命中，引用前须核实技术实质）"
        if h["table"] == "green":
            lines.append(
                f"{head}《绿色技术专利分类体系》中技术分支编号：{h['code']}、技术分支名称：{h['name']}、"
                f"国际专利分类：{ipc_txt}（{h['scope'] or '涉及范围见分类表'}；该技术分支对应分类表行：{h['ipc_raw'][:80]}）"
            )
        elif h["table"] == "digital":
            tbl = DIGITAL_FIELD_ORDINAL.get(h["top"], h["top"] + "技术专利分类体系表")
            kw = h["keywords_raw"].replace("\n", "")[:60]
            lines.append(
                f"{head}《关键数字技术专利分类体系（2023）》中{tbl}、技术分支编号：{h['code']}、"
                f"技术分支名称：{h['name']}、国际专利分类：{ipc_txt}、关键词概述：{kw}"
            )
        else:
            lines.append(
                f"{head}《战略性新兴产业分类与国际专利分类参照关系表（2021）（试行）》中战略性新兴产业分类：{h['code']}、"
                f"名称：{h['name']}、国际专利分类：{ipc_txt}、关键词概述：{h['keywords_raw'][:60]}"
            )
    return lines


# ---------------------------------------------------------------------------
# Report rendering
# ---------------------------------------------------------------------------

LEVEL_TEXT = {
    "PASS": "符合（形式条件通过，实质条件须人工认定）",
    "MAYBE": "可能符合（需补正或补强）",
    "FAIL": "不符合",
    "NA": "不适用本办法",
    "UNKNOWN": "待定",
}
STATUS_TEXT = {"ok": "通过", "fail": "不通过", "unknown": "待核实", "na": "不适用"}


SHORT_TABLE = {"green": "绿色技术", "strategic": "战略性新兴产业", "digital": "关键数字技术"}


def _hit_specificity(h):
    """Higher = the matched token is more specific (better evidence)."""
    toks = [x["token"] for x in h["ipc_hits"]] or [x["token"] for x in h["ipc_excluded"]]
    if not toks:
        return 0
    return max(len(t.rstrip("*")) for t in toks)


def render_md(facts, ipc_list, hits, result, source_text_len, ipc_labeled):
    L = []
    L.append("# 专利优先审查符合性评判报告\n")
    L.append("- 评判依据：《专利优先审查管理办法》（2026-07-28 国家知识产权局令第 85 号，2026-09-01 施行）及所附三张专利分类参照表")
    L.append(f"- 案件类型：{facts.get('type') or '未提供'}；请求理由：{_grounds_text(facts.get('grounds'))}")
    L.append(f"- 输入文本长度：{source_text_len} 字；IPC 分类号：{('、'.join(ipc_list) if ipc_list else '未提供')}"
             f"{'' if ipc_labeled else '（文本未标注 IPC，以上为命令行给定）'}")
    L.append("")
    L.append(f"## 一、结论：{result['verdict']}\n")
    L.append("> 本结论由脚本对形式要件与分类表匹配做机械核对后给出；办法第五条前提“重要的创新价值以及转化运用前景”"
             "以及第（一）项的实质认定，脚本不作判断，见“五、须人工认定事项”。\n")

    L.append("## 二、形式要件核对\n")
    L.append("| 条款 | 核对项 | 结论 | 说明 |")
    L.append("|---|---|---|---|")
    for f in result["formal"]:
        L.append(f"| — | {f['item']} | {STATUS_TEXT.get(f['status'], f['status'])} | {f['detail']} |")
    L.append("")

    L.append("## 三、请求理由支撑情况\n")
    if result["grounds"]:
        L.append("| 第五条例情形 | 支撑判断 | 说明 |")
        L.append("|---|---|---|")
        for g, (st, detail) in result["grounds"].items():
            st_txt = {"supported": "有支撑", "weak": "证据偏弱", "unsupported": "无支撑",
                      "needs_material": "需补材料"}.get(st, st)
            L.append(f"| （{_CN_NUM.get(g, g)}）{GROUND_NAMES.get(g, '')} | {st_txt} | {detail} |")
    else:
        L.append("未指定请求理由（--grounds）。")
    L.append("")

    L.append("## 四、分类表命中\n")
    strong = result["strong_hits"]
    weak = result["weak_hits"]
    if not hits:
        L.append("三张分类表均未命中。")
    else:
        # 按表汇总
        from collections import Counter
        c = Counter((x["table"], x["grade"]) for x in hits)
        L.append("汇总（命中条目数）：" + "；".join(
            f"{SHORT_TABLE.get(k[0], k[0])} {k[1]}级 {v} 条" for k, v in sorted(c.items(), key=lambda kv: (kv[0][0], kv[0][1]))))
        L.append("")
        # 强命中优先、具体优先，最多列 25 条
        strong_sorted = sorted(strong, key=lambda h: (GRADE_ORDER.get(h["grade"], 9), -_hit_specificity(h)))
        shown = strong_sorted[:25]
        weak_sorted = sorted(weak, key=lambda h: -_hit_specificity(h))[:20]
        L.append("### （一）IPC 命中列（A/B 级，按等级与 IPC 具体程度排序）\n")
        if shown:
            L.append("| 表 | 分类号 | 名称 | 级别 | IPC 命中 | 命中关键词 | 等级 |")
            L.append("|---|---|---|---|---|---|---|")
            for h in shown:
                ipc_txt = "、".join(f"{x['code']}（{x['scope'] or '—'}）" for x in h["ipc_hits"]) or "—"
                if h["ipc_excluded"] and not h["ipc_hits"]:
                    ipc_txt = "被排除：" + "、".join(x["code"] for x in h["ipc_excluded"])
                kw_txt = "、".join(x["keyword"] for x in h["keyword_hits"][:5]) or "—"
                L.append(f"| {SHORT_TABLE.get(h['table'], h['table'])} | {h['code']} | {h['name']} | {h['top'] or '—'} | {ipc_txt} | {kw_txt} | {h['grade']} |")
            if len(strong_sorted) > len(shown):
                L.append("")
                L.append(f"> 其余 {len(strong_sorted) - len(shown)} 条 A/B 级命中见 JSON（--json）；同一 IPC 会命中多个分支，属分类表口径重叠，不是独立证据。")
        else:
            L.append("无 A/B 级命中。")
        L.append("")
        if weak_sorted:
            L.append("### （二）仅关键词命中（C 级，只作线索）\n")
            L.append("| 表 | 分类号 | 名称 | 命中关键词 | 等级 |")
            L.append("|---|---|---|---|---|")
            for h in weak_sorted:
                kw_txt = "、".join(x["keyword"] for x in h["keyword_hits"][:5]) or "—"
                L.append(f"| {SHORT_TABLE.get(h['table'], h['table'])} | {h['code']} | {h['name']} | {kw_txt} | {h['grade']} |")
            L.append("")
        L.append("**等级说明**：绿色技术表——A＝命中“全部涉及”分类号；B＝命中“部分涉及”分类号（分类号下仅部分专利涉及绿色技术，须结合技术方案确认）；"
                 "关键数字技术表——A＝IPC 命中且文本命中该分支关键词，B＝仅 IPC 命中（分类范围宽，须语义再核），C＝仅关键词命中；"
                 "战略性新兴产业表——仅以 IPC 对应用 B（关键词概述为描述性长句，不作机械命中），X＝命中但被“不含”排除。")
    L.append("")

    L.append("## 五、须人工认定事项\n")
    for i, t in enumerate(result["manual_items"], 1):
        L.append(f"{i}. {t}")
    L.append("")

    L.append("## 六、可直接抄录的证明文件表述（供参考，须与分类表原文核对）\n")
    ps = proof_statements(hits)
    if ps:
        for i, p in enumerate(ps, 1):
            L.append(f"{i}. {p}")
    else:
        L.append("无 A/B 级命中，暂无证明文件表述可写。")
    L.append("")
    L.append("## 七、办法关键条款（原文摘录）\n")
    for k in ["第四条", "第五条", "第八条", "第九条", "第十条", "第十一条", "第十六条"]:
        L.append(f"- **{k}**：见 references/priority-measures-2026.md（逐字原文）")
    L.append("")
    return "\n".join(L)


_CN_NUM = {1: "一", 2: "二", 3: "三", 4: "四", 5: "五"}


def _grounds_text(grounds):
    if not grounds:
        return "未指定"
    return "；".join(f"（{_CN_NUM.get(g, g)}）{GROUND_NAMES.get(g, '')}" for g in grounds)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse_grounds(s):
    if not s:
        return []
    out = []
    for part in re.split(r"[,，、\s]+", s):
        part = part.strip()
        if not part:
            continue
        cn = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5}
        if part in cn:
            out.append(cn[part])
        else:
            out.append(int(part))
    return out


def cmd_tables(args):
    for name in ("green", "strategic", "digital"):
        d = load_table(name)
        print(f"== {d.get('source', name)} | IPC 基准：{d.get('ipc_base', '?')} | 条目 {len(d['entries'])}")
        if name == "green":
            for k, v in GREEN_TOP.items():
                print(f"  {k} {v}")
        elif name == "strategic":
            for k, v in STRATEGIC_TOP.items():
                print(f"  {k} {v}")
        else:
            from collections import Counter
            c = Counter(e["field"] for e in d["entries"])
            for k, v in c.items():
                print(f"  {k}（{v} 条）")
    return 0


def cmd_lookup(args):
    entries = build_entries()
    q = args.query.strip()
    n = 0
    for e in entries:
        if e["table"] != args.table:
            continue
        if q and q.lower() not in e["code"].lower() and q not in e["name"]:
            continue
        n += 1
        print(f"[{e['table']}] {e['code']} {e['name']} | {e['top']}")
        if e["ipc_raw"]:
            print(f"    IPC: {e['ipc_raw'][:300]}")
        if e["keywords_raw"]:
            print(f"    KW : {e['keywords_raw'][:200]}")
        if n >= args.limit:
            break
    if n == 0:
        print("未找到匹配条目。", file=sys.stderr)
        return 1
    return 0


def _load_entries_and_match(args):
    text = ""
    src = getattr(args, "case", None) or getattr(args, "text_file", None)
    if src:
        text = read_patent_file(src)
    ipc_from_text, ipc_labeled = extract_ipc_from_text(text) if text else ([], False)
    ipc_list = [norm_code(c) for c in (args.ipc.split(",") if args.ipc else []) if c.strip()]
    if not ipc_list:
        ipc_list = ipc_from_text
    if not text and not ipc_list:
        raise SystemExit("错误：至少提供 --case（专利文本）或 --ipc（IPC 分类号）之一。")
    entries = build_entries()
    hits = run_match(entries, ipc_list, text)
    return text, ipc_list, hits, ipc_labeled


def cmd_match(args):
    text, ipc_list, hits, ipc_labeled = _load_entries_and_match(args)
    if args.json:
        Path(args.json).write_text(json.dumps({"ipc": ipc_list, "hits": hits}, ensure_ascii=False, indent=1), encoding="utf-8")
    if args.md:
        Path(args.md).write_text(_render_match_md(ipc_list, hits), encoding="utf-8")
    for h in hits[: args.top]:
        kws = "、".join(x["keyword"] for x in h["keyword_hits"][:4]) or "—"
        ipcs = "、".join(f"{x['code']}（{x['scope']}）" for x in h["ipc_hits"]) or "—"
        print(f"[{h['grade']}] {h['table']} {h['code']} {h['name']} | {h['top']}")
        print(f"    IPC命中: {ipcs} | 关键词: {kws}")
    if not hits:
        print("三张表均未命中。")
    return 0


def _render_match_md(ipc_list, hits):
    L = [f"# 分类表匹配结果\n", f"输入 IPC：{'、'.join(ipc_list) or '未提供'}\n"]
    if not hits:
        L.append("三张表均未命中。")
        return "\n".join(L)
    L.append("| 表 | 分类号 | 名称 | 级别 | IPC 命中 | 关键词命中 | 等级 |")
    L.append("|---|---|---|---|---|---|---|")
    for h in hits:
        ipcs = "、".join(f"{x['code']}（{x['scope'] or '—'}）" for x in h["ipc_hits"]) or "—"
        kws = "、".join(x["keyword"] for x in h["keyword_hits"][:5]) or "—"
        L.append(f"| {h['table']} | {h['code']} | {h['name']} | {h['top']} | {ipcs} | {kws} | {h['grade']} |")
    return "\n".join(L)


def cmd_judge(args):
    text, ipc_list, hits, ipc_labeled = _load_entries_and_match(args)
    facts = {
        "type": args.type,
        "first_action": args.first_action,
        "pre_review": args.pre_review,
        "bilateral": args.bilateral,
        "divisional": args.divisional,
        "same_day_utility": args.same_day_utility,
        "already_accelerated": args.already_accelerated,
        "clearly_not_allowable": args.clearly_not_allowable,
        "applicants_count": args.applicants_count,
        "applicants_agree": args.applicants_agree,
        "electronic": args.electronic,
        "recommended": args.recommended,
        "grounds": _parse_grounds(args.grounds),
        "policy": args.policy,
        "evidence": args.evidence,
        "abroad": args.abroad,
        "public_interest": args.public_interest,
        "request_date": args.request_date,
    }
    result = judge(facts, hits, ipc_list, text)
    md = render_md(facts, ipc_list, hits, result, len(text), ipc_labeled)
    if args.md:
        Path(args.md).write_text(md, encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps({"facts": facts, "ipc": ipc_list, "hits": hits,
                                                "result": result}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(md)
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="priority_review.py", description="专利优先审查符合性评判工具")
    sub = p.add_subparsers(dest="cmd", required=True)

    t = sub.add_parser("tables", help="列出三张表的分类体系与统计")
    t.set_defaults(func=cmd_tables)

    lk = sub.add_parser("lookup", help="按分类号/名称查表")
    lk.add_argument("--table", choices=list(TABLE_FILES), required=True)
    lk.add_argument("--code", "-q", dest="query", default="")
    lk.add_argument("--limit", type=int, default=20)
    lk.set_defaults(func=cmd_lookup)

    for name, fn, hlp in (("match", cmd_match, "只做分类表匹配"),
                          ("judge", cmd_judge, "完整评判")):
        sp = sub.add_parser(name, help=hlp)
        sp.add_argument("--case", help="专利文本文件（.docx/.pdf/.txt/.md）")
        sp.add_argument("--text-file", help="同 --case（别名）")
        sp.add_argument("--ipc", help="IPC 分类号，逗号分隔，如 H04L9/40,G06F21/60")
        sp.add_argument("--json", help="输出 JSON 路径")
        sp.add_argument("--md", help="输出 Markdown 报告路径")
        sp.set_defaults(func=fn)
        if name == "match":
            sp.add_argument("--top", type=int, default=30)
        else:
            sp.add_argument("--type", choices=["发明", "实用新型", "外观设计", "复审", "无效"])
            sp.add_argument("--first-action", choices=["yes", "no"], help="发明是否已作出首次处理（已发通知书）")
            sp.add_argument("--pre-review", choices=["yes", "no"], help="是否已经保护中心预审/快速维权中心预审")
            sp.add_argument("--bilateral", choices=["yes", "no"], help="是否依据双边/多边协议优先审查")
            sp.add_argument("--divisional", choices=["yes", "no"], help="是否分案且原申请已准予加快")
            sp.add_argument("--same-day-utility", choices=["yes", "no"], help="是否同日对同样发明又申实用新型")
            sp.add_argument("--already-accelerated", choices=["yes", "no"], help="是否本程序内已被优先/加快审查")
            sp.add_argument("--clearly-not-allowable", choices=["yes", "no"], help="依第(四)项请求时是否明显不具授权前景")
            sp.add_argument("--applicants-count", type=int)
            sp.add_argument("--applicants-agree", choices=["yes", "no"])
            sp.add_argument("--electronic", choices=["yes", "no"])
            sp.add_argument("--recommended", choices=["yes", "no"], help="是否已有主管部门/省级局推荐意见")
            sp.add_argument("--grounds", help="请求理由，如 1 或 1,3 或 一,三")
            sp.add_argument("--policy", help="第(二)项政策文件说明")
            sp.add_argument("--evidence", help="第(三)项实施/他人实施证据说明")
            sp.add_argument("--abroad", choices=["yes", "no"], help="第(四)项是否已向他国提实审")
            sp.add_argument("--public-interest", help="第(五)项公共利益说明")
            sp.add_argument("--request-date", help="优先审查请求日期 yyyy-mm-dd")
    return p


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    p = build_parser()
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())



