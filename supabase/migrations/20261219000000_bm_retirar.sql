-- Botonera · retirar un aviso que ya no aplica. Se puede correr más de una vez.
--
--   bm_retirar(p_secret, p_clave) -> 'retirada' | 'no_existe' | 'ya_decidida:<estado>' | 'no_informativa'
--
-- Archiva una tanda ABIERTA cuyas cards son todas de tipo `revision` (solo informan). Es un solo UPDATE con las condiciones
-- adentro: si Piotr la contestó o la comentó entre que Vada decidió retirarla y este llamado, no la toca (devuelve el estado).
-- Roles: entra el secret total y el de bot; el de bot solo sobre claves `bot-` (como bm_reemplazar y bm_marcar).
--
-- Rollback: drop function public.bm_retirar(text, text);
begin;

create or replace function public.bm_retirar(p_secret text, p_clave text)
returns text language plpgsql security definer set search_path = public, extensions as $$
declare
  v_rol    text := public.bm_rol(p_secret);
  v_estado text;
begin
  if v_rol = 'bot' and not public.bm_es_bot(p_clave) then
    raise exception 'rol bot: solo claves bot-';
  end if;

  update public.botoneras b
     set estado = 'archivada', resumen_aplicado = 'Ya no aplicaba', espera_motivo = null, updated_at = now()
   where b.clave = p_clave
     and b.estado = 'abierta'
     and not exists (
       select 1 from jsonb_array_elements(coalesce(b.datos->'items', '[]'::jsonb)) as i
        where jsonb_typeof(i) <> 'object' or coalesce(i->>'tipo', '') <> 'revision');
  if found then
    return 'retirada';
  end if;

  select estado into v_estado from public.botoneras where clave = p_clave;
  if v_estado is null then
    return 'no_existe';
  end if;
  if v_estado <> 'abierta' then
    return 'ya_decidida:' || v_estado;
  end if;
  return 'no_informativa';
end $$;

revoke all on function public.bm_retirar(text, text) from public, authenticated;
grant execute on function public.bm_retirar(text, text) to anon, service_role;

commit;
