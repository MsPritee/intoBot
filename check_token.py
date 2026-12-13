"""Tells you what kind of Instagram token you have and which IG_USER_ID goes with it. Never prints the token.
Usage (project folder, .env filled in):  python check_token.py   |  or  python check_token.py <account key>"""
import sys, requests, config

acc_key = sys.argv[1] if len(sys.argv) > 1 else next(iter(config.load_accounts()))
acc = config.load_accounts()[acc_key]
uid, tok = config.creds(acc)
print(f"account: {acc_key} | secret names: {acc.get('ig_user_id_secret')} / {acc.get('ig_token_secret')}")
if not tok:
    sys.exit("No token found. Put it in .env as " + str(acc.get("ig_token_secret")))
kind = "Instagram-Login (IGAA...)" if tok.startswith("IG") else "Facebook-Login (EAA...)" if tok.startswith("EAA") else "UNKNOWN"
print(f"token starts with: {tok[:4]}...  length: {len(tok)}  type: {kind}")
if len(tok) < 80:
    print("!! Too short for an access token. Real tokens are 150+ characters. Did you paste an App Secret / App ID / wrong value?")

def call(base, path, **params):
    r = requests.get(f"{base}/{path}", params={**params, "access_token": tok}, timeout=30)
    try: j = r.json()
    except ValueError: j = {"raw": r.text[:200]}
    return r.status_code, j

works = None
for name, base, fields in (("graph.instagram.com", config.IG_BASE, "user_id,username"), ("graph.facebook.com", config.FB_BASE, "id,name")):
    code, j = call(base, "me", fields=fields)
    msg = j.get("error", {}).get("message") if "error" in j else None
    print(f"\n[{name}] /me -> HTTP {code}", f"ERROR: {msg}" if msg else j)
    if not msg:
        works = works or (name, base)
        if "facebook" in name:
            code, j = call(base, "me/accounts", fields="name,instagram_business_account{id,username}")
            for pg in j.get("data", []):
                ig = pg.get("instagram_business_account")
                if ig:
                    print(f"   Page '{pg['name']}' -> Instagram @{ig.get('username')}  IG_USER_ID = {ig['id']}")
            code, j = call(base, "me", fields="instagram_business_account{id,username}")
            ig = j.get("instagram_business_account")
            if ig:
                print(f"   (page token) Instagram @{ig.get('username')}  IG_USER_ID = {ig['id']}")

print("\n--- result ---")
if not works:
    print("Token is rejected by BOTH hosts. It is not a valid access token (wrong value, truncated, expired or revoked). Generate a new one.")
else:
    print(f"Token works on {works[0]}. The bot now picks the host by itself.")
    if uid:
        code, j = call(works[1], uid, fields="username")
        print(f"IG_USER_ID {uid} ->", "OK @" + j["username"] if "username" in j else f"NOT OK: {j.get('error', {}).get('message', j)}")
    else:
        print("IG_USER_ID is empty - set it to the id printed above.")
