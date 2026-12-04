# Política de seguridad · Carsystem 360

Proyecto académico (Bootcamp 2, mesa B-01). Los controles, el mapeo OWASP Top 10, la Ley 1581 y la lista antes de
publicar están en [docs/seguridad.md](docs/seguridad.md).

## Reportar una vulnerabilidad

No abras un *issue* público. Usa **Security → Report a vulnerability** de este repositorio en GitHub (aviso privado
al equipo). Indica la ruta afectada, cómo reproducirlo y el impacto. Respondemos en máximo 5 días hábiles.

No hagas pruebas que borren o expongan datos de otras personas ni ataques de denegación de servicio.

## Lo que se revisa en cada cambio

- Pruebas automáticas, auditoría de dependencias (`pip-audit`) y búsqueda de secretos en todo el historial en GitHub Actions.
- Dependabot propone las actualizaciones de Python, Docker y acciones.
- Las claves solo viven en `.env` (fuera del repositorio); los usuarios de prueba solo en el formulario docente.
