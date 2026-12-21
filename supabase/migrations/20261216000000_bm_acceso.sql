-- Botonera 1.5.0 · dos formas más de entrar, además del PIN. Se puede correr más de una vez.
--
--   pin       4 dígitos. Sigue siendo el default: esta migración no cambia nada en una base que ya lo usa.
--   usuario   usuario y contraseña, guardados acá (bm_config).
--
-- De paso, redefine bm_entrar sin su pg_sleep: con la fila pin_fallos ocupada, la espera empujaba un fallo más allá del
-- límite de tiempo de la conexión, la transacción se deshacía y el contador no subía. Así se podía probar sin gastar intentos.
-- Sin la espera, un fallo cuenta siempre; el bloqueo (10 intentos) es el único freno, y el acierto y el fallo tardan casi igual.
--   supabase  mail y contraseña de una cuenta de Supabase Auth, más un código de 6 dígitos de una app (TOTP).
--
-- Vale UNA sola a la vez, y la define qué credencial está puesta:
--   bm_poner_pin, bm_poner_usuario y bm_poner_supabase ponen la suya y borran las otras dos.
-- Así el modo se cumple en la base y no en la pantalla: la clave pública está a la vista, y cualquiera puede llamar a
-- bm_entrar aunque la web no muestre el PIN. Sin hash de PIN guardado, bm_entrar contesta 'sin_pin' y no entra nadie.
--
-- Las tres terminan igual: un token de bm_sesiones que dura 30 días. El resto de la web no se entera de cómo entraste.
--
-- USUARIO. La contraseña se guarda con bcrypt (crypt + gen_salt('bf')), no con sha256: es lento a propósito, por si alguien
-- lee la base. El bloqueo es el mismo del PIN y usa las mismas filas (pin_fallos, pin_bloqueado, pin_bloqueo_hasta,
-- pin_escalon): 10 fallos, 15 minutos, y cada tanda nueva duplica la espera hasta 24 horas. bm_desbloquear sirve para los dos.
-- Diferencia: un fallo cuenta solo si el usuario es el correcto. Quien no sabe el usuario no te puede dejar afuera.
--   bm_entrar_usuario -> {ok:true, token}
--                        {ok:false, motivo:'credenciales'}        usuario o contraseña mal: no dice cuál de los dos
--                        {ok:false, motivo:'bloqueado', hasta, espera_seg}
--                        {ok:false, motivo:'sin_usuario'}         esta base no tiene usuario puesto
--
-- SUPABASE. La contraseña, el código y los límites de intentos son de Supabase Auth; acá no pasa ninguno de los dos.
-- bm_entrar_supabase lee el JWT, que ya viene verificado, y pide dos cosas: que sea TU cuenta (por su id, no por el mail)
-- y que haya pasado el código (aal2). Que el proyecto acepte registros no alcanza para entrar: otra cuenta no es la tuya.
--   bm_entrar_supabase -> {ok:true, token}
--                         {ok:false, motivo:'falta_codigo'}       es tu cuenta, pero solo puso la contraseña
--                         {ok:false, motivo:'otra_cuenta'}
--                         {ok:false, motivo:'sin_supabase'}       esta base no tiene una cuenta puesta
--
-- Filas nuevas en bm_config: usuario, usuario_hash, supabase_uid.

-- Deja la base sin ninguna credencial y sin sesiones, con el bloqueo en cero. La usan las tres bm_poner_*; nadie más.
create or replace function public.bm_acceso_limpiar()
returns void language sql security definer set search_path = public, extensions as $$
  delete from public.bm_config where k in ('pin_sal', 'pin_sha256', 'usuario', 'usuario_hash', 'supabase_uid');
  update public.bm_config set v = '0' where k in ('pin_fallos', 'pin_escalon');
  update public.bm_config set v = '' where k = 'pin_bloqueo_hasta';
  update public.bm_config set v = 'false' where k = 'pin_bloqueado';
  delete from public.bm_sesiones where true;   -- safeupdate pide WHERE
  delete from public.bm_push where true;        -- un cambio de credencial corta los avisos del dispositivo de antes (la web los repone al entrar)
$$;

-- ───────────────────────── usuario y contraseña ─────────────────────────

create or replace function public.bm_poner_usuario(p_secret text, p_usuario text, p_contrasena text)
returns text language plpgsql security definer set search_path = public, extensions as $$
declare
  v_usuario text := lower(btrim(coalesce(p_usuario, '')));
  -- NFC: la misma «ñ» puede llegar escrita de dos formas según el teclado
  v_contrasena text := normalize(coalesce(p_contrasena, ''), NFC);
begin
  perform public.bm_check(p_secret);
  if v_usuario !~ '^[a-z0-9._@+-]{3,64}$' then
    raise exception 'el usuario lleva de 3 a 64 letras sin tilde, numeros o . _ @ + -';
  end if;
  if length(v_contrasena) < 12 then raise exception 'la contrasena lleva 12 caracteres o mas'; end if;
  if octet_length(v_contrasena) > 72 then raise exception 'la contrasena lleva hasta 72 bytes'; end if;   -- bcrypt ignora el resto
  if lower(v_contrasena) = v_usuario then raise exception 'la contrasena no puede ser el usuario'; end if;

  perform 1 from public.bm_config where k = 'pin_fallos' for update;   -- serializa con bm_entrar* y con otro poner
  perform public.bm_acceso_limpiar();
  insert into public.bm_config (k, v) values
    ('usuario', v_usuario), ('usuario_hash', crypt(v_contrasena, gen_salt('bf', 10)));
  return 'ok';
end $$;

create or replace function public.bm_entrar_usuario(p_usuario text, p_contrasena text)
returns jsonb language plpgsql security definer set search_path = public, extensions as $$
declare
  v_usuario text; v_hash text; v_contrasena text := normalize(coalesce(p_contrasena, ''), NFC);
  v_es_usuario boolean; v_es_contrasena boolean;
  v_fallos int; v_token text; v_hasta timestamptz; v_esc int; v_min int;
begin
  -- Serializa los intentos, igual que bm_entrar.
  perform 1 from public.bm_config where k = 'pin_fallos' for update;

  select v into v_usuario from public.bm_config where k = 'usuario';
  select v into v_hash from public.bm_config where k = 'usuario_hash';
  if v_usuario is null or v_hash is null then
    return jsonb_build_object('ok', false, 'motivo', 'sin_usuario');
  end if;

  if (select v from public.bm_config where k = 'pin_bloqueado') = 'true' then
    select nullif(v, '')::timestamptz into v_hasta from public.bm_config where k = 'pin_bloqueo_hasta';
    if v_hasta is null then
      return jsonb_build_object('ok', false, 'motivo', 'bloqueado');
    end if;
    if v_hasta > now() then
      return jsonb_build_object('ok', false, 'motivo', 'bloqueado', 'hasta', v_hasta,
                                'espera_seg', ceil(extract(epoch from (v_hasta - now())))::int);
    end if;
    -- venció: nueva tanda de 10 intentos, con el escalón donde estaba
    update public.bm_config set v = 'false' where k = 'pin_bloqueado';
    update public.bm_config set v = '0' where k = 'pin_fallos';
    update public.bm_config set v = '' where k = 'pin_bloqueo_hasta';
  end if;

  -- El hash se calcula siempre, también con un usuario que no es: si no, la demora diría cuál es el correcto.
  v_es_contrasena := coalesce(crypt(left(v_contrasena, 72), v_hash) = v_hash, false) and octet_length(v_contrasena) <= 72;
  v_es_usuario := lower(btrim(coalesce(p_usuario, ''))) = v_usuario;

  if v_es_usuario and v_es_contrasena then
    update public.bm_config set v = '0' where k in ('pin_fallos', 'pin_escalon');
    v_token := encode(gen_random_bytes(32), 'hex');
    insert into public.bm_sesiones (token_sha256) values (encode(digest(v_token, 'sha256'), 'hex'));
    delete from public.bm_sesiones where expires_at < now();
    return jsonb_build_object('ok', true, 'token', v_token);
  end if;

  if v_es_usuario then
    update public.bm_config set v = (v::int + 1)::text where k = 'pin_fallos' returning v::int into v_fallos;
    if v_fallos >= 10 then
      select coalesce(nullif(v, ''), '0')::int into v_esc from public.bm_config where k = 'pin_escalon';
      v_min := least(15 * (2 ^ least(v_esc, 7))::int, 1440);      -- 15, 30, 60, 120… tope 24 h
      v_hasta := now() + make_interval(mins => v_min);
      update public.bm_config set v = 'true' where k = 'pin_bloqueado';
      update public.bm_config set v = v_hasta::text where k = 'pin_bloqueo_hasta';
      update public.bm_config set v = (v_esc + 1)::text where k = 'pin_escalon';
    end if;
  end if;
  if v_fallos >= 10 then
    return jsonb_build_object('ok', false, 'motivo', 'bloqueado', 'hasta', v_hasta, 'espera_seg', v_min * 60);
  end if;
  return jsonb_build_object('ok', false, 'motivo', 'credenciales');
end $$;

-- ───────────────────────── cuenta de Supabase y código ─────────────────────────

-- La cuenta se crea antes, en el panel de Supabase (Authentication → Users). Acá se anota cuál es.
-- También borra los códigos que tenga dados de alta: la próxima vez que entres, la web te hace dar de alta uno nuevo.
-- Por eso sirve para cuando perdés el teléfono, y descarta lo que alguien haya podido registrar antes que vos.
create or replace function public.bm_poner_supabase(p_secret text, p_mail text)
returns text language plpgsql security definer set search_path = public, extensions as $$
declare v_uid uuid;
begin
  perform public.bm_check(p_secret);
  select u.id into v_uid from auth.users u
   where lower(u.email) = lower(btrim(coalesce(p_mail, ''))) and u.email_confirmed_at is not null and u.deleted_at is null
     and not coalesce(u.is_sso_user, false);
  if v_uid is null then
    raise exception 'no hay una cuenta confirmada con ese mail en Authentication, Users';
  end if;
  perform 1 from public.bm_config where k = 'pin_fallos' for update;   -- serializa con bm_entrar_supabase y con otro poner
  perform public.bm_acceso_limpiar();
  delete from auth.mfa_factors where user_id = v_uid;
  delete from auth.sessions where user_id = v_uid;
  insert into public.bm_config (k, v) values ('supabase_uid', v_uid::text);
  return 'ok';
end $$;

create or replace function public.bm_entrar_supabase()
returns jsonb language plpgsql security definer set search_path = public, extensions as $$
declare
  v_uid text;
  v_jwt jsonb := coalesce(nullif(current_setting('request.jwt.claims', true), ''), '{}')::jsonb;   -- lo verifica PostgREST
  v_token text;
begin
  perform 1 from public.bm_config where k = 'pin_fallos' for update;   -- serializa con los bm_poner_*: no insertar un token mientras se cambia la credencial
  select v into v_uid from public.bm_config where k = 'supabase_uid';
  if v_uid is null then
    return jsonb_build_object('ok', false, 'motivo', 'sin_supabase');
  end if;
  if (v_jwt ->> 'sub') is distinct from v_uid then
    return jsonb_build_object('ok', false, 'motivo', 'otra_cuenta');
  end if;
  if (v_jwt ->> 'aal') is distinct from 'aal2' then
    return jsonb_build_object('ok', false, 'motivo', 'falta_codigo');
  end if;
  -- El JWT vale hasta una hora aunque la sesión ya esté cerrada: se pide que siga abierta.
  if not exists (select 1 from auth.sessions s where s.id::text = v_jwt ->> 'session_id' and s.user_id::text = v_uid) then
    return jsonb_build_object('ok', false, 'motivo', 'otra_cuenta');
  end if;
  v_token := encode(gen_random_bytes(32), 'hex');
  insert into public.bm_sesiones (token_sha256) values (encode(digest(v_token, 'sha256'), 'hex'));
  delete from public.bm_sesiones where expires_at < now();
  return jsonb_build_object('ok', true, 'token', v_token);
end $$;

-- ───────────────────────── PIN ─────────────────────────

-- Como antes, y además borra las otras credenciales: con un PIN puesto se entra solo con el PIN.
create or replace function public.bm_poner_pin(p_secret text, p_pin text)
returns text language plpgsql security definer set search_path = public, extensions as $$
declare v_sal text := encode(gen_random_bytes(16), 'hex');
begin
  perform public.bm_check(p_secret);
  if p_pin is null or p_pin !~ '^[0-9]{4}$' then raise exception 'el PIN son 4 digitos'; end if;
  perform 1 from public.bm_config where k = 'pin_fallos' for update;   -- serializa con bm_entrar* y con otro poner
  perform public.bm_acceso_limpiar();
  insert into public.bm_config (k, v) values
    ('pin_sal', v_sal), ('pin_sha256', encode(digest(v_sal || p_pin, 'sha256'), 'hex'));
  return 'ok';
end $$;

-- bm_entrar, redefinido sin pg_sleep. El resto es igual a la migración del bloqueo temporal.
create or replace function public.bm_entrar(p_pin text)
returns jsonb language plpgsql security definer set search_path = public, extensions as $$
declare
  v_sal text; v_hash text; v_fallos int; v_token text;
  v_hasta timestamptz; v_esc int; v_min int;
begin
  perform 1 from public.bm_config where k = 'pin_fallos' for update;

  select nullif(v, '')::timestamptz into v_hasta from public.bm_config where k = 'pin_bloqueo_hasta';
  if (select v from public.bm_config where k = 'pin_bloqueado') = 'true' then
    if v_hasta is null then
      return jsonb_build_object('ok', false, 'motivo', 'bloqueado');
    end if;
    if v_hasta > now() then
      return jsonb_build_object('ok', false, 'motivo', 'bloqueado', 'hasta', v_hasta,
                                'espera_seg', ceil(extract(epoch from (v_hasta - now())))::int);
    end if;
    update public.bm_config set v = 'false' where k = 'pin_bloqueado';
    update public.bm_config set v = '0' where k = 'pin_fallos';
    update public.bm_config set v = '' where k = 'pin_bloqueo_hasta';
  end if;

  select v into v_sal from public.bm_config where k = 'pin_sal';
  select v into v_hash from public.bm_config where k = 'pin_sha256';
  if v_hash is null then
    return jsonb_build_object('ok', false, 'motivo', 'sin_pin');
  end if;

  if coalesce(p_pin, '') ~ '^[0-9]{4}$' and encode(digest(v_sal || p_pin, 'sha256'), 'hex') = v_hash then
    update public.bm_config set v = '0' where k = 'pin_fallos';
    update public.bm_config set v = '0' where k = 'pin_escalon';
    update public.bm_config set v = '' where k = 'pin_bloqueo_hasta';
    update public.bm_config set v = 'false' where k = 'pin_bloqueado';
    v_token := encode(gen_random_bytes(32), 'hex');
    insert into public.bm_sesiones (token_sha256) values (encode(digest(v_token, 'sha256'), 'hex'));
    delete from public.bm_sesiones where expires_at < now();
    return jsonb_build_object('ok', true, 'token', v_token);
  end if;

  update public.bm_config set v = (v::int + 1)::text where k = 'pin_fallos' returning v::int into v_fallos;
  if v_fallos >= 10 then
    select coalesce(nullif(v, ''), '0')::int into v_esc from public.bm_config where k = 'pin_escalon';
    v_min := least(15 * (2 ^ least(v_esc, 7))::int, 1440);      -- 15, 30, 60, 120… tope 24 h
    v_hasta := now() + make_interval(mins => v_min);
    update public.bm_config set v = 'true' where k = 'pin_bloqueado';
    update public.bm_config set v = v_hasta::text where k = 'pin_bloqueo_hasta';
    update public.bm_config set v = (v_esc + 1)::text where k = 'pin_escalon';
  end if;
  if v_fallos >= 10 then
    return jsonb_build_object('ok', false, 'motivo', 'bloqueado', 'fallos', v_fallos,
                              'hasta', v_hasta, 'espera_seg', v_min * 60);
  end if;
  return jsonb_build_object('ok', false, 'motivo', 'pin_incorrecto', 'fallos', v_fallos);
end $$;

-- ───────────────────────── estado ─────────────────────────

-- Los campos de siempre más `acceso`: 'pin', 'usuario', 'supabase' o null si todavía no hay nada puesto.
-- `puesto` dice si hay con qué entrar, sea cual sea.
create or replace function public.bm_estado_pin(p_secret text)
returns jsonb language plpgsql security definer set search_path = public, extensions as $$
declare
  v_hasta timestamptz;
  v_flag boolean;
  v_vigente boolean;
  v_acceso text;
begin
  perform public.bm_check(p_secret);
  select nullif(v, '')::timestamptz into v_hasta from public.bm_config where k = 'pin_bloqueo_hasta';
  select v::boolean into v_flag from public.bm_config where k = 'pin_bloqueado';
  v_vigente := coalesce(v_flag, false) and (v_hasta is null or v_hasta > now());
  v_acceso := case when exists (select 1 from public.bm_config where k = 'supabase_uid') then 'supabase'
                   when exists (select 1 from public.bm_config where k = 'usuario_hash') then 'usuario'
                   when exists (select 1 from public.bm_config where k = 'pin_sha256') then 'pin' end;
  return jsonb_build_object(
    'puesto', v_acceso is not null,
    'acceso', v_acceso,
    'fallos', case when coalesce(v_flag, false) and not v_vigente then 0
                   else (select v::int from public.bm_config where k = 'pin_fallos') end,
    'bloqueado', v_vigente,
    'bloqueado_hasta', case when v_vigente then v_hasta end,
    'escalon', (select coalesce(nullif(v, ''), '0')::int from public.bm_config where k = 'pin_escalon'),
    'sesiones', (select count(*) from public.bm_sesiones where expires_at > now()));
end $$;

-- ───────────────────────── permisos ─────────────────────────
-- bm_entrar_supabase es la única que puede llamar una cuenta logueada (authenticated), y no la clave pública sola.

revoke all on function public.bm_acceso_limpiar() from public, anon, authenticated;
revoke all on function public.bm_entrar_supabase() from public, anon;
grant execute on function public.bm_entrar_supabase() to authenticated;
revoke all on function public.bm_poner_supabase(text, text) from public, authenticated;
grant execute on function public.bm_poner_supabase(text, text) to anon, service_role;
revoke all on function public.bm_poner_usuario(text, text, text) from public, authenticated;
grant execute on function public.bm_poner_usuario(text, text, text) to anon, service_role;
revoke all on function public.bm_entrar_usuario(text, text) from public, authenticated;
grant execute on function public.bm_entrar_usuario(text, text) to anon, service_role;
revoke all on function public.bm_entrar(text) from public, authenticated;
grant execute on function public.bm_entrar(text) to anon, service_role;
revoke all on function public.bm_poner_pin(text, text) from public, authenticated;
grant execute on function public.bm_poner_pin(text, text) to anon, service_role;
revoke all on function public.bm_estado_pin(text) from public, authenticated;
grant execute on function public.bm_estado_pin(text) to anon, service_role;
