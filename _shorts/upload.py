"""완성된 영상을 Buffer에 유튜브 숏츠 초안으로 넣는다. 인스타는 운영자가 직접 올린다.
운영자가 공개하라고 한 영상만 --publish로 그 초안을 게시하거나 예약한다.

BUFFER_API_KEY=... python upload.py --check          연결 상태만 확인
BUFFER_API_KEY=... python upload.py scripts/2026-12-28-car-tax.json
BUFFER_API_KEY=... python upload.py --publish scripts/2026-12-28-car-tax.json
"""
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from make import AI_NOTICE, load

HERE = Path(__file__).parent
SERVICES = ("youtube",)  # 인스타는 운영자가 직접 올린다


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


def draft_payload(service, channel_id, script, asset_id):
    tags = " ".join("#" + t for t in script["hashtags"])
    text = f"{script['title']}\n\n{script['description']}\n\n{AI_NOTICE}\n\n{tags}"
    payload = {
        "channelId": channel_id,
        "schedulingType": "automatic",
        "mode": "addToQueue",
        "saveToDraft": True,  # 운영자가 Buffer에서 보고 직접 예약한다
        "aiAssisted": True,
        "text": text,
        "assets": [{"video": {"id": asset_id}}],
    }
    if service == "youtube":
        payload["metadata"] = {"youtube": {
            "title": script["title"], "categoryId": "27", "type": "short",
            "privacy": "public", "madeForKids": False, "isAiGenerated": True}}
    else:
        payload["metadata"] = {"instagram": {"type": "reel", "shouldShareToFeed": True, "isAiGenerated": True}}
    return payload


def connect():
    """Buffer 조직과 거기 연결된 채널을 찾는다."""
    organizations = buffer("account", "--fields", "organizations.{id,name}")["organizations"]
    if len(organizations) != 1:
        sys.exit("Buffer 조직이 하나가 아니라서 어디에 올릴지 정할 수 없어요.")
    organization = organizations[0]["id"]
    buffer("config", "set", "organizationId", organization)
    found = buffer("channels", "list", "--fields", "id,service,type,timezone,isDisconnected,isLocked,isQueuePaused,postingSchedule.{day,times,paused}",
                   payload={"organizationId": organization})
    channels = [c for c in (found["items"] if isinstance(found, dict) else found) if c["service"] in SERVICES]
    for service in SERVICES:
        if not any(c["service"] == service for c in channels):
            print(f"::warning::Buffer에 {service} 채널이 없어요.")
    return organization, channels


def check():
    """아무것도 올리지 않고 연결 상태만 본다. 기록이 공개되므로 계정 이름은 찍지 않는다."""
    organization, channels = connect()
    limits = {}
    for days in (0, 1):
        date = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
        for item in buffer("dailyPostingLimits", "list", payload={"channelIds": [c["id"] for c in channels], "date": date}):
            limits.setdefault(item["channelId"], []).append({k: item[k] for k in ("sent", "scheduled", "limit", "isAtLimit")})
    for c in channels:
        state = {k: c.get(k) for k in ("type", "timezone", "isDisconnected", "isLocked", "isQueuePaused")}
        state["schedule"] = {d["day"]: d["times"] for d in c.get("postingSchedule") or [] if d["times"] and not d.get("paused")}
        state["limits_today_tomorrow"] = limits.get(c["id"])
        sent = buffer("posts", "list", "--limit", "30", "--fields", "items.{status,sentAt,dueAt,text,externalLink,via,error.message}", payload={
            "organizationId": organization, "filter": {"channelIds": [c["id"]], "status": ["draft", "sent", "sending", "scheduled", "error"]}})
        titles = {json.loads(f.read_text(encoding="utf-8"))["title"] for f in (HERE / "scripts").glob("*.json")}
        state["recent"] = []
        for p in sent["items"]:
            title = (p["text"] or "").split("\n")[0]  # 우리 영상이 아닌 비공개 글의 제목은 찍지 않는다
            shown = title if title in titles or p["status"] == "sent" else "다른 글"
            state["recent"].append([p["status"], p["sentAt"] or p["dueAt"], shown, p["externalLink"], p["via"], (p.get("error") or {}).get("message")])
        print(f"::notice::{c['service']} 연결됨 {json.dumps(state, ensure_ascii=False)}")


def same_posts(organization, channel_id, script):
    """이 채널에 최근 넣은 글 중 제목이 같은 것."""
    start = datetime.now(timezone.utc) - timedelta(days=30)
    recent = buffer("posts", "list", "--limit", "100", "--fields", "items.{id,text,status,externalLink,error.message}", payload={
        "organizationId": organization,
        "filter": {"channelIds": [channel_id], "createdAt": {"start": start.isoformat()},
                   "status": ["draft", "needs_approval", "scheduled", "sending", "sent", "error"]}})
    return [p for p in recent["items"] if (p["text"] or "").startswith(script["title"] + "\n")]


def publish(path):
    """초안을 새로 만든 영상으로 바꿔 게시한다. publish/의 파일에 시각이 적혀 있으면 그때로 예약한다.

    초안이 없으면 만든다. 이미 올라간 영상은 건드리지 않는다. 예약한 영상은 시각만 옮긴다.
    파일에 "초안"이라고 적혀 있으면 예약을 풀고 초안으로 되돌린다."""
    script = load(path)
    note = sorted((HERE / "publish").glob(f"{Path(path).stem}*"))[-1].read_text(encoding="utf-8")
    due = re.search(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+09:00", note)
    hold = "초안" in note
    if due and datetime.fromisoformat(due[0]) < datetime.now(timezone.utc):
        sys.exit("예약 시각이 이미 지났어요.")
    organization, found = connect()
    channels = {c["service"]: c["id"] for c in found}
    if set(channels) != set(SERVICES):
        sys.exit("채널이 연결돼 있지 않아서 게시하지 않았어요.")
    posts = {s: same_posts(organization, c, script) for s, c in channels.items()}
    for service, same in posts.items():
        if len(same) > 1:
            sys.exit(f"{service}에 같은 제목의 글이 {len(same)}개라서 게시하지 않았어요.")
    if hold:
        for service, same in posts.items():
            if same and same[0]["status"] == "scheduled":
                buffer("posts", "edit", payload={"id": same[0]["id"], "saveToDraft": True})
                same = same_posts(organization, channels[service], script)
            status = same[0]["status"] if same else "없음"
            print(f"::{'notice' if status in ('draft', '없음') else 'error'}::{service} 예약 풀기: {script['title']} 상태 {status}")
        return
    # 운영자가 직접 올린 영상은 설명 첫 줄이 글 첫머리에 온다
    opening = script["description"].split("\n")[0]
    for service, channel_id in channels.items():
        by_hand = buffer("posts", "list", "--limit", "100", "--fields", "items.{text,via}", payload={
            "organizationId": organization, "filter": {"channelIds": [channel_id], "status": ["sent"]}})["items"]
        if any(p["via"] == "network" and opening in (p["text"] or "") for p in by_hand):
            sys.exit(f"{service}에 이미 직접 올린 영상이라 예약하지 않았어요.")
    failed = False
    waiting = dict(channels)
    for service, same in posts.items():
        # 실패한 글은 다시 시도한다
        if same and same[0]["status"] not in ("draft", "error") and not (due and same[0]["status"] == "scheduled"):
            continue
        try:
            asset = buffer("assets", "upload", str(HERE / "out" / f"{Path(path).stem}.mp4"))[0]["id"]
            payload = draft_payload(service, channels[service], script, asset) | {"saveToDraft": False}
            payload |= {"mode": "customScheduled", "dueAt": due[0]} if due else {"mode": "shareNow"}
            if same:
                del payload["channelId"]
                payload["id"] = same[0]["id"]
            result = buffer("posts", "edit" if same else "create", payload=payload)
            if not result.get("post", result).get("id"):
                raise RuntimeError(json.dumps(result, ensure_ascii=False))
        except RuntimeError as error:
            failed = True
            del waiting[service]
            print(f"::error::{service}: {error}")
    time.sleep(20)  # 방금 다시 시도한 글이 아직 실패로 보일 수 있다
    for _ in range(40):
        for service, channel_id in list(waiting.items()):
            post = (same_posts(organization, channel_id, script) or [{"status": "아직 없음"}])[0]
            if due and post["status"] == "scheduled":
                print(f"::notice::{service} 예약됨 {due[0]} {script['title']}")
                del waiting[service]
            elif post["status"] == "sent" and post["externalLink"]:
                print(f"::notice::{service} 게시됨 {post['externalLink']}")
                del waiting[service]
            elif post["status"] == "error":
                failed = True
                print(f"::error::{service} 게시 실패: {(post.get('error') or {}).get('message')}")
                del waiting[service]
        if not waiting:
            break
        time.sleep(15)
    for service in waiting:
        failed = True
        print(f"::error::{service}: 10분 안에 게시가 끝나지 않았어요. Buffer에서 확인하세요.")
    if failed:
        sys.exit(1)


def main(path):
    script = load(path)
    video = HERE / "out" / f"{Path(path).stem}.mp4"
    organization, found = connect()
    channels = {c["service"]: c["id"] for c in found}
    if not channels:
        sys.exit("Buffer에 연결된 채널이 없어요.")

    asset = None
    failed = False
    for service, channel_id in channels.items():
        # 다시 실행해도 같은 영상을 두 번 넣지 않는다
        if same_posts(organization, channel_id, script):
            print(f"::notice::{service}: 이미 넣은 영상이라 건너뛰어요.")
            continue
        try:
            asset = asset or buffer("assets", "upload", str(video))[0]["id"]
            result = buffer("posts", "create", payload=draft_payload(service, channel_id, script, asset))
            if not result.get("post", result).get("id"):
                raise RuntimeError(json.dumps(result, ensure_ascii=False))
            print(f"::notice::{service}: 초안으로 넣었어요. 상태: {result.get('post', result).get('status')}")
        except RuntimeError as error:
            failed = True
            print(f"::error::{service}: {error}")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check()
        sys.exit()
    action = publish if sys.argv[1:2] == ["--publish"] else main
    problems = []
    for script_path in sys.argv[1 if action is main else 2:]:
        try:  # 한 편이 실패해도 나머지는 계속한다
            action(script_path)
        except SystemExit as error:
            problems.append(f"{script_path}: {error}")
    if problems:
        print("::error::" + " / ".join(problems))
        sys.exit(1)
