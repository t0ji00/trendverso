"""Agenda en las redes de su marca un video ya aprobado. Uso: agendar_carpeta.py <carpeta de output>"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from studio import social_scheduler as S
for j in S.auto_schedule_run(Path(sys.argv[1]).resolve()):
    print(j["platform"], j["scheduled_at"], j["status"], j.get("remote_url") or "", j.get("error") or "")
