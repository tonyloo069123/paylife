"""완성된 영상을 Buffer를 거쳐 유튜브 숏츠와 인스타 릴스에 예약한다.

BUFFER_API_KEY=... python upload.py --check          연결 상태만 확인
BUFFER_API_KEY=... python upload.py scripts/2026-12-28-car-tax.json
"""
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from make import AI_NOTICE, load

HERE = Path(__file__).parent
SERVICES = ("youtube", "instagram")
KST = timezone(timedelta(hours=9))
POST_HOUR = 18  # 매일 저녁 6시. 이미 지났으면 바로 올린다


def buffer(*args, payload=None):
    command = ["npx", "buffer", *args, "--output", "json"]
    if args[0] != "config":
        command += ["--timeout", "300000"]
    if payload is not None:
        command += ["--json", json.dumps(payload, ensure_ascii=False)]
    result = subprocess.run(command, cwd=HERE, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"buffer {' '.join(args)} 실패: {result.stderr.strip()}")
    return json.loads(result.stdout)


def post_payload(service, channel_id, script, asset_id, now):
    tags = " ".join("#" + t for t in script["hashtags"])
    text = f"{script['title']}\n\n{script['description']}\n\n{AI_NOTICE}\n\n{tags}"
    payload = {
        "channelId": channel_id,
        "schedulingType": "automatic",
        "aiAssisted": True,
        "text": text,
        "assets": [{"video": {"id": asset_id}}],
    }
    due = now.astimezone(KST).replace(hour=POST_HOUR, minute=0, second=0, microsecond=0)
    if due > now + timedelta(minutes=10):
        payload |= {"mode": "customScheduled", "dueAt": due.isoformat()}
    else:
        payload["mode"] = "shareNow"
    if service == "youtube":
        payload["metadata"] = {"youtube": {
            "title": script["title"], "categoryId": "27", "type": "short",
            "privacy": "public", "madeForKids": False, "isAiGenerated": True}}
    else:
        payload["metadata"] = {"instagram": {"type": "reel", "shouldShareToFeed": True, "isAiGenerated": True}}
    return payload


def connect():
    """Buffer 조직과 거기 연결된 유튜브·인스타 채널을 찾는다."""
    organizations = buffer("account", "--fields", "organizations.{id,name}")["organizations"]
    if len(organizations) != 1:
        sys.exit("Buffer 조직이 하나가 아니라서 어디에 올릴지 정할 수 없어요.")
    organization = organizations[0]["id"]
    buffer("config", "set", "organizationId", organization)
    found = buffer("channels", "list", "--fields", "id,service,type,isDisconnected,isLocked,isQueuePaused",
                   payload={"organizationId": organization})
    channels = [c for c in (found["items"] if isinstance(found, dict) else found) if c["service"] in SERVICES]
    for service in SERVICES:
        if not any(c["service"] == service for c in channels):
            print(f"::warning::Buffer에 {service} 채널이 없어요.")
    return organization, channels


def check():
    """아무것도 올리지 않고 연결 상태만 본다. 기록이 공개되므로 계정 이름은 찍지 않는다."""
    _, channels = connect()
    for c in channels:
        state = {k: c.get(k) for k in ("type", "isDisconnected", "isLocked", "isQueuePaused")}
        print(f"::notice::{c['service']} 연결됨 {json.dumps(state)}")


def main(path):
    script = load(path)
    video = HERE / "out" / f"{Path(path).stem}.mp4"
    organization, found = connect()
    channels = {c["service"]: c["id"] for c in found}
    if not channels:
        sys.exit("Buffer에 연결된 유튜브·인스타 채널이 없어요.")

    now = datetime.now(timezone.utc)
    asset = None
    failed = False
    for service, channel_id in channels.items():
        # 다시 실행해도 같은 영상을 두 번 올리지 않는다
        recent = buffer("posts", "list", "--limit", "100", "--fields", "items.id,items.text,items.status", payload={
            "organizationId": organization,
            "filter": {"channelIds": [channel_id], "startDate": (now - timedelta(days=30)).isoformat()}})
        if any(p["text"].startswith(script["title"] + "\n") and p["status"] != "error" for p in recent["items"]):
            print(f"{service}: 이미 올렸거나 예약된 영상이라 건너뛰어요.")
            continue
        try:
            asset = asset or buffer("assets", "upload", str(video))[0]["id"]
            payload = post_payload(service, channel_id, script, asset, now)
            result = buffer("posts", "create", payload=payload)
            if not result.get("post", result).get("id"):
                raise RuntimeError(json.dumps(result, ensure_ascii=False))
            print(f"{service}: {payload.get('dueAt', '바로')} 게시로 등록했어요. {json.dumps(result)[:200]}")
        except RuntimeError as error:
            failed = True
            print(f"::error::{service}: {error}")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check()
        sys.exit()
    for script_path in sys.argv[1:]:
        main(script_path)
