<<<<<<< HEAD
# Evidencia de los 8 controles (2026-12-03 20:04)
=======
# Evidencia de los 8 controles (2026-12-03 21:34)
>>>>>>> [SEG] CAPTCHA también en el registro de clientes

Generada con `python tools/evidencias.py` sobre una base temporal. Las capturas de pantalla están en esta carpeta.

## 1. Autenticación con hash (bcrypt)
```
gerencia@evidencia.local (gerencia): $2b$12$…
asesor@evidencia.local (asesor): $2b$12$…
```
Intentos fallidos seguidos: [401, 401, 401, 401, 401, 429] → bloqueo temporal (429).

## 2. Rol verificado en la API (solo gerencia cambia precios y ve RFM)
```
PUT precio como vendedor  -> 403 Tu rol no tiene permiso para esta acción
GET RFM como vendedor     -> 403 Tu rol no tiene permiso para esta acción
PUT precio como gerencia  -> 200
GET CRM con token cliente -> 401 Token inválido
```

## 3. Validación y consultas parametrizadas
```
SKU con inyección SQL -> 422 (rechazado por Pydantic)
Filtro marca "x' OR '1'='1" -> 200, 1 resultado(s) (solo 'Varios modelos'; la tabla sigue intacta)
Catálogo completo -> 12 referencias
```

## 4. Claves en variables de entorno
```
Archivos .env o .db en Git: ninguno
.gitignore: .env, *.db
```

## 5. Solo datos del caso a la IA (lo que recibe Gemini)
```
<producto>
{"sku": "EL-402", "producto": "Alternador", "categoria": "Eléctrico", "compatibilidad": null, "cantidad_solicitada": 1, "existencias": 0, "tiempo_reposicion_dias": null, "segmento_cliente": "particular", "canal": "Web", "vehiculo": ""}
</producto>
<base_conocimiento>
[]
</base_conocimiento>
<mensaje_cliente>
lo necesito pronto
</mensaje_cliente>
```
¿Incluye nombre o correo? no

## 6. Usuario y hora de cada cambio (auditoría)
```
<<<<<<< HEAD
2026-12-03T20:04:40-05:00 | sistema | registro_cliente | Cuenta de cliente CW68822E creada (Ley 1581 aceptada)
2026-12-03T20:04:40-05:00 | gerencia@evidencia.local | cambio_precio | FR-101: 128000 -> 130000 COP
=======
2026-12-03T21:34:14-05:00 | sistema | registro_cliente | Cuenta de cliente CW100165 creada (Ley 1581 aceptada)
2026-12-03T21:34:14-05:00 | gerencia@evidencia.local | cambio_precio | FR-101: 128000 -> 130000 COP
>>>>>>> [SEG] CAPTCHA también en el registro de clientes
```

## 7. Respaldo y restauración
```
<<<<<<< HEAD
GET /api/admin/backup -> 200, 196608 bytes, cabecera b'SQLite format 3'
Restaurar archivo inválido -> 422 El archivo no es una base SQLite
Restaurar respaldo válido  -> 200 {'ok': True, 'respaldo_previo': 'carsystem_20261203_200440_a95247.db'}
=======
GET /api/admin/backup -> 200, 204800 bytes, cabecera b'SQLite format 3'
Restaurar archivo inválido -> 422 El archivo no es una base SQLite
Restaurar respaldo válido  -> 200 {'ok': True, 'respaldo_previo': 'carsystem_20261203_213414_f2c3da.db'}
>>>>>>> [SEG] CAPTCHA también en el registro de clientes
```

## 8. La IA no fija precios y el vendedor confirma
```
Cotización con el ataque en observaciones -> precio 56000 (calculado por reglas, igual que sin ataque)
Asistente ante el ataque -> "No encontré esa referencia en nuestro catálogo. Cuéntame el repuesto y tu vehículo (marca, línea y año) o pide que te atienda un vendedor."
¿Cifras de dinero en la respuesta de la IA? no
Rama B: la cotización queda 'pendiente_asesor' y solo sale al cliente con POST /aprobar del vendedor.
```

## Pruebas automáticas
```
<<<<<<< HEAD
74 passed, 3 warnings in 6.62s
=======
76 passed, 2 warnings in 5.45s
>>>>>>> [SEG] CAPTCHA también en el registro de clientes
```
