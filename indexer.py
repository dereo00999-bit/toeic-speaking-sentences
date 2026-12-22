"""영상 하나를 훑어서 '몇 초~몇 초: 영어 / 한글' 문장 색인을 만든다.
사용: python indexer.py VIDEO_ID [VIDEO_ID ...]   -> idx_cache/VIDEO_ID.json
"""
import os, sys, json, time, tempfile, shutil
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "idx_cache")  # 로컬 사본
STEP = 0.5  # 초 간격으로 화면 확인


def download(vid, folder):
    import yt_dlp
    path = os.path.join(folder, vid + ".mp4")
    o = {"quiet": True, "no_warnings": True, "format": "134/160/133/best[height<=480]", "outtmpl": path,
         "retries": 5, "fragment_retries": 5}
    err = None
    for k in range(4):  # 유튜브가 가끔 403을 줌 → 주소를 새로 받아 재시도
        try:
            with yt_dlp.YoutubeDL(o) as y:
                y.download(["https://youtu.be/" + vid])
            return path
        except Exception as ex:
            err = ex
            for f in os.listdir(folder):
                os.remove(os.path.join(folder, f))
            time.sleep(3 + 5 * k)
    raise err


def scan(path, log=print):
    import cv2, numpy as np
    from ocr import read_frame, text_mask, to720
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    every = max(1, round(fps * STEP))
    samples, prev_sig, prev_res, n_ocr, k = [], None, {"en": "", "ko": ""}, 0, 0
    t0 = time.time()
    while True:
        ok = cap.grab()
        if not ok:
            break
        if k % every == 0:
            ok, f = cap.retrieve()
            if ok:
                f = to720(f)
                sig = cv2.resize(text_mask(f), (96, 54), interpolation=cv2.INTER_AREA) > 60
                if prev_sig is not None and np.mean(sig != prev_sig) < 0.004:
                    res = prev_res  # 화면 글자가 그대로면 다시 읽지 않음
                else:
                    res = read_frame(f)
                    n_ocr += 1
                prev_sig, prev_res = sig, res
                samples.append((k / fps, res["en"], res["ko"]))
        k += 1
        if k % (every * 600) == 0:
            log("  %d%% (%.0fs)" % (100 * k / max(1, total), time.time() - t0))
    cap.release()
    return samples, n_ocr


def build(samples):
    """같은 한글 문장이 이어지는 구간을 한 카드로 묶는다."""
    cards, cur = [], None
    for t, en, ko in samples:
        if not ko and not en:
            cur = None
            continue
        key = ko or en
        if cur and (ko and ko in cur["kos"] or (not ko and en in cur["ens"])):
            pass
        elif cur and ko and cur["kos"] and Counter(cur["kos"]).most_common(1)[0][0] == key:
            pass
        else:
            cur = {"s": t, "kos": [], "ens": [], "es": None}
            cards.append(cur)
        cur["e"] = t + STEP
        if ko:
            cur["kos"].append(ko)
        if en:
            cur["ens"].append(en)
            if cur["es"] is None:
                cur["es"] = t
    # 글자 인식이 살짝 달라서(걸고/걷고) 한 카드가 쪼개진 경우 합치기
    from difflib import SequenceMatcher
    merged = []
    for c in cards:
        if merged:
            p = merged[-1]
            pk = Counter(p["kos"]).most_common(1)[0][0] if p["kos"] else ""
            ck = Counter(c["kos"]).most_common(1)[0][0] if c["kos"] else ""
            if c["s"] - p["e"] <= 1.0 and pk and ck and SequenceMatcher(None, pk, ck).ratio() >= 0.75:
                p["e"] = c["e"]
                p["kos"] += c["kos"]
                p["ens"] += c["ens"]
                if p["es"] is None:
                    p["es"] = c["es"]
                continue
        merged.append(c)
    out = []
    for c in merged:
        ko = Counter(c["kos"]).most_common(1)[0][0] if c["kos"] else ""
        en = Counter(c["ens"]).most_common(1)[0][0] if c["ens"] else ""
        if c["e"] - c["s"] < 1.0:
            continue  # 순간 노이즈
        out.append({"s": round(c["s"], 1), "es": round(c["es"], 1) if c["es"] is not None else None,
                    "e": round(c["e"], 1), "en": en, "ko": ko})
    return out


def index_video(vid, log=print):
    os.makedirs(OUT, exist_ok=True)
    cached = os.path.join(OUT, vid + ".json")
    if os.path.exists(cached):
        return json.load(open(cached, encoding="utf-8"))
    tmp = tempfile.mkdtemp(prefix="ytidx_")
    try:
        t0 = time.time()
        path = download(vid, tmp)
        log("%s: 받음 %.0fs" % (vid, time.time() - t0))
        samples, n = scan(path, log)
        cards = build(samples)
        with open(os.path.join(OUT, vid + ".json"), "w", encoding="utf-8") as fp:
            json.dump(cards, fp, ensure_ascii=False, separators=(",", ":"))
        log("%s: 문장 %d개, 글자인식 %d회, 총 %.0fs" % (vid, len(cards), n, time.time() - t0))
        return cards
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    for v in sys.argv[1:]:
        try:
            index_video(v)
        except Exception as ex:
            print(v, "실패:", str(ex)[:200])
