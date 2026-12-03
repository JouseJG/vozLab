# Correo auto-hospedado (docker-mailserver)

Servicio `mail` en el `docker-compose.yml`. El backend envia por
`SMTP_HOST=mail` (interno) y desde ahi sale a Internet.

## 1. Requisitos ANTES de poder enviar
- Un **dominio** (compra uno .com/.es en Namecheap, Porkbun, DonDominio, Arsys…).
- El **VPS** con el **puerto 25 saliente habilitado** (muchos lo bloquean: en
  Hetzner/DO hay que pedirlo). Comprueba: `telnet smtp.gmail.com 25` desde el VPS.
- Un **subdominio de correo**, p. ej. `mail.tudominio.com`, y una **IP estatica** del VPS.

## 2. Registros DNS (en el panel de tu dominio)
| Tipo | Nombre        | Valor / contenido                                  |
|------|---------------|----------------------------------------------------|
| A    | `mail`        | IP del VPS                                         |
| MX   | `@` (dominio) | `mail.tudominio.com` prioridad 10                  |
| TXT  | `@`           | `v=spf1 ip4:<IP_VPS> -all`                          |
| TXT  | `default._domainkey` | la clave DKIM que genere docker-mailserver |
| TXT  | `@`           | `v=DMARC1; p=none;` (empezar suave)                 |

Y **PTR / rDNS** en el panel del VPS: apunta la IP → `mail.tudominio.com`
(sin esto, Gmail tira tus correos a spam).

## 3. Arrancar y crear la cuenta remitente
```bash
docker compose up -d mail

# crear el buzon que usara el backend (p.ej. noreply@tudominio.com)
docker compose exec mail setup.sh email add noreply@tudominio.com TU_PASSWORD

# generar DKIM (crea config/opendkim/keys/<dominio>/default.txt)
docker compose exec mail setup.sh config dkim

# reiniciar para aplicar
docker compose restart mail
```
Copia el registro TXT que deja `default.txt` y pegalo en DNS (clave DKIM).

## 4. Configurar el backend (`.env`)
```
SMTP_HOST=mail
SMTP_PORT=587
SMTP_USER=noreply@tudominio.com
SMTP_PASS=TU_PASSWORD
SMTP_FROM=noreply@tudominio.com
SMTP_TLS=true
SMTP_INSECURE=true          # self-signed: no verificar el certificado
MAIL_HOSTNAME=mail.tudominio.com
PUBLIC_URL=https://tudominio.com
```
`SMTP_INSECURE=true` vale porque backend ↔ mail van por la red docker interna.

## 5. Probar
```bash
docker compose up -d backend
curl -X POST http://localhost:8000/admin/requests/<ID>/approve \
  -H "x-api-key: <KEY_ADMIN>" -H 'content-type: application/json' -d '{}'
```
Debe llegar el correo de bienvenida a ese usuario. Comprueba tambien el log:
`docker compose logs -f mail` (veras `postfix/pickup ... status=sent`).

## 6. Diagnóstico de entregabilidad
- https://mail-tester.com (manda un correo y puntua: busca >8).
- `docker compose exec mail setup.sh dns show` y `docker compose exec mail check_env.sh` (dentro del contenedor) revisan SPF/DKIM/PTR.

## Notas
- `SSL_TYPE=self-signed` vale para el envio interno. Si quieres TLS valido hacia
  fuera, cambia a `letsencrypt`/`acme` y saca certificado para `mail.tudominio.com`.
- `ENABLE_RSPAMD=1` filtra spam entrante; `SMTP_BLOCK=0` abre el 25 para recibir.
