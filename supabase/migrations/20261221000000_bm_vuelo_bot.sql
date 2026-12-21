-- El secret de bot puede anotar y cerrar vuelos, solo los suyos. Se puede correr más de una vez.
--
-- Vada (un bot que corre solo) también trabaja en cosas que tardan: sus tareas en curso. Como los obstáculos
-- (bm_obstaculos_bot), sus vuelos entran en la pestaña Sesiones. El bot solo escribe filas cuyo session_id
-- empieza con `bot-` (el mismo prefijo fijo de sus claves); no toca las de las sesiones de Claude Code. La web
-- las pinta con otro color según quién las hace (session_id bot- = Vada). Lo demás del vuelo no cambia.

begin;

create or replace function public.bm_vuelo_anotar(
    p_secret text, p_session_id text, p_titulo text, p_que_hace text, p_proximo text,
    p_estado text default 'trabajando')
returns jsonb language plpgsql security definer set search_path = public, extensions as $$
declare
  v_fila public.bm_vuelo;
  v_rol text := public.bm_rol(p_secret);   -- 'total' o 'bot'; cualquier otra cosa levanta «secret invalido»
begin
  if p_session_id is null or btrim(p_session_id) = '' then
    raise exception 'session_id vacio';
  end if;
  if v_rol = 'bot' and not public.bm_es_bot(p_session_id) then
    raise exception 'rol bot: solo session_id bot-';
  end if;
  if p_estado is null or p_estado not in ('trabajando', 'esperando', 'cerrada') then
    raise exception 'estado invalido';
  end if;

  insert into public.bm_vuelo as v (session_id, titulo, que_hace, proximo, estado, desde, updated_at)
  values (p_session_id, left(coalesce(p_titulo, ''), 140), left(coalesce(p_que_hace, ''), 140),
          left(coalesce(p_proximo, ''), 140), p_estado, now(), now())
  on conflict (session_id) do update
     set titulo     = left(coalesce(p_titulo, ''), 140),
         que_hace   = left(coalesce(p_que_hace, ''), 140),
         proximo    = left(coalesce(p_proximo, ''), 140),
         estado     = excluded.estado,
         desde      = case when v.estado = 'cerrada' then now() else v.desde end,
         updated_at = now()
  returning * into v_fila;

  return jsonb_build_object('session_id', v_fila.session_id, 'estado', v_fila.estado,
                            'desde', v_fila.desde, 'updated_at', v_fila.updated_at);
end $$;

create or replace function public.bm_vuelo_cerrar(p_secret text, p_session_id text)
returns jsonb language plpgsql security definer set search_path = public, extensions as $$
declare
  v_n integer;
  v_rol text := public.bm_rol(p_secret);
begin
  if v_rol = 'bot' and not public.bm_es_bot(p_session_id) then
    raise exception 'rol bot: solo session_id bot-';
  end if;
  update public.bm_vuelo set estado = 'cerrada', updated_at = now() where session_id = p_session_id;
  get diagnostics v_n = row_count;
  return jsonb_build_object('session_id', p_session_id, 'cerrada', v_n > 0);
end $$;

revoke all on function public.bm_vuelo_anotar(text, text, text, text, text, text) from public, authenticated;
grant execute on function public.bm_vuelo_anotar(text, text, text, text, text, text) to anon, service_role;
revoke all on function public.bm_vuelo_cerrar(text, text) from public, authenticated;
grant execute on function public.bm_vuelo_cerrar(text, text) to anon, service_role;

commit;
