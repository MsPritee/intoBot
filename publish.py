"""Phases 5 & 6: host the image on GitHub, then publish to Instagram (per-account credentials)."""
import base64, time, requests
from config import GH_REPO, GH_TOKEN, GH_BRANCH, ig_base

def upload_to_github(path):
    api = f"https://api.github.com/repos/{GH_REPO}/contents/images/{path.name}"
    hdr = {"Authorization": f"Bearer {GH_TOKEN}", "Accept": "application/vnd.github+json"}
    r = requests.put(api, headers=hdr, timeout=60, json={
        "message": f"add {path.name}", "branch": GH_BRANCH, "content": base64.b64encode(path.read_bytes()).decode()})
    r.raise_for_status()
    return f"https://raw.githubusercontent.com/{GH_REPO}/{GH_BRANCH}/images/{path.name}"

def _check(r):
    if not r.ok:
        raise RuntimeError(f"Instagram API {r.status_code}: {r.text[:400]}")
    return r.json()

def create_container(uid, token, image_url, caption, retries=4):
    for attempt in range(retries):
        try:
            return _check(requests.post(f"{ig_base(token)}/{uid}/media", timeout=60, data={
                "image_url": image_url, "caption": caption, "access_token": token}))["id"]
        except RuntimeError:
            if attempt == retries - 1:
                raise
            time.sleep(15)   # raw.githubusercontent can lag a few seconds after upload

def wait_ready(token, container_id, timeout=90, interval=5):
    end = time.time() + timeout
    while time.time() < end:
        j = _check(requests.get(f"{ig_base(token)}/{container_id}", timeout=30,
                                params={"fields": "status_code,status", "access_token": token}))
        s = j["status_code"]
        print(f"[ig] container status: {s}")
        if s == "FINISHED": return
        if s in ("ERROR", "EXPIRED"): raise RuntimeError(f"Container status {s}: {j.get('status', '')}")
        time.sleep(interval)
    raise TimeoutError("Container not ready in time")

def publish(uid, token, image_url, caption):
    if not uid or not token:
        raise RuntimeError("Missing Instagram user id / token secret for this account")
    cid = create_container(uid, token, image_url, caption)
    wait_ready(token, cid)
    media_id = _check(requests.post(f"{ig_base(token)}/{uid}/media_publish", timeout=60,
                                    data={"creation_id": cid, "access_token": token}))["id"]
    print(f"[ig] published media {media_id}")
    return media_id

def insights(token, media_id):
    data = _check(requests.get(f"{ig_base(token)}/{media_id}/insights", timeout=30, params={
        "metric": "reach,likes,comments,saved,shares", "access_token": token}))
    return {m["name"]: m["values"][0]["value"] for m in data["data"]}

def publish_reel(uid, token, video_url, caption, cover_url=None, retries=4):
    """Reels: create a REELS container, wait until Instagram has processed the video, then publish."""
    if not uid or not token:
        raise RuntimeError("Missing Instagram user id / token secret for this account")
    data = {"media_type": "REELS", "video_url": video_url, "caption": caption, "share_to_feed": "true",
            "access_token": token}
    if cover_url:
        data["cover_url"] = cover_url
    for attempt in range(retries):
        try:
            cid = _check(requests.post(f"{ig_base(token)}/{uid}/media", data=data, timeout=60))["id"]
            break
        except RuntimeError:
            if attempt == retries - 1:
                raise
            time.sleep(15)
    wait_ready(token, cid, timeout=480, interval=10)       # video processing takes longer than images
    media_id = _check(requests.post(f"{ig_base(token)}/{uid}/media_publish", timeout=60,
                                    data={"creation_id": cid, "access_token": token}))["id"]
    print(f"[ig] published reel {media_id}")
    return media_id

def _post_retry(url, data, retries=4):
    for attempt in range(retries):
        try:
            return _check(requests.post(url, data=data, timeout=60))["id"]
        except RuntimeError:
            if attempt == retries - 1:
                raise
            time.sleep(15)       # the hosted file can lag a few seconds

def publish_carousel(uid, token, image_urls, caption):
    """2-10 images: one child container per image, then a CAROUSEL container, then publish."""
    if not uid or not token:
        raise RuntimeError("Missing Instagram user id / token secret for this account")
    base = ig_base(token)
    kids = [_post_retry(f"{base}/{uid}/media", {"image_url": u, "is_carousel_item": "true", "access_token": token})
            for u in image_urls]
    for k in kids:
        wait_ready(token, k)
    parent = _post_retry(f"{base}/{uid}/media", {"media_type": "CAROUSEL", "children": ",".join(kids),
                                                  "caption": caption, "access_token": token})
    wait_ready(token, parent, timeout=180)
    media_id = _check(requests.post(f"{base}/{uid}/media_publish", timeout=60,
                                    data={"creation_id": parent, "access_token": token}))["id"]
    print(f"[ig] published carousel {media_id}")
    return media_id
