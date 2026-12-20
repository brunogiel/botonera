-- 1.7.0 · Guardar una botonera para la compu. Se puede correr más de una vez.
--
-- Desde el celu, en el sheet «¿Cuándo vuelve?», «En la compu» deja la botonera guardada para cuando estés frente
-- a la pantalla grande. En el celu duerme en «Snoozeadas» (con un ícono de laptop); en la compu vuelve a su
-- categoría, con una laptop chica.
--
--   · botoneras.para_compu_at (null = no está guardada para la compu).
--   · bm_para_compu(p_token, p_clave) -> text: solo sobre una `abierta`. Pone para_compu_at = now() y
--     snooze_hasta = now() + 100 años (avisada_at = null). Así todo lo que ya trata como dormida a una botonera con
--     snooze_hasta futuro (los avisos, los vencimientos, «colgadas») la sigue tratando como dormida, sin tocar
--     esas funciones. Devuelve 'abierta' si guardó; si no, el estado actual de la fila ('no_existe' si no hay).
--   · Cambian: bm_lista (suma para_compu_at al final), bm_despertar y bm_snoozear (limpian para_compu_at),
--     bm_decidir_pin (decidir la limpia), bm_recibir (una abierta dormida avisa además 'para_compu': true, para
--     esperar.py) y bm_pendientes (devuelve setof botoneras con las columnas a mano: sin sumar la columna nueva
--     se rompe).
--   · No se toca updated_at: no invalida la p_version de bm_decidir_pin.
--   · Ninguna fila existente cambia de valor: la columna nueva queda en null para todas.
--
-- Cada función redefinida es la de la migración anterior más lo marcado con «-- para la compu».

begin;

-- ───────────────────────── columna ─────────────────────────

alter table public.botoneras add column if not exists para_compu_at timestamptz;

-- ───────────────────────── bm_pendientes ─────────────────────────
-- Devuelve setof botoneras con las columnas a mano: con la columna nueva en la tabla hay que listarla al final.
-- Va después del alter table y en la misma transacción.

create or replace function public.bm_pendientes(p_secret text, p_horas integer)
returns setof public.botoneras
language plpgsql
security definer
set search_path = public, extensions
as $$
declare
  v_rol text := public.bm_rol(p_secret);
begin
  return query
    select b.clave, b.session_id, b.sesion_titulo, b.skill, b.proyecto, b.titulo, b.n_items,
           jsonb_build_object('items', coalesce((
             select jsonb_agg(jsonb_strip_nulls(jsonb_build_object('n', i->'n', 'titulo', i->'titulo', 'spec', i->'spec')) order by o)
               from jsonb_array_elements(case when jsonb_typeof(b.datos->'items') = 'array' then b.datos->'items' else '[]'::jsonb end)
                    with ordinality t(i, o)), '[]'::jsonb)) as datos,
           null::text as html,
           b.estado, b.respuesta_texto, b.resumen_aplicado, b.created_at, b.updated_at, b.decided_at,
           b.received_at, b.applied_at, b.espera_motivo, b.esperando_at, b.avisada_at, b.snooze_hasta,
           b.para_compu_at   -- para la compu
      from public.botoneras b
     where b.estado in ('decidida', 'recibida')
       and b.decided_at < now() - make_interval(hours => p_horas)
       and b.applied_at is null
       and (v_rol = 'total' or public.bm_es_bot(b.clave));   -- el bot ve solo lo suyo
end;
$$;

-- ───────────────────────── bm_para_compu ─────────────────────────

create or replace function public.bm_para_compu(p_token text, p_clave text)
returns text language plpgsql security definer set search_path = public, extensions as $$
declare v_estado text;
begin
  perform public.bm_check_token(p_token);
  -- Sin updated_at a propósito: no invalida la p_version de bm_decidir_pin.
  update public.botoneras
     set para_compu_at = now(), snooze_hasta = now() + interval '100 years', avisada_at = null
   where clave = p_clave and estado = 'abierta';
  if found then return 'abierta'; end if;
  select estado into v_estado from public.botoneras where clave = p_clave;
  return coalesce(v_estado, 'no_existe');
end $$;

-- ───────────────────────── bm_snoozear / bm_despertar ─────────────────────────

create or replace function public.bm_snoozear(p_token text, p_clave text, p_hasta timestamptz)
returns text language plpgsql security definer set search_path = public, extensions as $$
declare v_estado text;
begin
  perform public.bm_check_token(p_token);
  if p_hasta is null or p_hasta <= now() or p_hasta >= now() + interval '8 days' then
    raise exception 'hora invalida';
  end if;
  -- Sin updated_at a propósito: no invalida la p_version de bm_decidir_pin.
  update public.botoneras
     set snooze_hasta = p_hasta, avisada_at = null,
         para_compu_at = null   -- para la compu: si estaba guardada y ahora la snoozeás a una hora, manda la hora
   where clave = p_clave and estado = 'abierta';
  if found then return 'abierta'; end if;
  select estado into v_estado from public.botoneras where clave = p_clave;
  return coalesce(v_estado, 'no_existe');
end $$;

create or replace function public.bm_despertar(p_token text, p_clave text)
returns text language plpgsql security definer set search_path = public, extensions as $$
declare v_estado text;
begin
  perform public.bm_check_token(p_token);
  -- avisada_at = now(): vuelve arriba sin push. Solo si de verdad está dormida; si ya despertó sola y el tick
  -- todavía no la avisó, no se le apaga el aviso. Sin updated_at, igual que bm_snoozear.
  update public.botoneras
     set snooze_hasta = now(), avisada_at = now(),
         para_compu_at = null   -- para la compu: despertar también saca la marca
   where clave = p_clave and estado = 'abierta' and snooze_hasta > now();
  if found then return 'abierta'; end if;
  select estado into v_estado from public.botoneras where clave = p_clave;
  return coalesce(v_estado, 'no_existe');
end $$;

-- ───────────────────────── bm_lista ─────────────────────────
-- Devuelve una columna nueva: Postgres no deja cambiar el tipo de retorno con create or replace.

drop function if exists public.bm_lista(text);
create function public.bm_lista(p_token text)
returns table(clave text, session_id text, sesion_titulo text, skill text, proyecto text, titulo text,
  n_items integer, estado text, resumen_aplicado text, created_at timestamptz, updated_at timestamptz,
  decided_at timestamptz, received_at timestamptz, applied_at timestamptz, espera_motivo text, esperando_at timestamptz,
  snooze_hasta timestamptz, llegada timestamptz, para_compu_at timestamptz)   -- para la compu: la última
language plpgsql security definer set search_path = public, extensions as $$
begin
  perform public.bm_check_token(p_token);
  return query select b.clave, b.session_id, b.sesion_titulo, b.skill, b.proyecto, b.titulo, b.n_items,
    b.estado, b.resumen_aplicado, b.created_at, b.updated_at, b.decided_at, b.received_at, b.applied_at,
    b.espera_motivo, b.esperando_at,
    b.snooze_hasta,
    case when b.snooze_hasta is not null and b.snooze_hasta <= now()
         then greatest(b.created_at, b.snooze_hasta)
         else b.created_at end,
    b.para_compu_at   -- para la compu
    from public.botoneras b order by b.created_at desc;
end $$;

-- ───────────────────────── bm_decidir_pin ─────────────────────────

create or replace function public.bm_decidir_pin(p_token text, p_clave text, p_respuesta text,
  p_version timestamptz default null)
returns text language plpgsql security definer set search_path = public, extensions as $$
declare v_estado text;
begin
  perform public.bm_check_token(p_token);
  if p_respuesta is null
     or left(p_respuesta, length('/botonera respuesta · ' || p_clave)) <> ('/botonera respuesta · ' || p_clave) then
    raise exception 'respuesta invalida';
  end if;
  -- La tanda se republicó mientras decidías: no se pisa con una respuesta a la versión vieja.
  if p_version is not null and exists (
       select 1 from public.botoneras
        where clave = p_clave
          and date_trunc('milliseconds', updated_at) <> date_trunc('milliseconds', p_version)) then
    return 'cambio';
  end if;
  update public.botoneras
     set estado = 'decidida', respuesta_texto = p_respuesta, decided_at = now(),
         snooze_hasta = case when snooze_hasta > now() then null else snooze_hasta end,   -- decidir una dormida la despierta; una que ya despertó conserva su snooze_hasta (su llegada no cambia)
         para_compu_at = null   -- para la compu: al enviar deja de estar guardada
   where clave = p_clave and estado = 'abierta';
  if found then return 'decidida'; end if;
  select estado into v_estado from public.botoneras where clave = p_clave;
  return v_estado;
end $$;

-- ───────────────────────── bm_recibir ─────────────────────────

create or replace function public.bm_recibir(p_secret text, p_clave text)
returns jsonb language plpgsql security definer set search_path = public, extensions as $$
declare
  v_resp text;
  v_estado text;
  v_rol text := public.bm_rol(p_secret);
  v_snooze timestamptz;
  v_compu timestamptz;   -- para la compu
begin
  if v_rol = 'bot' and not public.bm_es_bot(p_clave) then
    raise exception 'rol bot: solo claves bot-';
  end if;
  update public.botoneras
     set estado = 'recibida', received_at = now()
   where clave = p_clave and estado = 'decidida'
   returning respuesta_texto into v_resp;
  if found then
    return jsonb_build_object('estado', 'recibida', 'respuesta_texto', v_resp, 'reentrega', false);
  end if;

  select estado, respuesta_texto, snooze_hasta, para_compu_at into v_estado, v_resp, v_snooze, v_compu   -- para la compu: + para_compu_at
    from public.botoneras where clave = p_clave;
  if not found then
    return jsonb_build_object('estado', 'no_existe');
  end if;
  -- Si un esperar.py murió después de recibir y se relanza, vuelve a entregar la respuesta (marcada como reentrega).
  if v_estado = 'recibida' then
    return jsonb_build_object('estado', 'recibida', 'respuesta_texto', v_resp, 'reentrega', true);
  end if;
  -- Una abierta dormida avisa hasta cuándo (UTC ISO 8601 con milis, estable para comparar strings).
  if v_estado = 'abierta' and v_snooze is not null and v_snooze > now() then
    return jsonb_build_object('estado', v_estado,
      'snooze_hasta', to_char(v_snooze at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"'))
      || case when v_compu is not null then jsonb_build_object('para_compu', true) else '{}'::jsonb end;   -- para la compu
  end if;
  return jsonb_build_object('estado', v_estado);
end $$;

-- ───────────────────────── permisos ─────────────────────────
-- bm_para_compu y bm_lista (recreada) los llama la web con la clave pública (anon) + token, como bm_snoozear.
-- Las demás son create or replace: conservan los grants que ya tenían.

revoke all on function public.bm_para_compu(text, text) from public, anon, authenticated;
revoke all on function public.bm_lista(text) from public, anon, authenticated;
grant execute on function
  public.bm_para_compu(text, text),
  public.bm_lista(text)
to anon;

commit;
