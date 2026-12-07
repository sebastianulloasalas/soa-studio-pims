"""Base de conocimiento curada: los 93 controles del Anexo A de ISO/IEC 27001:2022.

Los títulos están en español (aproximados) y los resúmenes son redacción propia, NO texto
literal de la norma. La correspondencia con 2013 sigue el Anexo B de ISO/IEC 27002:2022 y debe
verificarse contra su copia licenciada. Tipo: P=preventivo, D=detectivo, C=correctivo (principal).
"""

DOMAINS = {
    "5": ("organizacional", "Organizacional"),
    "6": ("personas", "Personas"),
    "7": ("fisico", "Físico"),
    "8": ("tecnologico", "Tecnológico"),
}
TIPOS = {"P": "Preventivo", "D": "Detectivo", "C": "Correctivo"}

# (id, nombre, refs 2013 ("" = control nuevo), tipo, resumen, palabras clave)
RAW = [
("5.1","Políticas de seguridad de la información","A.5.1.1,A.5.1.2","P","Definir, aprobar, publicar y revisar la política general y las políticas específicas por tema.","politica gobierno directrices normas lineamientos policy"),
("5.2","Roles y responsabilidades de seguridad","A.6.1.1","P","Asignar y comunicar quién responde por cada tarea de seguridad de la información.","roles responsabilidades responsable ciso raci"),
("5.3","Segregación de funciones","A.6.1.2","P","Separar tareas y áreas de responsabilidad en conflicto para reducir fraude y errores.","segregacion separacion funciones conflicto fraude"),
("5.4","Responsabilidades de la dirección","A.7.2.1","P","La dirección exige al personal aplicar las políticas y procedimientos de seguridad.","direccion gerencia liderazgo compromiso management"),
("5.5","Contacto con las autoridades","A.6.1.3","P","Mantener canales establecidos con autoridades pertinentes para reportar incidentes y atender requerimientos legales.","autoridades policia regulador cert contacto"),
("5.6","Contacto con grupos de interés especial","A.6.1.4","P","Participar en foros y asociaciones de seguridad para mantenerse actualizado.","foros grupos interes asociaciones comunidad"),
("5.7","Inteligencia de amenazas","","P","Recopilar y analizar información sobre amenazas para tomar acciones preventivas.","inteligencia amenazas threat intelligence ioc"),
("5.8","Seguridad en la gestión de proyectos","A.6.1.5,A.14.1.1","P","Integrar la seguridad de la información en todo proyecto desde su inicio.","proyectos gestion proyectos requisitos seguridad project"),
("5.9","Inventario de información y otros activos","A.8.1.1,A.8.1.2","P","Mantener un inventario actualizado de activos de información con propietario asignado.","inventario activos propietario cmdb asset"),
("5.10","Uso aceptable de la información y activos","A.8.1.3,A.8.2.3","P","Establecer y comunicar reglas para el uso adecuado de información y activos.","uso aceptable reglas politica uso acceptable use"),
("5.11","Devolución de activos","A.8.1.4","P","Recuperar los activos de la organización al terminar el empleo o contrato.","devolucion activos baja terminacion offboarding"),
("5.12","Clasificación de la información","A.8.2.1","P","Clasificar la información según confidencialidad, integridad, disponibilidad y requisitos legales.","clasificacion informacion confidencial publico interno classification"),
("5.13","Etiquetado de la información","A.8.2.2","P","Etiquetar la información conforme al esquema de clasificación adoptado.","etiquetado etiquetas rotulado labelling"),
("5.14","Transferencia de información","A.13.2.1,A.13.2.2,A.13.2.3","P","Proteger la información que se intercambia por correo, redes, medios o con terceros.","transferencia intercambio correo envio acuerdos transfer"),
("5.15","Control de acceso","A.9.1.1,A.9.1.2","P","Definir reglas de acceso físico y lógico según requisitos del negocio y de seguridad.","acceso control permisos minimo privilegio access control"),
("5.16","Gestión de identidades","A.9.2.1","P","Administrar el ciclo de vida completo de las identidades de usuarios y sistemas.","identidades usuarios altas bajas iam identity"),
("5.17","Información de autenticación","A.9.2.4,A.9.3.1,A.9.4.3","P","Gestionar la asignación y protección de contraseñas y otros secretos de autenticación.","contrasenas credenciales autenticacion secretos password"),
("5.18","Derechos de acceso","A.9.2.2,A.9.2.5,A.9.2.6","P","Aprovisionar, revisar y retirar derechos de acceso de forma controlada.","derechos acceso revision permisos aprovisionamiento"),
("5.19","Seguridad en las relaciones con proveedores","A.15.1.1","P","Definir procesos para gestionar los riesgos de seguridad asociados a proveedores.","proveedores terceros contratistas supplier vendor"),
("5.20","Seguridad en los acuerdos con proveedores","A.15.1.2","P","Incluir requisitos de seguridad en los contratos con cada proveedor.","acuerdos contratos proveedores clausulas sla"),
("5.21","Seguridad en la cadena de suministro TIC","A.15.1.3","P","Gestionar los riesgos de seguridad en la cadena de productos y servicios TIC.","cadena suministro tic supply chain software terceros"),
("5.22","Seguimiento y revisión de servicios de proveedores","A.15.2.1,A.15.2.2","P","Supervisar, revisar y controlar los cambios en los servicios de proveedores.","seguimiento proveedores revision servicios cambios auditoria proveedor"),
("5.23","Seguridad en el uso de servicios en la nube","","P","Establecer procesos para adquirir, usar y salir de servicios en la nube de forma segura.","nube cloud saas iaas paas aws azure"),
("5.24","Planificación y preparación de la gestión de incidentes","A.16.1.1","C","Definir procesos, roles y comunicación para gestionar incidentes de seguridad.","incidentes planificacion respuesta plan csirt incident"),
("5.25","Evaluación y decisión sobre eventos de seguridad","A.16.1.4","D","Evaluar los eventos reportados y decidir si se clasifican como incidentes.","evaluacion eventos clasificacion triage incidente"),
("5.26","Respuesta a incidentes de seguridad","A.16.1.5","C","Responder a los incidentes conforme a los procedimientos documentados.","respuesta incidentes contencion erradicacion response"),
("5.27","Aprendizaje de los incidentes","A.16.1.6","P","Usar el conocimiento obtenido de los incidentes para reforzar los controles.","aprendizaje lecciones aprendidas post mortem incidentes"),
("5.28","Recopilación de evidencias","A.16.1.7","D","Definir procedimientos para identificar y preservar evidencias de incidentes.","evidencias forense cadena custodia evidence"),
("5.29","Seguridad durante una interrupción","A.17.1.1,A.17.1.2,A.17.1.3","P","Mantener la seguridad de la información durante una disrupción del negocio.","interrupcion contingencia disrupcion continuidad seguridad"),
("5.30","Preparación de las TIC para la continuidad del negocio","","C","Planificar y probar la disponibilidad de las TIC según los objetivos de continuidad.","continuidad tic bcp drp recuperacion rto rpo disponibilidad"),
("5.31","Requisitos legales, regulatorios y contractuales","A.18.1.1,A.18.1.5","P","Identificar y cumplir los requisitos legales y contractuales aplicables.","legal normativa regulatorio contractual cumplimiento compliance"),
("5.32","Derechos de propiedad intelectual","A.18.1.2","P","Proteger los derechos de propiedad intelectual y las licencias de software.","propiedad intelectual licencias software derechos autor"),
("5.33","Protección de registros","A.18.1.3","P","Proteger los registros contra pérdida, destrucción, falsificación y acceso indebido.","registros retencion archivos documentos records"),
("5.34","Privacidad y protección de datos personales","A.18.1.4","P","Cumplir la normativa de privacidad y proteger los datos personales.","privacidad datos personales pii proteccion datos ley gdpr"),
("5.35","Revisión independiente de la seguridad de la información","A.18.2.1","P","Revisar de forma independiente el enfoque de seguridad a intervalos planificados.","revision independiente auditoria externa independent review"),
("5.36","Cumplimiento de políticas, reglas y estándares","A.18.2.2,A.18.2.3","P","Verificar periódicamente que se cumplen las políticas y estándares internos.","cumplimiento politicas estandares revision verificacion"),
("5.37","Procedimientos operativos documentados","A.12.1.1","P","Documentar los procedimientos operativos y ponerlos a disposición de quien los necesita.","procedimientos operativos documentados runbook sop"),
("6.1","Selección de personal","A.7.1.1","P","Verificar los antecedentes de los candidatos antes de incorporarlos.","seleccion antecedentes verificacion candidatos contratacion rrhh screening"),
("6.2","Términos y condiciones de empleo","A.7.1.2","P","Incluir en los contratos las responsabilidades de seguridad del personal.","contrato laboral terminos condiciones empleo responsabilidades"),
("6.3","Concienciación, educación y formación","A.7.2.2","P","Capacitar al personal de forma continua en seguridad de la información.","concienciacion formacion capacitacion entrenamiento phishing awareness training"),
("6.4","Proceso disciplinario","A.7.2.3","P","Contar con un proceso formal para actuar ante violaciones de seguridad.","disciplinario sanciones violaciones politica disciplinary"),
("6.5","Responsabilidades tras la terminación o cambio de empleo","A.7.3.1","P","Definir qué obligaciones de seguridad siguen vigentes tras salir o cambiar de puesto.","terminacion cambio empleo salida obligaciones offboarding"),
("6.6","Acuerdos de confidencialidad","A.13.2.4","P","Firmar y revisar acuerdos de confidencialidad con personal y terceros.","confidencialidad nda acuerdos no divulgacion"),
("6.7","Trabajo remoto","A.6.2.2","P","Proteger la información accedida, procesada o almacenada fuera de las instalaciones.","teletrabajo remoto vpn home office remote working"),
("6.8","Reporte de eventos de seguridad","A.16.1.2,A.16.1.3","D","Ofrecer un canal para que el personal reporte a tiempo eventos sospechosos.","reporte eventos sospechosos canal notificacion reporting"),
("7.1","Perímetros de seguridad física","A.11.1.1","P","Definir y usar perímetros para proteger áreas con información y activos.","perimetro fisico barreras muros areas seguras"),
("7.2","Acceso físico","A.11.1.2,A.11.1.6","P","Proteger las áreas seguras con controles de entrada y puntos de acceso.","acceso fisico entrada tarjetas visitantes recepcion badge"),
("7.3","Seguridad de oficinas, salas e instalaciones","A.11.1.3","P","Diseñar y aplicar seguridad física en oficinas, salas e instalaciones.","oficinas salas instalaciones seguridad fisica"),
("7.4","Monitoreo de la seguridad física","","D","Vigilar de forma continua las instalaciones para detectar accesos no autorizados.","monitoreo fisico camaras cctv alarmas vigilancia"),
("7.5","Protección contra amenazas físicas y ambientales","A.11.1.4","P","Proteger contra incendio, inundación, sismos y otras amenazas externas.","amenazas fisicas ambientales incendio inundacion sismo desastre"),
("7.6","Trabajo en áreas seguras","A.11.1.5","P","Aplicar medidas de seguridad al trabajar dentro de áreas protegidas.","areas seguras trabajo supervision acceso restringido"),
("7.7","Escritorio y pantalla limpios","A.11.2.9","P","Despejar escritorios y bloquear pantallas para evitar la exposición de información.","escritorio limpio pantalla limpia bloqueo clear desk"),
("7.8","Emplazamiento y protección de equipos","A.11.2.1","P","Ubicar los equipos de forma segura reduciendo riesgos ambientales y accesos no autorizados.","equipos emplazamiento ubicacion proteccion hardware"),
("7.9","Seguridad de activos fuera de las instalaciones","A.11.2.6","P","Proteger los activos que salen de las instalaciones de la organización.","activos fuera instalaciones portatiles movil off premises"),
("7.10","Medios de almacenamiento","A.8.3.1,A.8.3.2,A.8.3.3,A.11.2.5","P","Gestionar los medios de almacenamiento durante todo su ciclo de vida.","medios almacenamiento usb discos cintas transporte media"),
("7.11","Servicios de apoyo","A.11.2.2","P","Proteger los equipos ante fallos de energía y otras utilidades.","energia electricidad ups generador climatizacion utilidades"),
("7.12","Seguridad del cableado","A.11.2.3","P","Proteger el cableado de energía y datos contra interceptación e interferencia.","cableado red cables interferencia interceptacion"),
("7.13","Mantenimiento de equipos","A.11.2.4","P","Mantener los equipos correctamente para asegurar su disponibilidad e integridad.","mantenimiento equipos hardware preventivo"),
("7.14","Eliminación o reutilización segura de equipos","A.11.2.7","P","Verificar que los datos se eliminen antes de desechar o reutilizar equipos.","eliminacion reutilizacion borrado seguro destruccion equipos disposal"),
("8.1","Dispositivos de punto final de usuario","A.6.2.1,A.11.2.8","P","Proteger la información en los dispositivos finales de los usuarios.","endpoint dispositivos portatiles moviles byod mdm"),
("8.2","Derechos de acceso privilegiado","A.9.2.3","P","Restringir y controlar la asignación y el uso de accesos privilegiados.","privilegiado administrador root pam privileged"),
("8.3","Restricción de acceso a la información","A.9.4.1","P","Limitar el acceso a información y sistemas según la política de control de acceso.","restriccion acceso informacion necesidad conocer"),
("8.4","Acceso al código fuente","A.9.4.5","P","Gestionar el acceso de lectura y escritura al código fuente y herramientas de desarrollo.","codigo fuente repositorio git acceso desarrollo source code"),
("8.5","Autenticación segura","A.9.4.2","P","Aplicar tecnologías y procedimientos de autenticación acordes al riesgo.","autenticacion mfa 2fa multifactor login secure authentication"),
("8.6","Gestión de la capacidad","A.12.1.3","P","Supervisar y ajustar recursos para cubrir la demanda actual y futura.","capacidad rendimiento recursos demanda escalabilidad capacity"),
("8.7","Protección contra malware","A.12.2.1","P","Implementar detección, prevención y concienciación frente a código malicioso.","malware antivirus edr ransomware virus codigo malicioso"),
("8.8","Gestión de vulnerabilidades técnicas","A.12.6.1,A.18.2.3","P","Identificar, evaluar y tratar las vulnerabilidades técnicas de forma oportuna.","vulnerabilidades parches escaneo parcheo patch cve"),
("8.9","Gestión de la configuración","","P","Definir, documentar y controlar configuraciones seguras de hardware y software.","configuracion hardening linea base baseline cis configuration"),
("8.10","Eliminación de información","","P","Eliminar la información cuando ya no se necesita.","eliminacion informacion borrado retencion deletion"),
("8.11","Enmascaramiento de datos","","P","Ocultar datos sensibles según la política y los requisitos del negocio.","enmascaramiento anonimizacion seudonimizacion masking"),
("8.12","Prevención de fuga de datos","","D","Aplicar medidas para detectar y evitar la divulgación no autorizada de datos.","fuga datos dlp exfiltracion data leakage"),
("8.13","Copias de seguridad de la información","A.12.3.1","C","Realizar y probar copias de respaldo según la política acordada.","respaldo backup copias restauracion recuperacion"),
("8.14","Redundancia de las instalaciones de procesamiento","A.17.2.1","P","Implementar redundancia suficiente para cumplir los requisitos de disponibilidad.","redundancia alta disponibilidad failover cluster"),
("8.15","Registro de eventos","A.12.4.1,A.12.4.2,A.12.4.3","D","Generar, proteger y analizar los registros de actividades y eventos.","logs registro eventos auditoria trazabilidad logging"),
("8.16","Actividades de monitoreo","","D","Monitorear redes y sistemas para detectar comportamientos anómalos.","monitoreo siem deteccion anomalias soc monitoring"),
("8.17","Sincronización de relojes","A.12.4.4","D","Sincronizar los relojes de los sistemas con fuentes de tiempo aprobadas.","relojes sincronizacion ntp hora tiempo clock"),
("8.18","Uso de programas de utilidad privilegiados","A.9.4.4","P","Restringir y controlar las utilidades capaces de eludir los controles del sistema.","utilidades privilegiadas herramientas administracion utility"),
("8.19","Instalación de software en sistemas operativos","A.12.5.1,A.12.6.2","P","Controlar la instalación de software en los sistemas en producción.","instalacion software produccion lista blanca cambios"),
("8.20","Seguridad de redes","A.13.1.1","P","Asegurar, gestionar y controlar las redes y sus dispositivos.","redes firewall seguridad red network"),
("8.21","Seguridad de los servicios de red","A.13.1.2","P","Identificar y exigir mecanismos de seguridad y niveles de servicio de red.","servicios red proveedor red sla vpn network services"),
("8.22","Segregación de redes","A.13.1.3","P","Dividir la red en grupos de servicios, usuarios y sistemas.","segregacion redes segmentacion vlan dmz"),
("8.23","Filtrado web","","P","Gestionar el acceso a sitios web externos para reducir la exposición a contenido malicioso.","filtrado web proxy navegacion sitios web filtering"),
("8.24","Uso de criptografía","A.10.1.1,A.10.1.2","P","Definir e implementar reglas para el uso de criptografía y la gestión de claves.","criptografia cifrado claves pki tls encryption"),
("8.25","Ciclo de vida de desarrollo seguro","A.14.2.1","P","Establecer reglas para el desarrollo seguro de software y sistemas.","desarrollo seguro sdlc devsecops ciclo vida"),
("8.26","Requisitos de seguridad de las aplicaciones","A.14.1.2,A.14.1.3","P","Identificar y aprobar requisitos de seguridad al desarrollar o adquirir aplicaciones.","requisitos aplicaciones seguridad aplicativa owasp"),
("8.27","Arquitectura segura e ingeniería de sistemas","A.14.2.5","P","Aplicar principios de ingeniería segura en toda actividad de desarrollo.","arquitectura segura principios ingenieria diseno"),
("8.28","Codificación segura","","P","Aplicar principios de codificación segura en el desarrollo de software.","codificacion segura codigo revision codigo secure coding sast"),
("8.29","Pruebas de seguridad en desarrollo y aceptación","A.14.2.8,A.14.2.9","D","Definir y ejecutar pruebas de seguridad durante el desarrollo y antes de la aceptación.","pruebas seguridad penetracion aceptacion testing pentest"),
("8.30","Desarrollo externalizado","A.14.2.7","P","Dirigir, supervisar y revisar las actividades de desarrollo externalizado.","desarrollo externalizado outsourcing terceros software"),
("8.31","Separación de entornos de desarrollo, prueba y producción","A.12.1.4,A.14.2.6","P","Separar y proteger los entornos de desarrollo, prueba y producción.","entornos desarrollo pruebas produccion separacion staging"),
("8.32","Gestión de cambios","A.12.1.2,A.14.2.2,A.14.2.3,A.14.2.4","P","Someter los cambios en sistemas y procesos a procedimientos formales de gestión de cambios.","cambios gestion cambios change management cab"),
("8.33","Información de prueba","A.14.3.1","P","Seleccionar, proteger y gestionar adecuadamente los datos usados en pruebas.","datos prueba pruebas informacion test datos reales"),
("8.34","Protección de sistemas durante pruebas de auditoría","A.12.7.1","P","Planificar y acordar las pruebas de auditoría para minimizar el impacto en la operación.","auditoria pruebas sistemas operativos impacto planificar"),
]


def load_controls() -> list[dict]:
    out = []
    for cid, name, refs, tipo, summary, kw in RAW:
        key, label = DOMAINS[cid.split(".")[0]]
        out.append({
            "id": cid, "name": name, "domain": key, "domain_label": label, "tipo": TIPOS[tipo],
            "summary": summary, "keywords": kw, "refs2013": [r for r in refs.split(",") if r], "is_new": not refs,
        })
    return out


CONTROLS = load_controls()
BY_ID = {c["id"]: c for c in CONTROLS}
