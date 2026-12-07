"""Phases 5 & 6: host the image on GitHub, then publish to Instagram."""
import base64, time, requests
from config import *

def upload_to_github(path):
    name = path.name
    api = f"https://api.github.com/repos/{GH_REPO}/contents/images/{name}"
    hdr = {"Authorization": f"Bearer {GH_TOKEN}", "Accept": "application/vnd.github+json"}
    r = requests.put(api, headers=hdr, timeout=60, json={
        "message": f"add {name}", "branch": GH_BRANCH,
        "content": base64.b64encode(path.read_bytes()).decode()})
    r.raise_for_status()
    return f"https://raw.githubusercontent.com/{GH_REPO}/{GH_BRANCH}/images/{name}"

def _check(r):
    if not r.ok:
        raise RuntimeError(f"Instagram API {r.status_code}: {r.text[:400]}")
    return r.json()

def create_container(image_url, caption, retries=4):
    for attempt in range(retries):
        try:
            return _check(requests.post(f"{IG_BASE}/{IG_USER_ID}/media", timeout=60, data={
                "image_url": image_url, "caption": caption, "access_token": IG_ACCESS_TOKEN}))["id"]
        except RuntimeError:
            if attempt == retries - 1:
                raise
            time.sleep(15)   # raw.githubusercontent can lag a few seconds after upload

def wait_ready(container_id, timeout=90):
    end = time.time() + timeout
    while time.time() < end:
        s = _check(requests.get(f"{IG_BASE}/{container_id}", timeout=30, params={
            "fields": "status_code", "access_token": IG_ACCESS_TOKEN}))["status_code"]
        print(f"[ig] container status: {s}")
        if s == "FINISHED": return
        if s in ("ERROR", "EXPIRED"): raise RuntimeError(f"Container status {s}")
        time.sleep(5)
    raise TimeoutError("Container not ready in time")

def publish(image_url, caption):
    cid = create_container(image_url, caption)
    wait_ready(cid)
    media_id = _check(requests.post(f"{IG_BASE}/{IG_USER_ID}/media_publish", timeout=60, data={
        "creation_id": cid, "access_token": IG_ACCESS_TOKEN}))["id"]
    print(f"[ig] published media {media_id}")
    return media_id

def insights(media_id):
    data = _check(requests.get(f"{IG_BASE}/{media_id}/insights", timeout=30, params={
        "metric": "reach,likes,comments,saved,shares", "access_token": IG_ACCESS_TOKEN}))
    return {m["name"]: m["values"][0]["value"] for m in data["data"]}
