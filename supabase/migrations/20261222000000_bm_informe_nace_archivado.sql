-- El informe de una tarea del bot nace archivado: nunca pasa por Decidir. Se puede correr más de una vez.
--
-- Decidir es solo para lo que la persona decide. Lo que una tarea de Vada (pedida por WhatsApp) entrega como
-- resultado es un informe para leer: una sola card de revisión, sin nada que contestar. Antes nacía abierta, aparecía
-- en Decidir hasta que el bot la retiraba. Ahora un disparador la deja archivada al crearla (el estado que ya usa
-- bm_retirar); Sesiones la muestra en «Hechas hoy» con «Ver el informe».
--
-- Vale solo para claves `bot-tarea-t<N>-r<M>` (las tareas de WhatsApp). Un resultado que pregunta («Pregunta: …») o que
-- trae cualquier card que no sea de revisión queda abierto, porque ahí sí hay algo que contestar.

begin;

create or replace function public.bm_informe_nace_archivado()
returns trigger language plpgsql set search_path = public as $$
begin
  if new.estado = 'abierta'
     and new.clave ~ '^bot-tarea-t[0-9]+-r[0-9]+$'
     and coalesce(new.titulo, '') !~* '^\s*pregunta:'
     and jsonb_typeof(new.datos->'items') = 'array'
     and jsonb_array_length(new.datos->'items') > 0
     and not exists (select 1 from jsonb_array_elements(new.datos->'items') i
                      where jsonb_typeof(i) <> 'object' or coalesce(i->>'tipo', '') <> 'revision')
  then
    new.estado := 'archivada';
  end if;
  return new;
end $$;

drop trigger if exists bm_informe_nace_archivado on public.botoneras;
create trigger bm_informe_nace_archivado
  before insert on public.botoneras
  for each row execute function public.bm_informe_nace_archivado();

commit;
