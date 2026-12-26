"""Conecta Trendverso con tu Página de Facebook e Instagram (una sola vez).
Pide dos cosas que pegas tú (no se muestran en pantalla): el token de usuario del Explorador de la API Graph
y la clave secreta de la app. Saca un token de la Página que no caduca y lo guarda en .env junto con los IDs."""
import getpass, json, re, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_ID = __import__("os").environ.get("META_APP_ID", "")
PAGINA = "Trendversotv"
G = "https://graph.facebook.com/v27.0"


def get(url, **p):
    q = urllib.parse.urlencode(p)
    with urllib.request.urlopen(f"{url}?{q}", timeout=60) as r:
        return json.loads(r.read())


def main():
    print("1) Pega el TOKEN DE USUARIO del Explorador de la API Graph y presiona Enter (no se verá):")
    user_tok = getpass.getpass("   Token: ").strip()
    print("2) Pega la CLAVE SECRETA de la app (Configuración de la app > Básica) y presiona Enter (no se verá):")
    secret = getpass.getpass("   Clave secreta: ").strip()
    try:
        largo = get(f"{G}/oauth/access_token", grant_type="fb_exchange_token", client_id=APP_ID,
                    client_secret=secret, fb_exchange_token=user_tok)["access_token"]
        cuentas = get(f"{G}/me/accounts", access_token=largo, fields="id,name,access_token,instagram_business_account")
    except urllib.error.HTTPError as e:
        print("ERROR de Meta:", e.read()[:300].decode(errors="replace")); sys.exit(1)
    pag = next((c for c in cuentas.get("data", []) if c["name"].lower() == PAGINA.lower()), None)
    if not pag:
        print("No encontré la página", PAGINA, "— páginas visibles:", [c["name"] for c in cuentas.get("data", [])]); sys.exit(1)
    ig = (pag.get("instagram_business_account") or {}).get("id", "")
    if not ig:
        ig = (get(f"{G}/{pag['id']}", fields="instagram_business_account", access_token=pag["access_token"])
              .get("instagram_business_account") or {}).get("id", "")
    valores = {"META_APP_ID": APP_ID, "META_PAGE_ID": pag["id"], "META_PAGE_ACCESS_TOKEN": pag["access_token"],
               "INSTAGRAM_USER_ID": ig, "META_USER_TOKEN": largo}
    env = ROOT / ".env"
    txt = env.read_text(encoding="utf-8")
    for k, v in valores.items():
        if re.search(rf"^{k}=.*$", txt, flags=re.M):
            txt = re.sub(rf"^{k}=.*$", f"{k}={v}", txt, flags=re.M)
        else:
            txt += f"\n{k}={v}"
    env.write_text(txt, encoding="utf-8")
    info = get(f"{G}/debug_token", input_token=pag["access_token"], access_token=f"{APP_ID}|{secret}").get("data", {})
    print(f"\nLISTO: Página «{pag['name']}» conectada" + (" con Instagram" if ig else " (SIN Instagram vinculado)") + ".")
    print("Caduca:", "nunca" if not info.get("expires_at") else info.get("expires_at"))
    print("Permisos:", ", ".join(info.get("scopes", [])))


if __name__ == "__main__":
    main()
