"""Refresh the 60-day Instagram token and store it back in the GitHub secret IG_ACCESS_TOKEN.
Needs env: IG_ACCESS_TOKEN, GH_PAT (fine-grained PAT with 'Secrets: read/write'), GITHUB_REPOSITORY."""
import base64, os, requests
from nacl import encoding, public

tok = os.environ["IG_ACCESS_TOKEN"]
r = requests.get("https://graph.instagram.com/refresh_access_token",
                 params={"grant_type": "ig_refresh_token", "access_token": tok}, timeout=30)
r.raise_for_status()
new = r.json()["access_token"]

repo, pat = os.environ["GITHUB_REPOSITORY"], os.environ["GH_PAT"]
h = {"Authorization": f"Bearer {pat}", "Accept": "application/vnd.github+json"}
k = requests.get(f"https://api.github.com/repos/{repo}/actions/secrets/public-key", headers=h, timeout=30).json()
box = public.SealedBox(public.PublicKey(k["key"].encode(), encoding.Base64Encoder()))
enc = base64.b64encode(box.encrypt(new.encode())).decode()
requests.put(f"https://api.github.com/repos/{repo}/actions/secrets/IG_ACCESS_TOKEN", headers=h, timeout=30,
             json={"encrypted_value": enc, "key_id": k["key_id"]}).raise_for_status()
print("Token refreshed and secret updated.")
