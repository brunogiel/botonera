-- El secret de bot puede publicar Bloqueos y recoger los que resolviste, solo los suyos. Se puede correr más de una vez.
--
-- Un bot que corre solo (Vada) también queda trabado esperando a la persona. Sus filas llevan bot = true:
-- el bot no ve ni cierra las del secret total, y el secret total no recoge las del bot (si no, `obstaculo.py`
-- de una sesión de Claude Code se llevaría las resoluciones de Vada). La web las muestra todas igual.

begin;

alter table public.bm_obstaculos add column if not exists bot boolean not null default false;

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
   where lower(titulo) = lower(v_titulo) and estado <> 'hecho' and bot = v_bot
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

-- Lo que resolviste (hecho) o marcaste «no puedo» y el agente todavía no recogió.
create or replace function public.bm_obstaculos_resueltos(p_secret text)
returns jsonb language plpgsql security definer set search_path = public, extensions as $$
declare
  v_bot boolean := public.bm_rol(p_secret) = 'bot';
begin
  return coalesce((
    select jsonb_agg(jsonb_build_object('id', o.id, 'ref', o.id::text, 'titulo', o.titulo, 'estado', o.estado,
                                        'comentario', o.comentario, 'de', o.de, 'frena', o.frena, 'retoma', o.retoma,
                                        'atendido_at', coalesce(o.atendido_at, o.cambio_at))
                     order by coalesce(o.atendido_at, o.cambio_at), o.id)
      from public.bm_obstaculos o
     where o.estado in ('hecho', 'no_puedo') and o.llevado_at is null and o.bot = v_bot), '[]'::jsonb);
end $$;

-- El agente ya recogió el obstáculo. Un `hecho` queda cerrado; un `no_puedo` sigue en la lista pero ya no se avisa de nuevo.
create or replace function public.bm_obstaculo_llevado(p_secret text, p_id bigint)
returns jsonb language plpgsql security definer set search_path = public, extensions as $$
declare
  v_n integer;
  v_bot boolean := public.bm_rol(p_secret) = 'bot';
begin
  update public.bm_obstaculos set llevado_at = now()
   where id = p_id and bot = v_bot and llevado_at is null and estado in ('hecho', 'no_puedo');
  get diagnostics v_n = row_count;
  return jsonb_build_object('id', p_id, 'llevado', v_n > 0);
end $$;

commit;
