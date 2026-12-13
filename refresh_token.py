"""Refresh every account's 60-day Instagram token and store it back in its GitHub secret.
Needs: SECRETS_JSON (or env vars) incl. GH_PAT, plus GITHUB_REPOSITORY."""
import base64, os, requests
from nacl import encoding, public
import config, notify

repo, pat = os.environ["GITHUB_REPOSITORY"], config.secret("GH_PAT")
h = {"Authorization": f"Bearer {pat}", "Accept": "application/vnd.github+json"}
k = requests.get(f"https://api.github.com/repos/{repo}/actions/secrets/public-key", headers=h, timeout=30).json()
box = public.SealedBox(public.PublicKey(k["key"].encode(), encoding.Base64Encoder()))

done, seen = [], set()
for key, acc in config.load_accounts(only_enabled=True).items():
    name = acc["ig_token_secret"]
    if name in seen:
        continue
    seen.add(name)
    if config.secret(name).startswith("EAA"):
        print(f"[{key}] Facebook-login token: no refresh needed/possible here, skipped"); continue
    try:
        r = requests.get("https://graph.instagram.com/refresh_access_token", timeout=30,
                         params={"grant_type": "ig_refresh_token", "access_token": config.secret(name)})
        r.raise_for_status()
        enc = base64.b64encode(box.encrypt(r.json()["access_token"].encode())).decode()
        requests.put(f"https://api.github.com/repos/{repo}/actions/secrets/{name}", headers=h, timeout=30,
                     json={"encrypted_value": enc, "key_id": k["key_id"]}).raise_for_status()
        done.append(key); print(f"[{key}] token refreshed")
    except Exception as e:
        print(f"[{key}] refresh FAILED: {e}")
        notify.send(f"⚠️ Instagram token refresh failed for '{key}' - re-generate the token before it expires.")
if done:
    notify.send("🔑 Instagram tokens refreshed: " + ", ".join(done))
