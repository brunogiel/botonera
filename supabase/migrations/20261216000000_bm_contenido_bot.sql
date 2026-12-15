-- El secret de bot puede leer el contenido de SUS tandas (claves bot-), para continuar una tarea
-- sabiendo lo que ya entregó. Se puede correr más de una vez.
begin;

create or replace function public.bm_contenido(p_secret text, p_clave text)
returns jsonb language plpgsql security definer set search_path = public, extensions as $$
declare
  v_rol   text := public.bm_rol(p_secret);
  v_datos jsonb;
begin
  if v_rol = 'bot' and not public.bm_es_bot(p_clave) then
    raise exception 'rol bot: solo claves bot-';
  end if;
  select datos into v_datos from public.botoneras where clave = p_clave;
  return coalesce(v_datos, '{}'::jsonb);
end $$;

revoke all on function public.bm_contenido(text, text) from public, authenticated;
grant execute on function public.bm_contenido(text, text) to anon, service_role;

commit;
