"""과제 제출 파일을 만든다: dist/1주차_미션다했다_김은혜.zip

  python -X utf8 build_single.py

zip 안:
  pin-insight-데모.html  더블클릭으로 열림. 사례 분석 + 예시 계정 리포트가 들어 있다 (window.PIN_DATA)
  과제회고.md            dist/과제회고.md 그대로
  서버판/                python 이 있으면 아무 공개 계정이나 실제로 읽어 리포트를 만든다

pins/ 폴더(남의 핀 정보 원본)는 넣지 않는다. 화면에 쓰는 핀 사진 주소와 숫자만 들어간다.

site/ (Cloudflare 공개용, wrangler.jsonc 가 이 폴더만 올린다):
  index.html   소개 화면. 남의 핀 사진 주소를 모두 뺐다 (대표님 결정 전까지 공개하지 않음)
  report.html  취향 리포트. 같은 이유로 핀 사진과 '많이 저장된 핀'을 뺐다
"""
import json
import zipfile

import demo

DIST = demo.HERE / "dist"
PAGE = DIST / "pin-insight-데모.html"
ZIP = DIST / "1주차_미션다했다_김은혜.zip"
HOWTO = """pin insight 서버판: 아무 공개 핀터레스트 계정이나 실제로 읽어 리포트를 만듭니다.

1. Python 3 가 있어야 합니다.
2. 처음 한 번만, 명령창에서:  pip install gallery-dl
3. 「데모 열기.bat」을 더블클릭하면 브라우저가 열립니다 (http://127.0.0.1:8766).
4. 맨 아래 '직접 해 보기'에 공개 프로필이나 보드 주소를 넣습니다. 핀 1,000개에 2분쯤 걸립니다.

읽은 계정 정보는 서버에 남기지 않습니다. 브라우저 탭을 닫으면 사라집니다.
작게 뜬 검은 창을 닫으면 서버가 꺼집니다.
"""


SRC = "pin-insight-v2.html"  # 제출할 화면 (예전 화면은 demo.html)
ASSETS = sorted((demo.HERE / "assets").glob("*.webp"))  # gen_images.py 로 만든 이미지. 없으면 빈 목록


def packed_page(src=SRC):
    show = demo.showcase()
    user = json.loads(demo.SHOWCASE.read_text(encoding="utf-8"))["user"]
    report = {**demo.summarize(demo.collect(user, None)[0]), "user": user, "board": None}
    data = json.dumps({"showcase": show, "report": report, "assets": [a.stem for a in ASSETS]},
                      ensure_ascii=False).replace("</", "<\\/")
    html = (demo.HERE / src).read_text(encoding="utf-8")
    assert html.count("</head>") == 1
    return html.replace("</head>", f"<script>window.PIN_DATA={data}</script></head>")


SITE = demo.HERE / "site"
# 공개판 "직접 해 보기"가 부를 핀 서버(Render) 주소. 예: "https://pin-insight-server.onrender.com". 비어 있으면 안내만 나온다
API = ""


def public_pages():
    """남의 핀 사진 주소를 뺀 공개용 두 쪽"""
    show = demo.showcase()
    show["hero"] = []
    for f in show["found"] + show["filtered"]:
        f["refs"] = []
    user = json.loads(demo.SHOWCASE.read_text(encoding="utf-8"))["user"]
    report = {**demo.summarize(demo.collect(user, None)[0]), "user": user, "board": None, "picks": []}

    def pack(src, data):
        body = json.dumps({**data, "public": True, "api": API, "assets": []}, ensure_ascii=False).replace("</", "<\\/")
        html = (demo.HERE / src).read_text(encoding="utf-8")
        assert "pinimg.com" not in body
        return html.replace("</head>", f"<script>window.PIN_DATA={body}</script></head>")

    (SITE / "assets").mkdir(parents=True, exist_ok=True)
    for a in ASSETS:  # 리포트 페이지 캡처 (assets/report-*.webp). 남의 핀 사진 없는 공개판에서 찍은 것
        (SITE / "assets" / a.name).write_bytes(a.read_bytes())
    (SITE / "index.html").write_text(pack(SRC, {"showcase": show, "report": None}), encoding="utf-8")
    (SITE / "report.html").write_text(pack("sample-report.html", {"showcase": show, "report": report}), encoding="utf-8")
    print("site/index.html, site/report.html")


def main():
    public_pages()
    html = packed_page()
    DIST.mkdir(exist_ok=True)
    PAGE.write_text(html, encoding="utf-8")
    # 예시 리포트. 소개 화면이 창으로 띄운다 (대표님 요청 2026-12-02). 데이터는 소개 화면에 이미 든 것과 같다
    rep = packed_page("sample-report.html")
    (DIST / "취향-리포트.html").write_text(rep, encoding="utf-8")
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(PAGE.name, html)
        z.write(DIST / "과제회고.md", "과제회고.md")
        z.writestr("취향-리포트.html", rep)
        z.writestr("서버판/sample-report.html", rep)  # 서버의 /report-sample. 데이터가 파일 안에 있어 pins/ 없이도 열림
        z.writestr("서버판/demo.html", html)  # 서버도 이 파일을 보여 준다. 사례는 파일 안 데이터, 리포트는 실제로 읽음
        for f in ("demo.py", "analyze.py", "데모 열기.bat"):
            z.write(demo.HERE / f, f"서버판/{f}")
        z.writestr("서버판/읽어 주세요.txt", HOWTO)
        for a in ASSETS:
            z.write(a, f"assets/{a.name}")
            z.write(a, f"서버판/assets/{a.name}")
    with zipfile.ZipFile(ZIP) as z:
        for i in z.infolist():
            print(f"  {i.filename}  {i.file_size // 1024}KB")
    print(f"{ZIP.relative_to(demo.HERE)}")


if __name__ == "__main__":
    main()
