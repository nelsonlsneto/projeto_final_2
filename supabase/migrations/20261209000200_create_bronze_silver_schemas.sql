create schema if not exists bronze;
create schema if not exists silver;

create table if not exists bronze.bronze_localidades (
    id bigint generated always as identity primary key,
    payload_json jsonb not null,
    fonte text not null check (fonte = 'IBGE'),
    endpoint text not null,
    parametros jsonb not null default '{}'::jsonb,
    data_ingestao timestamptz not null
);

alter table bronze.bronze_localidades enable row level security;
create index if not exists bronze_localidades_data_ingestao_idx
    on bronze.bronze_localidades (data_ingestao);
create index if not exists bronze_localidades_tipo_idx
    on bronze.bronze_localidades ((parametros->>'tipo'));

do $$
declare
    table_name text;
begin
    foreach table_name in array array[
        'bronze_localidades', 'bronze_populacao', 'bronze_pib',
        'bronze_macroeconomia'
    ] loop
        if to_regclass('public.' || quote_ident(table_name)) is not null then
            execute format('alter table public.%I set schema bronze', table_name);
        end if;
    end loop;

    foreach table_name in array array[
        'silver_dim_regiao', 'silver_dim_estado', 'silver_dim_municipio',
        'silver_dim_calendario', 'silver_fato_indicador_municipal',
        'silver_fato_indicador_macro'
    ] loop
        if to_regclass('public.' || quote_ident(table_name)) is not null then
            execute format('alter table public.%I set schema silver', table_name);
        end if;
    end loop;
end;
$$;

grant usage on schema bronze, silver to service_role;
revoke all on all tables in schema bronze, silver from anon, authenticated;
grant select, insert on all tables in schema bronze to service_role;
revoke update, delete, truncate on all tables in schema bronze from service_role;
grant all on all tables in schema silver to service_role;
grant usage, select on all sequences in schema bronze, silver to service_role;

alter default privileges in schema bronze
    revoke all on tables from anon, authenticated, service_role;
alter default privileges in schema bronze
    grant select, insert on tables to service_role;
alter default privileges in schema bronze
    grant usage, select on sequences to service_role;
alter default privileges in schema silver
    grant all on tables to service_role;
alter default privileges in schema silver
    grant usage, select on sequences to service_role;
