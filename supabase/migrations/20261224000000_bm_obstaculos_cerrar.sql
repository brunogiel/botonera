-- Bloqueos sin repetidas y sin resueltas colgadas. Se puede correr más de una vez.
--
--   · Publicar: además del mismo título, un abierto con el mismo comando es el mismo obstáculo.
--   · bm_obstaculos_abiertos(p_secret)          -> [{id, titulo, frena, link, comando, estado, comentario, creado_at}]
--   · bm_obstaculo_cerrar(p_secret, id, nota)   -> {id, cerrado}: el agente comprobó que ya está hecho.
-- Cada secret ve y cierra solo lo suyo (bot o total), como en el resto de los obstáculos.

begin;

create or replace function public.bm_obstaculo_publicar(
    p_secret text, p_titulo text, p_por_que text, p_de text, p_frena text, p_link text, p_comando text,
    p_retoma text default '', p_categoria jsonb default null)
returns jsonb language plpgsql security definer set search_path = public, extensions as $$
declare
  v_titulo  text := left(btrim(coalesce(p_titulo, '')), 300);
  v_link    text := btrim(coalesce(p_link, ''));
  v_comando text := left(btrim(coalesce(p_comando, '')), 300);
  -- la categoría vale solo como objeto con un id corto y sin pasar los 6000 caracteres; si no, queda nula («Otras»)
  v_cat     jsonb := case when jsonb_typeof(p_categoria) = 'object'
                           and coalesce(p_categoria->>'id', '') ~ '^[A-Za-z0-9_-]{1,30}$'
                           and length(p_categoria::text) <= 6000
                          then p_categoria end;
  v_fila    public.bm_obstaculos;
  v_bot     boolean := public.bm_rol(p_secret) = 'bot';
begin
  if v_titulo = '' then
    raise exception 'falta titulo';
  end if;
  -- el link vale solo si es https, sin espacios y de hasta 500 letras; cualquier otra cosa se rechaza
  if v_link <> '' and not (length(v_link) <= 500 and v_link ~ '^https://[^[:space:]]+$') then
    raise exception 'link invalido: tiene que ser https y sin espacios';
  end if;
  if v_link = '' and v_comando = '' then
    raise exception 'falta link o comando: sin uno de los dos no hay nada que hacer';
  end if;

  -- dos publicaciones a la vez no duplican
  perform pg_advisory_xact_lock(hashtext('bm_obstaculo_publicar'));
  select * into v_fila from public.bm_obstaculos
   where estado <> 'hecho' and bot = v_bot
     and (lower(titulo) = lower(v_titulo) or (v_comando <> '' and comando = v_comando))
   order by id desc limit 1;
  if found then
    return jsonb_build_object('id', v_fila.id, 'nuevo', false);
  end if;

  insert into public.bm_obstaculos (titulo, por_que, de, frena, link, comando, retoma, categoria, bot)
  values (v_titulo, left(btrim(coalesce(p_por_que, '')), 600), left(btrim(coalesce(p_de, '')), 80),
          left(btrim(coalesce(p_frena, '')), 200), v_link, v_comando, left(btrim(coalesce(p_retoma, '')), 300), v_cat, v_bot)
  returning * into v_fila;
  return jsonb_build_object('id', v_fila.id, 'nuevo', true);
end $$;

create or replace function public.bm_obstaculos_abiertos(p_secret text)
returns jsonb language plpgsql security definer set search_path = public, extensions as $$
declare
  v_bot boolean := public.bm_rol(p_secret) = 'bot';
begin
  return coalesce((
    select jsonb_agg(jsonb_build_object('id', o.id, 'titulo', o.titulo, 'frena', o.frena, 'link', o.link,
                                        'comando', o.comando, 'estado', o.estado, 'comentario', o.comentario,
                                        'creado_at', o.creado_at)
                     order by o.id)
      from public.bm_obstaculos o
     where o.estado <> 'hecho' and o.bot = v_bot), '[]'::jsonb);
end $$;

-- Cerrado por el agente: ya sale recogido (llevado_at), no vuelve a avisar. La nota se suma a lo que la persona escribió.
create or replace function public.bm_obstaculo_cerrar(p_secret text, p_id bigint, p_nota text default '')
returns jsonb language plpgsql security definer set search_path = public, extensions as $$
declare
  v_n integer;
  v_bot boolean := public.bm_rol(p_secret) = 'bot';
begin
  update public.bm_obstaculos
     set estado = 'hecho',
         comentario = left(concat_ws(' · ', nullif(comentario, ''), nullif(btrim(coalesce(p_nota, '')), '')), 1000),
         cambio_at = now(), atendido_at = now(), llevado_at = now()
   where id = p_id and bot = v_bot and estado <> 'hecho';
  get diagnostics v_n = row_count;
  return jsonb_build_object('id', p_id, 'cerrado', v_n > 0);
end $$;

revoke all on function public.bm_obstaculos_abiertos(text) from public, authenticated;
grant execute on function public.bm_obstaculos_abiertos(text) to anon, service_role;
revoke all on function public.bm_obstaculo_cerrar(text, bigint, text) from public, authenticated;
grant execute on function public.bm_obstaculo_cerrar(text, bigint, text) to anon, service_role;

commit;
