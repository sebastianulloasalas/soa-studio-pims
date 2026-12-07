"""Datos de demostración: 3 usuarios, madurez realista y 3 versiones históricas del SoA.
Ejecutar:  python -m scripts.seed_demo     (o con SEED_DEMO=true al iniciar la API)
NO usar en producción: las credenciales son públicas."""
import random

from app.db import db, init_db
from app.kb.controls_data import CONTROLS
from app.security import hash_password
from app.services import soa

USERS = [("admin@demo.local", "Ada Admin", "admin"), ("analista@demo.local", "Ana Analista", "analista"),
         ("auditor@demo.local", "Aldo Auditor", "auditor")]
PASSWORD = "Demo12345!"
RESP = {"organizacional": "CISO", "personas": "RR. HH.", "fisico": "Servicios generales", "tecnologico": "Jefe de TI"}
NA = {"7.4": "Oficina sin atención al público; el edificio ya cuenta con vigilancia contratada por el propietario.",
      "8.30": "La organización no externaliza desarrollo de software."}


def seed():
    init_db()  # crea el proyecto base (id 1) con sus 93 controles
    rnd = random.Random(27001)
    with db() as c:
        for email, name, role in USERS:
            c.execute("INSERT OR IGNORE INTO users(email,name,password_hash,role) VALUES (?,?,?,?)", (email, name, hash_password(PASSWORD), role))
        final = {}
        for ctl in CONTROLS:
            base = {"organizacional": 3, "personas": 3, "fisico": 3, "tecnologico": 2}[ctl["domain"]]
            m = max(0, min(5, base + rnd.choice([-2, -1, 0, 0, 1, 1, 2]) - (1 if ctl["is_new"] else 0)))
            final[ctl["id"]] = m
        for cid, m in final.items():
            na = cid in NA
            c.execute("UPDATE soa SET applicable=?,justification=?,responsible=?,maturity=?,target=4,updated_at=?,updated_by=? WHERE project_id=1 AND control_id=?",
                      (0 if na else 1, NA.get(cid, "Aplicable según el tratamiento de riesgos vigente"), RESP[next(x["domain"] for x in CONTROLS if x["id"] == cid)], 0 if na else m, soa.now(), "seed", cid))
        for ev in (("8.13", "Informe de última restauración", "", "Prueba trimestral exitosa"), ("5.1", "Política de seguridad v2.1", "", "Aprobada por la gerencia")):
            c.execute("INSERT INTO evidence(project_id,control_id,title,url,note,created_by) VALUES (1,?,?,?,?,?)", (*ev, "seed"))
        # versiones históricas: el cumplimiento sube con el tiempo (se calculan en memoria, sin releer la BD)
        import json
        for label, date, delta in (("Línea base", "2026-03-15 10:00:00", -1), ("Revisión trimestral", "2026-06-20 10:00:00", 0)):
            data = {}
            for cid, m in final.items():
                na = cid in NA
                mm = 0 if na else max(0, min(5, m + delta - (1 if rnd.random() < .4 else 0)))
                data[cid] = {"applicable": not na, "justification": NA.get(cid, "Aplicable según el tratamiento de riesgos vigente"),
                             "responsible": "", "maturity": mm, "target": 4}
            c.execute("INSERT INTO snapshots(project_id,label,created_by,created_at,data) VALUES (1,?,?,?,?)", (label, "seed", date, json.dumps(data)))


if __name__ == "__main__":
    seed()
    print(f"Listo. Usuarios: {[u[0] for u in USERS]}  contraseña: {PASSWORD}")
