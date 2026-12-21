-- 1.8.0 · Patear una botonera sin fecha. Se puede correr más de una vez.
--
-- En el sheet «¿Cuándo vuelve?», «Patear» deja la botonera en «Snoozeadas» sin fecha de vuelta: duerme hasta que
-- la despiertes (bm_despertar) o la decidas. Es lo mismo que «En la compu» sin la parte de la compu.
--
--   · bm_snoozear_sin_fecha(p_token, p_clave) -> text: solo sobre una `abierta`. Pone snooze_hasta = now() + 100 años,
--     para_compu_at = null y avisada_at = null. Así todo lo que ya trata como dormida a una botonera con
--     snooze_hasta futuro (los avisos, los vencimientos, «colgadas») la sigue tratando como dormida, sin tocar
--     esas funciones. Devuelve 'abierta' si guardó; si no, el estado actual de la fila ('no_existe' si no hay).
--   · No se toca updated_at: no invalida la p_version de bm_decidir_pin.
--   · No cambia ninguna otra función ni ninguna fila existente. Requiere la migración 20261220000000_bm_para_compu.sql
--     (la columna para_compu_at).

begin;

create or replace function public.bm_snoozear_sin_fecha(p_token text, p_clave text)
returns text language plpgsql security definer set search_path = public, extensions as $$
declare v_estado text;
begin
  perform public.bm_check_token(p_token);
  -- Sin updated_at a propósito: no invalida la p_version de bm_decidir_pin.
  update public.botoneras
     set para_compu_at = null, snooze_hasta = now() + interval '100 years', avisada_at = null
   where clave = p_clave and estado = 'abierta';
  if found then return 'abierta'; end if;
  select estado into v_estado from public.botoneras where clave = p_clave;
  return coalesce(v_estado, 'no_existe');
end $$;

-- La llama la web con la clave pública (anon) + token, como bm_snoozear y bm_para_compu.
revoke all on function public.bm_snoozear_sin_fecha(text, text) from public, anon, authenticated;
grant execute on function public.bm_snoozear_sin_fecha(text, text) to anon;

commit;
