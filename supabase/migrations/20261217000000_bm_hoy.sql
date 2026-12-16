-- Botonera · pestaña «Hoy»: un solo documento que el bot reescribe y la web lee. Se puede correr más de una vez.
-- Depende de bm_rol (20261106000000_bm_rol_bot.sql).
--
--   · bm_hoy_publicar(p_secret, p_datos): el secret total o el de bot reescribe el documento (una fila, id = 1).
--     Pide un objeto JSON con `v` entero y un tamaño razonable; no mira nada más (la web ignora versiones que no conoce).
--   · bm_hoy(p_token): la web lo lee con el token del PIN. Sin documento devuelve {} y `updated_at` nulo.
--
-- La tabla con RLS prendida y sin policies: solo se llega por estas funciones SECURITY DEFINER.
-- Baja: drop table public.bm_hoy; (la web muestra «sin datos»).

begin;

create table if not exists public.bm_hoy (
  id         integer primary key check (id = 1),
  datos      jsonb not null,
  updated_at timestamptz not null default now()
);
alter table public.bm_hoy enable row level security;
revoke all on public.bm_hoy from anon, authenticated;

create or replace function public.bm_hoy_publicar(p_secret text, p_datos jsonb)
returns text language plpgsql security definer set search_path = public, extensions as $$
begin
  perform public.bm_rol(p_secret);
  if p_datos is null or jsonb_typeof(p_datos) <> 'object' then
    raise exception 'el documento tiene que ser un objeto';
  end if;
  if jsonb_typeof(p_datos -> 'v') is distinct from 'number' then
    raise exception 'falta la version (v)';
  end if;
  if length(p_datos::text) > 65536 then
    raise exception 'documento demasiado grande';
  end if;
  insert into public.bm_hoy (id, datos) values (1, p_datos)
  on conflict (id) do update set datos = excluded.datos, updated_at = now();
  return 'ok';
end $$;

create or replace function public.bm_hoy(p_token text)
returns jsonb language plpgsql security definer set search_path = public, extensions as $$
declare v_fila public.bm_hoy;
begin
  perform public.bm_check_token(p_token);
  select * into v_fila from public.bm_hoy where id = 1;
  if not found then
    return jsonb_build_object('datos', '{}'::jsonb, 'updated_at', null);
  end if;
  return jsonb_build_object('datos', v_fila.datos, 'updated_at', v_fila.updated_at);
end $$;

revoke all on function public.bm_hoy_publicar(text, jsonb) from public, authenticated;
revoke all on function public.bm_hoy(text) from public, authenticated;
grant execute on function public.bm_hoy_publicar(text, jsonb) to anon, service_role;
grant execute on function public.bm_hoy(text) to anon, service_role;

commit;
