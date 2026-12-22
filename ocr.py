import re, threading

# 이 채널은 한글=흰 글씨, 영어=노란 글씨로 크게 나온다. 밝은 큰 글자 줄만 잘라 한 줄씩 인식하므로
# 문장이 바뀌며 흐려지는(페이드) 글자와 작은 글씨(제목·안내문·유튜브 버튼)는 빠진다.
_eng = None
_lock = threading.Lock()


def engine():
    global _eng
    with _lock:
        if _eng is None:
            from rapidocr import RapidOCR, LangRec, OCRVersion, ModelType
            _eng = RapidOCR(params={"Rec.lang_type": LangRec.KOREAN, "Rec.ocr_version": OCRVersion.PPOCRV5,
                                    "Rec.model_type": ModelType.MOBILE})
    return _eng


def text_mask(f):
    import cv2
    hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV)
    white = cv2.inRange(hsv, (0, 0, 200), (180, 50, 255))
    yellow = cv2.inRange(hsv, (15, 100, 170), (40, 255, 255))
    return cv2.bitwise_or(white, yellow)


def read_frame(f):
    """1280x720 BGR 프레임 -> {'en':..., 'ko':...}"""
    import numpy as np
    H, W = f.shape[:2]
    m = text_mask(f)
    y0, y1 = int(H * 0.13), int(H * 0.875)
    on = (m[y0:y1] > 0).sum(1) > W * 0.004
    bands, i, n = [], 0, len(on)
    while i < n:
        if on[i]:
            j = i
            while j < n and on[j:j + 3].any():
                j += 1
            if j - i >= H * 0.05:
                bands.append((y0 + i, y0 + j))
            i = j
        else:
            i += 1
    eng = engine()
    en, ko = [], []
    for a, b in bands:
        cols = np.nonzero((m[a:b] > 0).sum(0))[0]
        x0, x1 = max(0, cols.min() - 15), min(W, cols.max() + 15)
        crop = f[max(0, a - 8):min(H, b + 8), x0:x1]
        with _lock:
            r = eng(crop, use_det=False, use_cls=False, use_rec=True)
        if not r.txts:
            continue
        t, sc = r.txts[0].strip(), float(r.scores[0])
        if sc < 0.6 or len(t) < 2:
            continue
        hangul = len(re.findall(r"[가-힣]", t))
        latin = len(re.findall(r"[A-Za-z]", t))
        if hangul > latin:
            ko.append(t)
        elif latin >= 2:
            en.append(t)
    return {"en": " ".join(en), "ko": "".join(ko)}  # 한글은 글자 단위로 줄바꿈돼서 붙여 씀


def to720(f):
    import cv2
    if f.shape[1] != 1280:
        f = cv2.resize(f, (1280, int(f.shape[0] * 1280 / f.shape[1])), interpolation=cv2.INTER_LINEAR)
    return f
