-- 1.4.0 · Menos egress: entrar holgado en el plan Free de Supabase (5 GB de salida por mes).
--
-- Dos cambios, los dos se pueden repetir:
--
--   1. bm_pendientes devuelve una fila liviana. Antes era `select *`: cada tanda decidida y sin aplicar
--      llevaba su html entero y sus datos enteros (con las imágenes en base64, ~70 KB por fila), y los
--      lectores lo llaman seguido (entregar.py corre en cada prompt de las sesiones que publicaron). Ahora la forma
--      es la misma (setof botoneras), pero `html` viene null y `datos` lleva solo items[{n, titulo, spec}].
--      Los lectores del skill (entregar.py y pendientes.py) usan clave, session_id,
--      sesion_titulo, estado, decided_at, respuesta_texto y datos.items[n, titulo, spec]: nada más.
--      Para el html o los datos enteros de una tanda están bm_lista y bm_recibir, que no cambian.
--
--   2. bm_podar_imagenes(p_dias) saca el base64 de las imágenes de las tandas ya cerradas (aplicada,
--      archivada o respondida_en_chat) hace más de p_dias días. En el html cambia cada
--      data:image/(png|jpeg|webp);base64 por un gif de 1x1; en datos.items[].imagen saca el `src` y deja
--      alt, link y "podada": true. El texto, las respuestas y las marcas quedan como estaban.
--      Un cron diario (pg_cron, el mismo que ya usan los avisos) la corre con 7 días.

-- ───────────────────────── 1. bm_pendientes liviano ─────────────────────────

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
           b.received_at, b.applied_at, b.espera_motivo, b.esperando_at, b.avisada_at, b.snooze_hasta
      from public.botoneras b
     where b.estado in ('decidida', 'recibida')
       and b.decided_at < now() - make_interval(hours => p_horas)
       and b.applied_at is null
       and (v_rol = 'total' or public.bm_es_bot(b.clave));   -- el bot ve solo lo suyo
end;
$$;

-- ───────────────────────── 2. poda de imágenes de tandas cerradas ─────────────────────────

create or replace function public.bm_podar_imagenes(p_dias integer default 7)
returns integer
language plpgsql
security definer
set search_path = public, extensions
as $$
declare
  v integer;
begin
  update public.botoneras b set
    html = regexp_replace(b.html, 'data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+',
             'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7', 'g'),
    datos = case when jsonb_typeof(b.datos->'items') = 'array' then jsonb_set(b.datos, '{items}', (
              select jsonb_agg(case when jsonb_typeof(i->'imagen') = 'object' and i->'imagen' ? 'src'
                                    then jsonb_set(i, '{imagen}', ((i->'imagen') - 'src') || '{"podada": true}'::jsonb)
                                    else i end order by o)
                from jsonb_array_elements(b.datos->'items') with ordinality t(i, o)))
            else b.datos end
   where b.estado in ('aplicada', 'archivada', 'respondida_en_chat')
     and coalesce(b.applied_at, b.decided_at, b.updated_at) < now() - make_interval(days => p_dias)
     and (b.html ~ 'data:image/(png|jpeg|webp);base64,' or b.datos::text ~ 'data:image/(png|jpeg|webp);base64,');
  get diagnostics v = row_count;
  return v;
end;
$$;

-- Solo la llama el cron (que corre como dueño de la base). Nadie de afuera: ni anon ni authenticated.
revoke all on function public.bm_podar_imagenes(integer) from public, anon, authenticated;

-- ───────────────────────── 3. cron diario (pg_cron) ─────────────────────────
-- Todos los días a las 07:15 UTC: poda lo cerrado hace más de 7 días y borra el historial del propio cron
-- de más de 7 días (cron.job_run_details crece sin límite si nadie lo limpia).
-- pg_cron ya lo usa la migración base (los avisos) y viene en el plan Free. cron.schedule con un nombre que
-- ya existe lo reemplaza, así que repetir la migración no duplica el trabajo.
create extension if not exists pg_cron;

select cron.schedule('bm-podar-imagenes', '15 7 * * *',
  $job$select public.bm_podar_imagenes(7); delete from cron.job_run_details where end_time < now() - interval '7 days';$job$);
