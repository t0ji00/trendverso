"""Conecta las cuentas de las tres marcas. Uso: conectar_cuentas.py meta | youtube cine | youtube finanzas"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from studio import cuentas as C, social_scheduler as S
if sys.argv[1] == "meta":
    print("\n".join(C.conectar_meta_cuentas(S._read_env_dict(), S._meta_get)))
else:
    r = S.start_youtube_oauth(sys.argv[2])
    print("YouTube", sys.argv[2], "CONECTADO:", r.get("channel_title"))
