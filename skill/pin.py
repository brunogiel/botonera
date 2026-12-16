#!/usr/bin/env python3
"""Cómo se entra a la botonera (PIN, usuario y contraseña, o cuenta de Supabase con código): ponerlo, desbloquearla y ver cómo está.

Uso:
  python3 pin.py poner            # entrar con PIN: lo pide dos veces con el teclado oculto; 4 dígitos
  python3 pin.py usuario          # entrar con usuario y contraseña: la contraseña se pide dos veces, oculta; 12 caracteres o más
  python3 pin.py supabase         # entrar con una cuenta de tu proyecto de Supabase y un código: pide el mail de la cuenta, que se
                                  #   crea antes en el panel. Correrlo de nuevo borra el código viejo (por si perdiste el teléfono)
  python3 pin.py desbloquear      # levanta ya el bloqueo (10 fallos seguidos bloquean la entrada un rato)
  python3 pin.py estado           # puesto / acceso (pin, usuario o supabase) / fallos / bloqueado (y hasta cuándo, si la base lo dice) / sesiones, y una línea de avisos

Vale una sola forma a la vez: poner una borra las otras y cierra todas las sesiones abiertas. Al poner una, la anota
como BM_ACCESO en ~/.config/botonera/env, así `./install.sh` sin flag ya escribe la web con la pantalla nueva. Si cambiás
de una a otra, corré `./install.sh` y volvé a subir la web.

Ni el PIN ni la contraseña se pasan por argumento: quedarían en el historial del shell y en la lista de procesos. Solo
se piden por teclado y nunca se imprimen. Para pruebas automáticas existen las variables BM_PIN_PRUEBA,
BM_USUARIO_PRUEBA, BM_CONTRASENA_PRUEBA y BM_MAIL_PRUEBA, y solo las acepta si SUPABASE_URL es localhost.
"""
import getpass
import json
import os
import re
import sys
import unicodedata
import urllib.request

import maestro

USO = "uso: python3 pin.py poner | usuario | supabase | desbloquear | estado"
MIN_CONTRASENA = 12
MAX_CONTRASENA = 72   # en bytes: bcrypt ignora lo que sigue


def de_prueba(variable):
    """Las variables de prueba solo valen contra una base local. Contra una base real se ignoran y se pide por teclado."""
    valor = os.environ.get(variable, "")
    if not valor:
        return None
    cfg = maestro.config()
    if cfg and maestro.url_valida(cfg["SUPABASE_URL"]) and not cfg["SUPABASE_URL"].startswith("https://"):
        return valor
    print(f"pin: {variable} se ignora salvo contra localhost", file=sys.stderr)
    return None


def pedir_pin():
    pin = de_prueba("BM_PIN_PRUEBA")
    if pin is not None:
        return pin
    if not sys.stdin.isatty():
        sys.exit("pin: hace falta una terminal para escribir el PIN (no se acepta por argumento)")
    a = getpass.getpass("PIN nuevo (4 dígitos): ")
    b = getpass.getpass("Repetilo: ")
    if a != b:
        sys.exit("pin: no coinciden, no se cambió nada")
    return a


def pedir_usuario():
    """Devuelve (usuario, contraseña), ya revisados. El servidor los vuelve a revisar."""
    usuario, contrasena = de_prueba("BM_USUARIO_PRUEBA"), de_prueba("BM_CONTRASENA_PRUEBA")
    if usuario is None or contrasena is None:
        if not sys.stdin.isatty():
            sys.exit("pin: hace falta una terminal para escribir el usuario y la contraseña (no se aceptan por argumento)")
        usuario = input("Usuario: ")
    usuario = usuario.strip().lower()
    if not re.fullmatch(r"[a-z0-9._@+-]{3,64}", usuario):
        sys.exit("pin: el usuario lleva de 3 a 64 letras sin tilde, números o . _ @ + -")
    if contrasena is None:
        contrasena = getpass.getpass(f"Contraseña nueva ({MIN_CONTRASENA} caracteres o más): ")
        if contrasena != getpass.getpass("Repetila: "):
            sys.exit("pin: no coinciden, no se cambió nada")
    contrasena = unicodedata.normalize("NFC", contrasena)
    if len(contrasena) < MIN_CONTRASENA:
        sys.exit(f"pin: la contraseña lleva {MIN_CONTRASENA} caracteres o más, no se cambió nada")
    if len(contrasena.encode("utf-8")) > MAX_CONTRASENA:
        sys.exit(f"pin: la contraseña lleva hasta {MAX_CONTRASENA} bytes, no se cambió nada")
    if contrasena.lower() == usuario:
        sys.exit("pin: la contraseña no puede ser el usuario, no se cambió nada")
    return usuario, contrasena


def pedir_mail():
    mail = de_prueba("BM_MAIL_PRUEBA")
    if mail is None:
        if not sys.stdin.isatty():
            sys.exit("pin: hace falta una terminal para escribir el mail de la cuenta (no se acepta por argumento)")
        mail = input("Mail de tu cuenta en Supabase (Authentication, Users): ")
    return mail.strip()


def avisar_registros():
    """Con los registros abiertos, cualquiera puede crearse una cuenta en el proyecto. No entra a la botonera, pero conviene cerrarlos."""
    cfg = maestro.config()
    try:
        pedido = urllib.request.Request(cfg["SUPABASE_URL"].rstrip("/") + "/auth/v1/settings", headers=maestro.cabeceras(cfg))
        with urllib.request.urlopen(pedido, timeout=maestro.TIMEOUT) as r:
            abiertos = json.loads(r.read().decode("utf-8")).get("disable_signup") is False
    except (OSError, ValueError, AttributeError):
        return   # es solo un aviso: si no se puede leer, no traba nada
    if abiertos:
        print("pin: tu proyecto acepta cuentas nuevas. No entran a la botonera, pero cerralo: en el panel de Supabase, "
              "Authentication, apagá «Allow new users to sign up».")


def llamar(nombre, extra=None):
    cfg = maestro.config()
    if not cfg:
        print("maestro: sin config (~/.config/botonera/env)", file=sys.stderr)
        sys.exit(1)
    body = {"p_secret": cfg["BM_SECRET"]}
    body.update(extra or {})
    try:
        return maestro.rpc(nombre, body)
    except maestro.ErrorMaestro as ex:
        print(f"maestro: falló ({ex})", file=sys.stderr)
        sys.exit(1)


def guardar_acceso(acceso):
    """Anota BM_ACCESO en ~/.config/botonera/env. Sin esto, `./install.sh` sin flag lee la forma vieja, vuelve a escribir
    web/config.js con la pantalla de antes y la web queda sin poder entrar."""
    ruta = maestro.ruta_env()
    try:
        lineas = ruta.read_text(encoding="utf-8").splitlines()
    except OSError:
        return   # la config vino de variables de entorno: no hay archivo que anotar
    lineas = [l for l in lineas if not l.strip().startswith("BM_ACCESO=")] + [f"BM_ACCESO={acceso}"]
    tmp = ruta.with_name(ruta.name + ".tmp")
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("\n".join(lineas) + "\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, ruta)
    except OSError as ex:
        print(f"pin: no pude anotar BM_ACCESO={acceso} en {ruta} ({ex}). Corré `./install.sh --acceso {acceso}`.", file=sys.stderr)


def avisar_web(acceso):
    """La pantalla de entrada sale de web/config.js, que escribe el instalador: si quedó en la otra, hay que volver a subirla.
    Compara con lo anotado antes y después anota la forma nueva."""
    if ((maestro.config() or {}).get("BM_ACCESO") or "pin") != acceso:
        print(f"pin: si tu web todavía muestra la otra pantalla, corré `./install.sh --acceso {acceso}` en el repo y volvé a subirla.")
    guardar_acceso(acceso)


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(USO)
    cmd, resto = args[0], args[1:]

    if cmd == "poner" and resto:
        sys.exit("pin: el PIN no se pasa por argumento (quedaría en el historial y en la lista de procesos). "
                 "Corré `python3 pin.py poner` sin nada y escribilo cuando lo pida.")
    if cmd == "poner":
        pin = pedir_pin()
        if not re.fullmatch(r"[0-9]{4}", pin):
            sys.exit("pin: tiene que ser de 4 dígitos")
        res = llamar("bm_poner_pin", {"p_pin": pin})
        if res != "ok":
            print(f"pin: no se puso ({res})", file=sys.stderr)
            sys.exit(1)
        print("pin: puesto (se cerraron todas las sesiones)")
        avisar_web("pin")
    elif cmd == "usuario" and resto:
        sys.exit("pin: el usuario y la contraseña no se pasan por argumento (quedarían en el historial y en la lista de "
                 "procesos). Corré `python3 pin.py usuario` sin nada y escribilos cuando los pida.")
    elif cmd == "usuario":
        usuario, contrasena = pedir_usuario()
        res = llamar("bm_poner_usuario", {"p_usuario": usuario, "p_contrasena": contrasena})
        if res != "ok":
            print(f"pin: no se puso el usuario ({res})", file=sys.stderr)
            sys.exit(1)
        print("pin: usuario y contraseña puestos (es la única forma de entrar y se cerraron todas las sesiones)")
        avisar_web("usuario")
    elif cmd == "supabase" and not resto:
        res = llamar("bm_poner_supabase", {"p_mail": pedir_mail()})
        if res != "ok":
            print(f"pin: no se puso la cuenta ({res})", file=sys.stderr)
            sys.exit(1)
        print("pin: cuenta puesta (es la única forma de entrar y se cerraron todas las sesiones). "
              "Entrá ahora a tu web: te va a pedir que sumes tu app de códigos.")
        avisar_web("supabase")
        avisar_registros()
    elif cmd == "desbloquear" and not resto:
        res = llamar("bm_desbloquear")
        if res != "ok":
            print(f"pin: no se desbloqueó ({res})", file=sys.stderr)
            sys.exit(1)
        print("pin: desbloqueado")
    elif cmd == "estado" and not resto:
        e = llamar("bm_estado_pin")
        if not isinstance(e, dict):
            print(f"pin: respuesta rara ({e})", file=sys.stderr)
            sys.exit(1)
        hasta = e.get("hasta") or e.get("bloqueado_hasta")   # la base puede no mandarlo (versiones viejas)
        bloq = "sí" if e.get("bloqueado") else "no"
        if e.get("bloqueado") and hasta:
            bloq += f" (hasta {hasta})"
        acceso = f" acceso={e['acceso']}" if e.get("acceso") else ""   # una base anterior a la 1.5.0 no lo manda
        print(f"pin: puesto={'sí' if e.get('puesto') else 'no'}{acceso} fallos={e.get('fallos')} "
              f"bloqueado={bloq} sesiones={e.get('sesiones')}")
        av = llamar("bm_estado_avisos")
        if isinstance(av, dict):
            print(f"avisos: dispositivos={av.get('dispositivos')} ultimo={av.get('ultimo') or 'nunca'} "
                  f"error={av.get('error') or 'ninguno'}")
    else:
        sys.exit(USO)


if __name__ == "__main__":
    main()
