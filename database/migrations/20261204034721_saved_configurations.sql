-- Phase 6A. Only personal selections are exposed through the Data API.
-- The private smartpc catalog and smartpc_fastapi_reader are unchanged.
create function public.smartpc_valid_selection(value jsonb)
returns boolean language plpgsql immutable security invoker set search_path = '' as $$
declare item jsonb;
begin
    if jsonb_typeof(value) <> 'object' or not (value ? 'items')
        or jsonb_typeof(value -> 'items') <> 'array' then return false; end if;
    if jsonb_array_length(value -> 'items') > 16 or octet_length(value::text) > 16000
        or value - array['items','budget_pen'] <> '{}'::jsonb then return false; end if;
    if value ->> 'budget_pen' is not null then
        if (value ->> 'budget_pen') !~ '^[0-9]{1,6}(\.[0-9]{1,2})?$'
            then return false; end if;
        if (value ->> 'budget_pen')::numeric <= 0 then return false; end if;
    end if;
    for item in select jsonb_array_elements(value -> 'items') loop
        if jsonb_typeof(item) <> 'object'
            or item - array['product_id','role','quantity'] <> '{}'::jsonb
            or not (item ?& array['product_id','role','quantity'])
            then return false; end if;
        if (item ->> 'product_id') !~* '^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$'
            or (item ->> 'role') not in ('CPU','PLACA','RAM','ALMACENAMIENTO','GPU','FUENTE','GABINETE')
            or jsonb_typeof(item -> 'quantity') <> 'number'
            or (item ->> 'quantity') !~ '^[1-8]$'
            or item -> 'product_id' = 'null'::jsonb or item -> 'role' = 'null'::jsonb
            then return false; end if;
    end loop;
    return true;
end;
$$;
revoke all on function public.smartpc_valid_selection(jsonb)
    from public, anon, authenticated, service_role;
grant execute on function public.smartpc_valid_selection(jsonb) to authenticated;

create table public.smartpc_configurations (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    name text not null check (length(btrim(name)) between 1 and 100),
    selection jsonb not null check (public.smartpc_valid_selection(selection)),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
create index smartpc_configurations_owner_updated_idx
    on public.smartpc_configurations(user_id, updated_at desc, id);
alter table public.smartpc_configurations enable row level security;
alter table public.smartpc_configurations force row level security;
revoke all on public.smartpc_configurations from public, anon, authenticated, service_role;
grant select, delete on public.smartpc_configurations to authenticated;
grant insert (user_id, name, selection) on public.smartpc_configurations to authenticated;
grant update (name, selection) on public.smartpc_configurations to authenticated;

create policy configurations_read_own on public.smartpc_configurations
    for select to authenticated using ((select auth.uid()) = user_id);
create policy configurations_create_own on public.smartpc_configurations
    for insert to authenticated with check ((select auth.uid()) = user_id);
create policy configurations_update_own on public.smartpc_configurations
    for update to authenticated using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);
create policy configurations_delete_own on public.smartpc_configurations
    for delete to authenticated using ((select auth.uid()) = user_id);

create function public.smartpc_configuration_timestamp()
returns trigger language plpgsql security invoker set search_path = '' as $$
begin
    new.updated_at := clock_timestamp();
    return new;
end;
$$;
revoke all on function public.smartpc_configuration_timestamp()
    from public, anon, authenticated, service_role;
create trigger smartpc_configuration_timestamp
    before update on public.smartpc_configurations
    for each row execute function public.smartpc_configuration_timestamp();
