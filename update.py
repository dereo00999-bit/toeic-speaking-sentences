"""PC에서 돌리는 업데이트: 새 영상 목록 받기 → 아직 색인 안 된 영상(최신부터)의 문장 색인 만들기 →
비공개 gist(toeic-sentence-data)에 올리기 → 영상 목록을 GitHub에 push.
필요: gh auth login 완료.  사용: python update.py [--max N]"""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "scripts"))
GIST_DESC = "toeic-sentence-data"


def gh(*args, input=None):
    r = subprocess.run(["gh", *args], input=input, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError("gh %s: %s" % (" ".join(args[:3]), r.stderr.strip()[:300]))
    return r.stdout


def find_gist():
    gists = json.loads(gh("api", "/gists?per_page=100"))
    mine = sorted([g for g in gists if g.get("description") == GIST_DESC], key=lambda g: g["created_at"])
    if mine:
        return mine[0]["id"]
    body = json.dumps({"description": GIST_DESC, "public": False,
                       "files": {"data.json": {"content": json.dumps({"items": {}, "done": {}})}}})
    return json.loads(gh("api", "-X", "POST", "/gists", "--input", "-", input=body))["id"]


def gist_files(gid):
    return set(json.loads(gh("api", "/gists/" + gid))["files"].keys())


def upload(gid, name, obj):
    body = json.dumps({"files": {name: {"content": json.dumps(obj, ensure_ascii=False, separators=(",", ":"))}}},
                      ensure_ascii=False)
    gh("api", "-X", "PATCH", "/gists/" + gid, "--input", "-", input=body)


def push_feed():
    def git(*a):
        return subprocess.run(["git", "-C", HERE, *a], capture_output=True, text=True, encoding="utf-8")
    if git("rev-parse", "--is-inside-work-tree").returncode != 0:
        return
    git("pull", "--rebase", "--autostash")
    if git("diff", "--quiet", "docs/feed.json").returncode != 0:
        git("add", "docs/feed.json")
        git("commit", "-m", "영상 목록 갱신 (PC)")
        r = git("push")
        print("feed push:", "ok" if r.returncode == 0 else r.stderr.strip()[:200])


def main():
    import feed, fix, indexer
    mx = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 999
    videos = feed.update(scrape=True)
    push_feed()
    gid = find_gist()
    have = gist_files(gid)
    todo = [v for v in videos if "idx_%s.json" % v["id"] not in have][:mx]
    print("gist %s, 색인할 영상 %d개" % (gid, len(todo)))
    for i, v in enumerate(todo, 1):
        print("[%d/%d] %s" % (i, len(todo), v["title"][:50]))
        try:
            cards = fix.apply(indexer.index_video(v["id"]))
            upload(gid, "idx_%s.json" % v["id"], cards)
        except Exception as ex:
            print("  실패:", str(ex)[:200])
    print("끝")


if __name__ == "__main__":
    main()
