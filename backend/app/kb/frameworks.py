"""Correspondencias REFERENCIALES con NIST CSF 2.0 y CIS Controls v8 (verificar antes de usar en auditoría)."""

NIST = {"GV.OC":"Contexto organizacional","GV.PO":"Políticas","GV.RR":"Roles y responsabilidades","GV.SC":"Cadena de suministro",
        "GV.OV":"Supervisión","ID.AM":"Gestión de activos","ID.RA":"Evaluación de riesgos","ID.IM":"Mejora",
        "PR.AA":"Gestión de identidades y acceso","PR.AT":"Concienciación y formación","PR.DS":"Seguridad de los datos",
        "PR.PS":"Seguridad de plataformas","PR.IR":"Resiliencia de la infraestructura","DE.CM":"Monitoreo continuo",
        "DE.AE":"Análisis de eventos adversos","RS.MA":"Gestión de incidentes","RS.AN":"Análisis de incidentes",
        "RC.RP":"Ejecución de la recuperación"}
CIS = {"1":"Inventario de activos","2":"Inventario de software","3":"Protección de datos","4":"Configuración segura",
       "5":"Gestión de cuentas","6":"Gestión de control de acceso","7":"Gestión de vulnerabilidades","8":"Gestión de registros",
       "9":"Protección de correo y navegador","10":"Defensas contra malware","11":"Recuperación de datos",
       "12":"Gestión de infraestructura de red","13":"Monitoreo y defensa de red","14":"Concienciación y formación",
       "15":"Gestión de proveedores","16":"Seguridad de software de aplicación","17":"Gestión de respuesta a incidentes",
       "18":"Pruebas de penetración"}

MAP = {
"5.1":("GV.PO",[]),"5.2":("GV.RR",[]),"5.7":("ID.RA",[]),"5.9":("ID.AM",["1","2"]),"5.12":("ID.AM",["3"]),
"5.13":("PR.DS",["3"]),"5.14":("PR.DS",["3"]),"5.15":("PR.AA",["6"]),"5.16":("PR.AA",["5"]),"5.17":("PR.AA",["5","6"]),
"5.18":("PR.AA",["5","6"]),"5.19":("GV.SC",["15"]),"5.20":("GV.SC",["15"]),"5.21":("GV.SC",["15"]),"5.22":("GV.SC",["15"]),
"5.23":("GV.SC",["15"]),"5.24":("RS.MA",["17"]),"5.25":("RS.AN",["17"]),"5.26":("RS.MA",["17"]),"5.27":("ID.IM",["17"]),
"5.28":("RS.AN",["17"]),"5.29":("RC.RP",["11"]),"5.30":("RC.RP",["11"]),"5.31":("GV.OC",[]),"5.35":("ID.IM",[]),
"5.36":("GV.OV",[]),"6.3":("PR.AT",["14"]),"6.8":("DE.AE",["17"]),"7.1":("PR.IR",[]),"7.2":("PR.AA",[]),
"7.4":("DE.CM",[]),"7.5":("PR.IR",[]),"7.10":("PR.DS",["3"]),"7.14":("PR.DS",["3"]),"8.1":("PR.PS",["4"]),
"8.2":("PR.AA",["5","6"]),"8.3":("PR.AA",["3","6"]),"8.5":("PR.AA",["5","6"]),"8.7":("PR.PS",["10"]),
"8.8":("ID.RA",["7"]),"8.9":("PR.PS",["4"]),"8.12":("PR.DS",["3"]),"8.13":("PR.DS",["11"]),"8.15":("DE.CM",["8"]),
"8.16":("DE.CM",["13"]),"8.19":("PR.PS",["2"]),"8.20":("PR.IR",["12"]),"8.22":("PR.IR",["12"]),"8.23":("PR.IR",["9"]),
"8.24":("PR.DS",["3"]),"8.25":("PR.PS",["16"]),"8.26":("PR.PS",["16"]),"8.28":("PR.PS",["16"]),"8.29":("PR.PS",["16"]),
"8.32":("PR.PS",["4"]),
}
