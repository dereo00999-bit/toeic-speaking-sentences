"""영상에서 읽은 문장 다듬기. fixes.txt: 영상 문장 | 고친 문장 | (고친 한글). 앞의 !는 글자를 잘못 읽은 것이라 원문 표시를 하지 않는다."""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
MAP = {}
for _l in open(os.path.join(HERE, "fixes.txt"), encoding="utf-8"):
    _p = [x.strip() for x in _l.strip().split(" | ")]
    if len(_p) >= 2:
        MAP[_p[0].lstrip("!")] = (_p[1], _p[2] if len(_p) > 2 else None, _p[0].startswith("!"))


def clean(en):  # 글자 인식 실수
    en = re.sub(r"(?<=[\d,])[oO]+(?=[\d%,o\s]|$)", lambda m: "0" * len(m[0]), en)
    en = re.sub(r"(?<=[a-z])S(?=[.\s]|$)", "s", en)
    en = re.sub(r"\bSaves\b(?!$)(?<!^Saves)", "saves", en).replace(" SuccesS", " success")
    en = re.sub(r"(?<=[a-z]),(?=[a-z])", ", ", en)
    en = re.sub(r"(?<=[a-z])- (?=(one|two|three|four|five|six|seven|eight|nine)\b)", "-", en)
    en = re.sub(r"\bAc(?=\d)", "AC", en)
    return re.sub(r"(?<=\d)(AM|PM)\b", r" \1", en)


for _k in list(MAP):
    MAP.setdefault(clean(_k), MAP[_k])


def grammar(en):  # 규칙으로 고칠 수 있는 어색한 표현
    return re.sub(r"\bopens (daily )?from\b", lambda m: "is open " + (m[1] or "") + "from", en)


def apply(cards):
    out = []
    for c in cards:
        c = dict(c)
        src = c.pop("o", None) or c.get("en") or ""
        if src and not c.get("ko"):
            continue                      # 화면이 넘어가는 순간의 조각
        ko = re.sub(r"시컵니다", "시킵니다", c.get("ko") or "").replace("청단 기술", "첨단 기술")
        if src:
            base = clean(src)
            en, k2, ocr = MAP.get(src) or MAP.get(base) or (grammar(base), None, False)
            c["en"], c["ko"] = en, k2 or ko
            if en != base and not ocr:
                c["o"] = base
        else:
            c["ko"] = ko
        out.append(c)
    return out
