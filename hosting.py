"""Public hosting for videos/covers: commit to the repo (media/ folder), delete after use.
If MEDIA_BASE_URL (your Cloudflare Worker URL) is set, URLs go through the Worker, which serves the right video headers."""
import base64, requests
from config import GH_REPO, GH_TOKEN, GH_BRANCH, MEDIA_BASE_URL

def _hdr():
    return {"Authorization": f"Bearer {GH_TOKEN}", "Accept": "application/vnd.github+json"}

def _api(repo_path):
    return f"https://api.github.com/repos/{GH_REPO}/contents/{repo_path}"

def public_url(repo_path):
    if MEDIA_BASE_URL and repo_path.startswith("media/"):
        return f"{MEDIA_BASE_URL.rstrip('/')}/{repo_path}"
    return f"https://raw.githubusercontent.com/{GH_REPO}/{GH_BRANCH}/{repo_path}"

def upload(path, folder="media"):
    """Returns (public_url, repo_path)."""
    repo_path = f"{folder}/{path.name}"
    r = requests.put(_api(repo_path), headers=_hdr(), timeout=180, json={
        "message": f"add {path.name}", "branch": GH_BRANCH, "content": base64.b64encode(path.read_bytes()).decode()})
    r.raise_for_status()
    return public_url(repo_path), repo_path

def delete(repo_path):
    """Remove a hosted file (keeps the repo small). Never raises."""
    try:
        r = requests.get(_api(repo_path), headers=_hdr(), params={"ref": GH_BRANCH}, timeout=30)
        if r.status_code == 404:
            return
        requests.delete(_api(repo_path), headers=_hdr(), timeout=30,
                        json={"message": f"remove {repo_path}", "sha": r.json()["sha"], "branch": GH_BRANCH})
    except Exception as e:
        print(f"[hosting] could not delete {repo_path}: {e}")

def download(url, dest):
    """Fetch a hosted file back (used to change a reel's music without re-rendering)."""
    r = requests.get(url, timeout=180)
    r.raise_for_status()
    dest.write_bytes(r.content)
    return dest

def download_repo(repo_path, dest):
    """Fetch a file from the repo via the GitHub API (no public URL needed)."""
    r = requests.get(_api(repo_path), headers={**_hdr(), "Accept": "application/vnd.github.raw+json"},
                     params={"ref": GH_BRANCH}, timeout=180)
    r.raise_for_status()
    dest.write_bytes(r.content)
    return dest
