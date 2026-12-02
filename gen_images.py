"""image-plan.json 대로 Gemini API에서 이미지를 만든다. 원칙: 이미지 생성 원칙.md

  python gen_images.py --dry            프롬프트만 보여 준다 (요청 안 함, 돈 안 듦)
  python gen_images.py hero-pin         한 자리만 만든다
  python gen_images.py                  아직 없는 자리를 전부 만든다
  python gen_images.py hero-pin --force 이미 있어도 다시 만든다
  python gen_images.py --plan carousel-plan.json   캐러셀 6장 사진 (AI 예시)

키는 환경 변수 GEMINI_API_KEY 에서 읽는다. 파일에 적지 않는다.
"""
import base64, json, os, sys
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "assets"


def prompt_for(plan, slot):
    return f"{slot['subject']}\n\n{plan['style']}\n\n{plan['reference_note']}"


def main(args):
    # --plan carousel-plan.json 처럼 다른 계획 파일을 쓸 수 있다 (기본: image-plan.json)
    plan_file = args[args.index("--plan") + 1] if "--plan" in args else "image-plan.json"
    if "--plan" in args:
        args = args[:args.index("--plan")] + args[args.index("--plan") + 2:]
    plan = json.loads((HERE / plan_file).read_text(encoding="utf-8"))
    ids = [a for a in args if not a.startswith("--")]
    slots = [s for s in plan["slots"] if not ids or s["id"] in ids]
    if ids and len(slots) != len(ids):
        sys.exit(f"모르는 자리: {set(ids) - {s['id'] for s in slots}}")
    if "--dry" in args:
        for s in slots:
            print(f"== {s['id']} ({s['where']})\n{prompt_for(plan, s)}\n")
        return
    if not os.environ.get("GEMINI_API_KEY"):
        sys.exit("GEMINI_API_KEY 가 없습니다. 키를 넣고 VS Code를 다시 켜 주세요.")

    from google import genai
    from PIL import Image

    client = genai.Client()
    refs = [{"type": "image", "mime_type": "image/png",
             "data": base64.b64encode((HERE / r).read_bytes()).decode()} for r in plan["refs"]]
    (OUT / "raw").mkdir(parents=True, exist_ok=True)
    for s in slots:
        webp = OUT / f"{s['id']}.webp"
        if webp.exists() and "--force" not in args:
            print(f"건너뜀 {s['id']} (이미 있음, 다시 만들려면 --force)")
            continue
        text = prompt_for(plan, s)
        it = client.interactions.create(
            model=plan["model"],
            input=[{"type": "text", "text": text}, *refs],
            response_format={"type": "image", "aspect_ratio": s["aspect_ratio"], "image_size": "1K"},
        )
        if not it.output_image:
            print(f"실패 {s['id']}: 이미지가 오지 않았습니다")
            continue
        raw = OUT / "raw" / f"{s['id']}.png"
        raw.write_bytes(base64.b64decode(it.output_image.data))
        (OUT / "raw" / f"{s['id']}.txt").write_text(f"{plan['model']}\n\n{text}", encoding="utf-8")
        # ponytail: 바탕을 오려 내지 않고 페이지와 같은 크림색 그대로 쓴다. 어두운 면 위에 올릴 자리가 생기면 그때 오려 내기를 넣는다.
        Image.open(raw).save(webp, "WEBP", quality=90)
        print(f"완료 {s['id']} -> {webp.relative_to(HERE)}")


if __name__ == "__main__":
    main(sys.argv[1:])
