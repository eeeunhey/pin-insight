"""핀 정보 파일(.json)만 집계해서 취향 요약표를 만든다. 사진은 열지 않음.
실행: python analyze.py  →  분석결과.md
"""
import colorsys
import json
import re
import sys
from collections import Counter
from pathlib import Path

PINS = Path(__file__).resolve().parent / "pins" / "pinterest" / "eunhye12323"
OUT = Path(__file__).with_name("분석결과.md")

STOP = set("""a an the of in on with and or to for is are this that it its at by from as be
some there their his her them they image images photo picture pictures text says reads
which has have white black background close up top view""".split())


def color_name(hex_):
    """#rrggbb → 한글 색 이름 (대략)."""
    try:
        r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    except (TypeError, ValueError, IndexError):
        return None
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if l > 0.85:
        return "흰색/아이보리"
    if l < 0.15:
        return "검정"
    if s < 0.15:
        return "회색"
    deg = h * 360
    # ponytail: 고정 경계값 색 구분. 더 정확히 하려면 사진에서 직접 팔레트 추출(k-means)
    if 15 <= deg < 50 and (s < 0.45 or l < 0.4):
        return "베이지/갈색"
    for limit, name in ((15, "빨강"), (45, "주황"), (70, "노랑"), (160, "초록"),
                        (200, "청록"), (255, "파랑"), (290, "보라"), (340, "분홍"), (361, "빨강")):
        if deg < limit:
            return name


def shape(w, h):
    if not w or not h:
        return None
    ratio = h / w
    return "세로형" if ratio > 1.15 else "가로형" if ratio < 0.87 else "정사각형"


def pct(counter, n=3):
    """정보가 있는 핀 중에서의 비율 (정보 없는 핀은 분모에서 뺌)."""
    total = sum(counter.values())
    return ", ".join(f"{k} {v * 100 // total}%" for k, v in counter.most_common(n)) or "-"


def site(p):
    d = p.get("domain")
    if not d or "pinterest" in d or "pinimg" in d:
        return None
    return "직접 업로드" if d == "Uploaded by user" else d


def main():
    rows = []
    for board_dir in sorted(p for p in PINS.iterdir() if p.is_dir()):
        pins = []
        for f in board_dir.glob("*.json"):
            try:
                pins.append(json.loads(f.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue  # 깨진 파일은 건너뜀
        if pins:
            rows.append((board_dir.name, pins))
    if not rows:
        sys.exit(f"정보 파일이 없어요: {PINS}")

    total = Counter()
    lines = ["# 핀터레스트 취향 분석 결과", "",
             "> analyze.py가 정보 파일(.json)만 읽어서 만든 표예요. 사진 내용은 보지 않았어요.",
             "> 색깔은 핀터레스트가 정한 **대표 색 1개**를 기준으로 대충 나눈 거예요.", "",
             "## 보드별 요약", "",
             "| 보드 | 핀 수 | 많은 색 | 사진 모양 | 영상 | 많이 저장한 사이트 |",
             "|---|---|---|---|---|---|"]
    all_colors, all_domains, all_words = Counter(), Counter(), Counter()

    for name, pins in sorted(rows, key=lambda r: -len(r[1])):
        n = len(pins)
        colors = Counter(c for p in pins if (c := color_name(p.get("dominant_color"))))
        shapes = Counter(s for p in pins if (s := shape(p.get("width"), p.get("height"))))
        domains = Counter(d for p in pins if (d := site(p)))
        videos = sum(bool(p.get("is_video")) for p in pins)
        for p in pins:
            alt = p.get("auto_alt_text") or p.get("seo_alt_text") or ""
            all_words.update(w for w in re.findall(r"[a-z]{3,}", alt.lower()) if w not in STOP)
        all_colors.update(colors)
        all_domains.update(domains)
        total["pins"] += n
        total["videos"] += videos
        lines.append(f"| {name} | {n} | {pct(colors)} | {pct(shapes, 2)} | {videos} | "
                     f"{', '.join(d for d, _ in domains.most_common(3)) or '-'} |")

    t = total["pins"]
    lines += ["", "## 전체", "",
              f"- 핀 **{t}개**, 보드 **{len(rows)}개**, 그중 영상 핀 {total['videos']}개",
              f"- 많은 색: {pct(all_colors, 6)}",
              f"- 많이 저장한 사이트: {', '.join(f'{d}({c})' for d, c in all_domains.most_common(8))}",
              f"- 이미지 설명에 자주 나온 단어: {', '.join(w for w, _ in all_words.most_common(25))}", ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"저장: {OUT}  (핀 {t}개, 보드 {len(rows)}개)")


if __name__ == "__main__":
    assert color_name("#ffffff") == "흰색/아이보리"
    assert color_name("#000000") == "검정"
    assert color_name("#808080") == "회색"
    assert color_name("#434e2f") == "초록"
    assert color_name("#c8a882") == "베이지/갈색"
    assert color_name("#2050e0") == "파랑"
    assert color_name("bad") is None
    assert shape(720, 1280) == "세로형" and shape(1280, 720) == "가로형" and shape(500, 500) == "정사각형"
    main()
