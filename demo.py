"""데모: 핀터레스트 주소를 넣으면 보드를 모아서 취향 리포트를 보여 준다.
실행: python -X utf8 demo.py  →  브라우저가 http://127.0.0.1:8766 을 연다. 끄려면 Ctrl+C.

- 이미 pins/ 에 받아 둔 계정이면 그 정보 파일을 읽는다 (사진은 다시 받지 않음).
- 처음 보는 계정이면 gallery-dl -j 로 정보만 모은다 (사진 파일은 받지 않음).
  모은 정보는 서버에 남기지 않는다. 리포트는 손님 브라우저 탭(sessionStorage)에만 있다가 탭을 닫으면 사라진다.
"""
import csv
import functools
import json
import os
import re
import subprocess
import sys
import threading
import webbrowser
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urljoin, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from analyze import STOP, color_name, shape, site

HERE = Path(__file__).parent
PINS_ROOT = HERE / "pins" / "pinterest"
SHOWCASE = HERE / "ref" / "showcase.json"
# Render 같은 서버에서는 PORT 를 정해 준다. 없으면 내 컴퓨터 데모 (127.0.0.1:8766)
ON_SERVER = "PORT" in os.environ
PORT = int(os.environ.get("PORT", 8766))
SERVER_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")  # Render 가 넣어 주는 내 서버 주소
# 이 서버를 불러도 되는 화면 주소들 (Render 환경 변수 ALLOW_ORIGINS, 쉼표로 여러 개). 예: https://pin-insight.xxx.workers.dev
ALLOW_ORIGINS = {o.strip().rstrip("/") for o in os.environ.get("ALLOW_ORIGINS", "").split(",") if o.strip()}
NOT_USERS = {"pin", "search", "ideas", "today", "settings", "business", "_"}
busy = threading.Lock()  # 한 번에 하나만 모음 (핀터레스트에 요청이 몰리지 않게)


class Problem(Exception):
    """사용자에게 그대로 보여 줄 문장."""


PIN_HOST = r"([a-z]+\.)?pinterest\.[a-z.]+"


class _NoFollow(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None  # 저절로 따라가지 않는다. 한 번씩 주소를 확인하며 따라간다


def expand(url):
    """앱 공유 주소(pin.it/…) → 실제 핀터레스트 주소. 핀터레스트 주소로만 따라간다."""
    opener = build_opener(_NoFollow)
    for _ in range(4):
        host = urlparse(url).hostname or ""
        if re.fullmatch(PIN_HOST, host) and host != "api.pinterest.com":
            return url
        if host not in ("pin.it", "api.pinterest.com"):
            break
        try:
            opener.open(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=10)
            break  # 넘겨주지 않으면 실패
        except HTTPError as e:
            if e.code not in (301, 302, 303, 307, 308) or not e.headers.get("Location"):
                break
            url = urljoin(url, e.headers["Location"])
        except (URLError, OSError):
            break
    raise Problem("공유 주소를 열지 못했어요. 핀터레스트에서 프로필이나 보드 주소를 복사해 넣어 주세요.")


def parse(url):
    """핀터레스트 주소 → (계정, 보드 경로 or None). 앱 공유 주소(pin.it)도 받는다."""
    url = url.strip()
    if (urlparse(url).hostname or "") == "pin.it":
        url = expand(url)
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not re.fullmatch(PIN_HOST, u.hostname or ""):
        raise Problem("핀터레스트 주소를 넣어 주세요. 앱에서 공유한 pin.it 주소도 돼요.")
    parts = [p for p in u.path.split("/") if p]
    if not parts or parts[0] in NOT_USERS or not re.fullmatch(r"[A-Za-z0-9_.-]{1,40}", parts[0]):
        raise Problem("프로필이나 보드 주소를 넣어 주세요. 핀 하나의 주소로는 분석할 수 없어요.")
    board = quote(unquote(parts[1]), safe="-_.") if len(parts) > 1 else None  # 한글 보드 이름도 같은 모양으로
    return parts[0], board


def slim(p):
    """리포트에 쓰는 값만 남김."""
    images = p.get("images") or {}
    img = images.get("474x") or images.get("236x") or {}
    return {
        "id": p.get("id"),
        "board": (p.get("board") or {}).get("name") or "보드 없음",
        "board_url": (p.get("board") or {}).get("url") or "",
        "color": p.get("dominant_color"),
        "w": p.get("width"), "h": p.get("height"),
        "site": site(p),
        "alt": p.get("auto_alt_text") or p.get("seo_alt_text") or "",
        "img": img.get("url") or "",
        "pin": "https://www.pinterest.com" + p["seo_url"] if p.get("seo_url") else "",
        "saves": ((p.get("aggregated_pin_data") or {}).get("aggregated_stats") or {}).get("saves") or 0,
    }


def gallery(url):
    """gallery-dl 로 정보만 받음. 오류는 Problem 으로."""
    r = subprocess.run([sys.executable, "-m", "gallery_dl", "-j", url], capture_output=True, timeout=900,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if b"No module named gallery_dl" in r.stderr:
        raise Problem("핀을 모으는 도구(gallery-dl)가 없어요. 명령창에서 pip install gallery-dl 을 실행한 뒤 다시 시도해 주세요.")
    try:
        msgs = json.loads(r.stdout.decode("utf-8") or "[]")
    except json.JSONDecodeError:
        raise Problem("핀터레스트에서 받은 내용을 읽지 못했어요. 잠시 뒤 다시 시도해 주세요.")
    for m in msgs:
        if m[0] == -1:
            text = (m[1].get("message") or "").lower()
            if "private" in text:
                raise Problem("비공개 계정이라 볼 수 없어요. 핀터레스트 설정에서 공개로 바꾼 뒤 다시 시도해 주세요.")
            if m[1].get("error") == "NotFoundError":
                raise Problem("이 주소의 계정이나 보드를 찾지 못했어요. 주소를 다시 확인해 주세요.")
    return msgs


def collect(user, board):
    """(핀 목록, 어디서 왔는지)."""
    local = PINS_ROOT / user
    if local.is_dir():
        pins = []
        for f in local.glob("*/*.json"):
            try:
                pins.append(slim(json.loads(f.read_text(encoding="utf-8"))))
            except (OSError, json.JSONDecodeError):
                continue
        if board:
            want = f"/{user}/{board}/".lower()
            pins = [p for p in pins if quote(unquote(p["board_url"]), safe="/-_.").lower() == want]
        if pins:
            return pins, "local"


    base = f"https://www.pinterest.com/{user}/"
    # ponytail: 보드를 하나씩 차례로 모음. 핀 1,000개에 2분쯤. 느리면 보드별로 동시에
    boards = [base + board + "/"] if board else [m[1] for m in gallery(base) if m[0] == 6]
    seen, pins = set(), []
    for b in boards:
        for m in gallery(b):
            if m[0] == 3 and (pid := m[2].get("id")) not in seen:
                seen.add(pid)
                pins.append(slim(m[2]))
    if not pins:
        raise Problem("핀을 찾지 못했어요. 보드에 핀이 있는지, 계정이 공개인지 확인해 주세요.")
    return pins, "new"


def share(counter, n):
    """상위 n개 + 나머지는 '기타'. 비율 합이 100이 되게."""
    total = sum(counter.values()) or 1
    top = counter.most_common(n)
    rest = total - sum(v for _, v in top)
    rows = [{"name": k, "count": v} for k, v in top] + ([{"name": "기타", "count": rest}] if rest else [])
    for r in rows:
        r["pct"] = round(r["count"] * 100 / total)
    return rows


def summarize(pins):
    colors = Counter(c for p in pins if (c := color_name(p["color"])))
    shapes = Counter(s for p in pins if (s := shape(p["w"], p["h"])))
    sites = Counter(p["site"] for p in pins if p["site"])
    words = Counter(w for p in pins for w in re.findall(r"[a-z]{3,}", p["alt"].lower()) if w not in STOP)
    by_board = {}
    for p in pins:
        by_board.setdefault(p["board"], []).append(p)
    boards = []
    for name, ps in sorted(by_board.items(), key=lambda kv: -len(kv[1]))[:10]:
        c = Counter(x for p in ps if (x := color_name(p["color"])))
        s = Counter(x for p in ps if (x := shape(p["w"], p["h"])))
        d = Counter(p["site"] for p in ps if p["site"])
        boards.append({"name": name, "count": len(ps), "color": c.most_common(1)[0][0] if c else "-",
                       "shape": s.most_common(1)[0][0] if s else "-",
                       "site": d.most_common(1)[0][0] if d else "-"})
    picks = sorted((p for p in pins if p["img"]), key=lambda p: -p["saves"])[:24]
    return {
        "pins": len(pins),
        "boards": len(by_board),
        "uploaded": round(sites["직접 업로드"] * 100 / len(pins)),
        "colors": share(colors, 6),
        "shapes": share(shapes, 3),
        "sites": [{"name": k, "count": v} for k, v in sites.most_common(5)],
        "words": [w for w, _ in words.most_common(12)],
        "boardList": boards,
        "advice": advice(colors, shapes, sites),
        "picks": [{"img": p["img"], "alt": p["alt"], "pin": p["pin"]} for p in picks],
    }


def advice(colors, shapes, sites):
    """숫자에서 바로 나오는 방향만. 분위기 해석은 사람이 사진을 보고 덧붙인다."""
    tips = []
    calm = sum(colors[k] for k in ("흰색/아이보리", "회색", "베이지/갈색")) / (sum(colors.values()) or 1)
    if calm >= 0.5:
        tips.append(f"밝고 조용한 색이 {round(calm * 100)}%예요. 바탕과 글자는 차분하게 두고 강조 색은 한 가지만 써 보세요.")
    elif colors:
        tips.append(f"{colors.most_common(1)[0][0]} 계열을 가장 많이 골랐어요. 이 색을 대표 색으로 잡아 보세요.")
    if shapes and shapes.most_common(1)[0][0] == "세로형":
        tips.append("세로 사진을 가장 많이 저장했어요. 인스타그램 게시물도 4:5 세로로 만들어 보세요.")
    elif shapes:
        tips.append(f"{shapes.most_common(1)[0][0]} 사진을 가장 많이 저장했어요. 이 비율을 기본 틀로 잡아 보세요.")
    ref = [d for d in ("behance.net", "dribbble.com", "notefolio.net") if sites[d]]
    if ref:
        tips.append(f"{', '.join(ref)}에서 저장한 핀도 있어요. 이런 작업을 참고한다면 반듯하게 정리한 화면이 어울려요.")
    return tips


@functools.lru_cache(maxsize=1)  # ponytail: 서버를 켤 때 한 번만 읽음. showcase.json을 고치면 서버를 다시 켠다
def showcase():
    """사례 분석: ref/showcase.json 의 [보드, 번호]를 실제 핀(사진 주소, 대표 색)으로 바꾼다."""
    data = json.loads(SHOWCASE.read_text(encoding="utf-8"))
    user = data["user"]
    with open(HERE / "report" / "pins.csv", encoding="utf-8-sig", newline="") as f:
        files = {(r["board"], int(r["no"])): r["file"] for r in csv.DictReader(f)}

    def pins(refs):
        out = []
        for board, no, *label in refs:
            try:
                meta = PINS_ROOT / user / board / (files[(board, no)] + ".json")
                p = slim(json.loads(meta.read_text(encoding="utf-8")))
            except (KeyError, OSError, json.JSONDecodeError):
                continue  # 지워졌거나 번호가 바뀐 핀은 건너뜀
            if p["img"]:
                out.append({"img": p["img"], "color": p["color"] or "", "alt": p["alt"], "pin": p["pin"],
                            "label": label[0] if label else ""})
        return out

    stats = summarize(collect(user, None)[0])
    return {
        "user": user, "essence": data["essence"], "essence_sub": data["essence_sub"], "prompt": data.get("prompt", ""),
        "pins": stats["pins"], "boards": stats["boards"], "colors": stats["colors"], "shapes": stats["shapes"],
        "hero": pins(data["hero"]),
        "found": [{**f, "refs": pins(f["refs"])} for f in data["found"]],
        "filtered": [{**f, "refs": pins(f["refs"])} for f in data["filtered"]],
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def cors(self):
        """허락한 화면 주소(ALLOW_ORIGINS)에서 온 요청에만 답을 읽게 해 준다"""
        origin = self.headers.get("Origin", "")
        if origin in ALLOW_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        return origin in ALLOW_ORIGINS

    def reply(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.cors()
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def local_only(self):
        # 다른 웹사이트가 내 PC의 이 서버를 몰래 부르는 것(DNS rebinding) 막기. 서버에서는 내 서버 주소만
        return self.headers.get("Host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}", SERVER_HOST)

    def do_OPTIONS(self):
        # 다른 주소의 화면(Cloudflare)이 JSON 을 보내기 전에 묻는 확인 요청
        self.send_response(204 if urlparse(self.path).path == "/api/report" else 404)
        if self.cors():
            self.send_header("Access-Control-Allow-Methods", "POST")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if not self.local_only():
            return self.reply(403, {"error": "허용되지 않은 주소예요."})
        path = urlparse(self.path).path
        page = {"/": "pin-insight-v2.html", "/v2": "pin-insight-v2.html", "/old": "demo.html", "/movo": "demo-movo.html", "/report-sample": "sample-report.html"}.get(path)
        if page:
            return self.reply(200, (HERE / page).read_bytes(), "text/html; charset=utf-8")
        if m := re.fullmatch(r"/assets/([a-z0-9-]+\.webp)", path):  # 생성 이미지 (pin-insight-v2). 이름 모양을 막아 다른 폴더로 못 나감
            f = HERE / "assets" / m[1]
            if f.is_file():
                return self.reply(200, f.read_bytes(), "image/webp")
        if urlparse(self.path).path == "/api/showcase":
            try:
                return self.reply(200, showcase())
            except (OSError, KeyError, ValueError, Problem):
                return self.reply(404, {"error": "사례 분석 자료가 없어요."})
        self.reply(404, {"error": "없는 주소예요."})

    def do_POST(self):
        if not self.local_only() or urlparse(self.path).path != "/api/report":
            return self.reply(404, {"error": "없는 주소예요."})
        length = int(self.headers.get("Content-Length") or 0)
        if not (self.headers.get("Content-Type") or "").startswith("application/json") or not 0 < length <= 2000:
            return self.reply(400, {"error": "잘못된 요청이에요."})
        if not busy.acquire(blocking=False):
            return self.reply(429, {"error": "다른 보드를 모으는 중이에요. 끝난 뒤 다시 시도해 주세요."})
        try:
            url = json.loads(self.rfile.read(length)).get("url", "")
            user, board = parse(str(url))
            pins, source = collect(user, board)
            self.reply(200, {**summarize(pins), "source": source, "user": user,
                             "board": unquote(board) if board else None})
        except Problem as e:
            self.reply(400, {"error": str(e)})
        except subprocess.TimeoutExpired:
            self.reply(504, {"error": "모으는 데 너무 오래 걸려서 멈췄어요. 보드 하나의 주소로 다시 시도해 주세요."})
        except (ValueError, AttributeError):
            self.reply(400, {"error": "잘못된 요청이에요."})
        finally:
            busy.release()


def check():
    assert parse("https://www.pinterest.com/abc_1/") == ("abc_1", None)
    assert parse("https://kr.pinterest.com/abc/%ED%83%80%EC%9D%B4%ED%8F%AC/") == ("abc", "%ED%83%80%EC%9D%B4%ED%8F%AC")
    assert parse("https://www.pinterest.com/abc/타이포/")[1] == "%ED%83%80%EC%9D%B4%ED%8F%AC"
    for bad in ("https://evil.com/abc/", "https://www.pinterest.com/pin/123/", "ftp://pinterest.com/a/", "pinterest", ""):
        try:
            parse(bad)
            raise AssertionError(f"통과하면 안 됨: {bad}")
        except Problem:
            pass
    assert sum(r["pct"] for r in share(Counter(a=1, b=1, c=1), 2)) in (99, 100, 101)


if __name__ == "__main__":
    check()
    url = f"http://127.0.0.1:{PORT}"
    if ON_SERVER:  # Render: 밖에서 들어오는 요청을 받고, 브라우저는 열지 않는다
        print(f"pin insight 서버: {SERVER_HOST or '0.0.0.0'}:{PORT}, 허락한 화면: {sorted(ALLOW_ORIGINS) or '없음'}", flush=True)
        ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        print(f"이미 켜져 있어요: {url}")
        webbrowser.open(url)
        raise SystemExit
    print(f"취향 리포트 데모: {url}  (끄려면 이 창을 닫거나 Ctrl+C)")
    threading.Timer(0.5, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
