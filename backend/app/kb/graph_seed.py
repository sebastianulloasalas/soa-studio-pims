"""Semilla del grafo de conocimiento: amenazas, riesgos, activos, cláusulas y relaciones."""

THREATS = [
("TH-01","Ransomware","ransomware secuestro cifrado malware extorsion"),
("TH-02","Phishing e ingeniería social","phishing correo suplantacion ingenieria social fraude"),
("TH-03","Acceso no autorizado y credenciales robadas","acceso no autorizado credenciales robadas intrusion contrasenas"),
("TH-04","Fuga o exfiltración de datos","fuga exfiltracion datos filtracion divulgacion leakage"),
("TH-05","Explotación de vulnerabilidades","explotacion vulnerabilidades exploit parches cve"),
("TH-06","Amenaza interna y abuso de privilegios","interna insider abuso privilegios empleado"),
("TH-07","Indisponibilidad o denegación de servicio","caida denegacion servicio dos ddos indisponibilidad"),
("TH-08","Falla de un proveedor","proveedor tercero falla cadena suministro"),
("TH-09","Desastre físico","incendio inundacion sismo corte electrico desastre"),
("TH-10","Pérdida o robo de dispositivos","perdida robo dispositivo portatil movil"),
("TH-11","Incumplimiento legal o regulatorio","incumplimiento legal regulatorio multa sancion"),
("TH-12","Error humano o mala configuración","error humano configuracion incorrecta equivocacion"),
]
RISKS = [
("RS-01","Pérdida de confidencialidad de datos personales","confidencialidad datos personales privacidad"),
("RS-02","Indisponibilidad prolongada del servicio","indisponibilidad interrupcion servicio continuidad"),
("RS-03","Pérdida irrecuperable de información","perdida informacion irrecuperable respaldo"),
("RS-04","Fraude por suplantación de identidad","fraude suplantacion identidad"),
("RS-05","Sanciones y pérdida de confianza de clientes","sanciones reputacion confianza clientes"),
("RS-06","Compromiso de sistemas críticos","compromiso sistemas criticos intrusion"),
("RS-07","Código vulnerable en producción","codigo vulnerable produccion aplicaciones"),
("RS-08","Dependencia crítica de un proveedor","dependencia proveedor critico"),
("RS-09","Robo de propiedad intelectual","propiedad intelectual robo secreto comercial"),
]
ASSETS = [
("AS-01","Servidores y bases de datos","servidores base datos bd infraestructura"),
("AS-02","Aplicaciones web propias","aplicaciones web software sistemas"),
("AS-03","Estaciones de trabajo y portátiles","estaciones trabajo portatiles laptops usuarios"),
("AS-04","Servicios en la nube","nube cloud saas servicios"),
("AS-05","Red corporativa","red corporativa lan wifi"),
("AS-06","Información clasificada y datos personales","informacion clasificada datos personales"),
("AS-07","Instalaciones físicas y centro de datos","instalaciones fisicas centro datos oficinas"),
("AS-08","Código fuente","codigo fuente repositorio"),
]
CLAUSES = [
("CL-5.2","Cláusula 5.2 Política de seguridad"),
("CL-5.3","Cláusula 5.3 Roles, responsabilidades y autoridades"),
("CL-6.1","Cláusula 6.1 Acciones frente a riesgos y oportunidades (incluye el SoA)"),
("CL-7.2","Cláusula 7.2 Competencia"),
("CL-7.3","Cláusula 7.3 Toma de conciencia"),
("CL-7.5","Cláusula 7.5 Información documentada"),
("CL-8.1","Cláusula 8.1 Planificación y control operacional"),
("CL-9.1","Cláusula 9.1 Seguimiento, medición y evaluación"),
("CL-9.2","Cláusula 9.2 Auditoría interna"),
("CL-9.3","Cláusula 9.3 Revisión por la dirección"),
("CL-10.2","Cláusula 10.2 No conformidad y acción correctiva"),
]

MITIGA = {  # amenaza -> controles que la mitigan
"TH-01": ["8.13","8.7","8.8","5.30","6.3","8.22","5.24","8.16"],
"TH-02": ["6.3","8.23","8.5","8.7","5.14","6.8"],
"TH-03": ["5.15","5.16","5.17","5.18","8.2","8.5","8.3","8.15","8.16","7.2"],
"TH-04": ["8.12","8.24","5.12","5.13","5.14","8.11","6.6","8.3","7.7","7.10","8.10"],
"TH-05": ["8.8","8.9","8.19","8.20","8.22","8.29","5.7","8.32"],
"TH-06": ["5.3","8.2","8.15","8.16","6.1","6.4","6.5","5.18","5.4"],
"TH-07": ["8.6","8.14","5.30","8.20","8.21","5.29","7.11"],
"TH-08": ["5.19","5.20","5.21","5.22","5.23","8.30"],
"TH-09": ["7.5","7.11","7.1","7.4","5.29","5.30","8.14","7.12"],
"TH-10": ["8.1","7.9","7.14","7.10","6.7","8.24"],
"TH-11": ["5.31","5.32","5.33","5.34","5.35","5.36","5.10"],
"TH-12": ["8.9","8.32","5.37","6.3","8.19","8.31","8.33","8.28"],
}
PROTEGE = {  # activo -> controles que lo protegen
"AS-01": ["8.13","8.9","8.2","8.14","7.8","7.1","8.15"],
"AS-02": ["8.25","8.26","8.27","8.28","8.29","8.31","8.32"],
"AS-03": ["8.1","8.7","7.7","8.19","5.10"],
"AS-04": ["5.23","5.19","8.24","5.15"],
"AS-05": ["8.20","8.21","8.22","8.23","8.16"],
"AS-06": ["5.12","5.13","5.9","8.12","8.24","5.34"],
"AS-07": ["7.1","7.2","7.3","7.4","7.5","7.6"],
"AS-08": ["8.4","8.28","8.25","8.30"],
}
AMENAZA_ACTIVO = {
"TH-01":["AS-01","AS-03"],"TH-02":["AS-03","AS-06"],"TH-03":["AS-01","AS-04","AS-02"],"TH-04":["AS-06","AS-01"],
"TH-05":["AS-02","AS-01","AS-05"],"TH-06":["AS-06","AS-08"],"TH-07":["AS-05","AS-02","AS-04"],"TH-08":["AS-04"],
"TH-09":["AS-07","AS-01"],"TH-10":["AS-03","AS-06"],"TH-11":["AS-06"],"TH-12":["AS-01","AS-02"],
}
AMENAZA_RIESGO = {
"TH-01":["RS-02","RS-03"],"TH-02":["RS-04","RS-01"],"TH-03":["RS-06","RS-01"],"TH-04":["RS-01","RS-05","RS-09"],
"TH-05":["RS-06","RS-07"],"TH-06":["RS-09","RS-01"],"TH-07":["RS-02"],"TH-08":["RS-08","RS-02"],
"TH-09":["RS-02","RS-03"],"TH-10":["RS-01"],"TH-11":["RS-05"],"TH-12":["RS-07","RS-02"],
}
DEPENDE_DE = [
("5.15","5.16"),("5.17","5.16"),("5.18","5.16"),("8.2","5.18"),("8.5","5.17"),("8.3","5.15"),("5.24","5.2"),
("5.25","5.24"),("5.26","5.25"),("5.27","5.26"),("5.28","5.26"),("5.29","5.30"),("8.16","8.15"),("8.8","8.9"),
("8.25","8.26"),("8.28","8.25"),("8.29","8.25"),("5.20","5.19"),("5.22","5.20"),("5.13","5.12"),("5.14","5.12"),
("8.12","5.12"),("8.11","5.12"),("7.2","7.1"),("7.3","7.1"),("5.12","5.9"),("6.5","6.1"),
]
RELACIONADO = [
("8.13","5.30"),("8.14","5.30"),("8.15","8.17"),("8.9","8.32"),("8.19","8.32"),("8.31","8.32"),("8.33","8.31"),
("5.21","5.19"),("5.23","5.19"),("8.10","5.12"),("6.3","5.4"),("6.2","6.1"),("7.4","7.2"),("7.6","7.3"),
("5.37","8.32"),("5.35","5.36"),("5.36","5.1"),("5.2","5.3"),("5.7","8.8"),("5.7","8.16"),("6.8","5.24"),
("6.8","5.25"),("5.10","5.11"),("8.7","8.23"),("8.24","8.13"),("5.1","5.15"),("5.1","6.3"),
]
EVIDENCIA_CLAUSULA = [
("5.1","CL-5.2"),("5.2","CL-5.3"),("5.4","CL-5.3"),("6.3","CL-7.3"),("6.3","CL-7.2"),("5.37","CL-7.5"),("5.33","CL-7.5"),
("5.35","CL-9.2"),("5.35","CL-9.3"),("5.36","CL-9.1"),("8.16","CL-9.1"),("5.27","CL-10.2"),("5.31","CL-6.1"),
("5.9","CL-6.1"),("8.32","CL-8.1"),("5.8","CL-8.1"),
]
