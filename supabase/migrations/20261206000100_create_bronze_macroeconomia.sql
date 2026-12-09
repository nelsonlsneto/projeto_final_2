create schema if not exists bronze;

create table if not exists bronze.bronze_macroeconomia (
    id bigint generated always as identity primary key,
    payload_json jsonb not null,
    fonte text not null check (fonte in ('BCB', 'IBGE')),
    endpoint text not null,
    parametros jsonb not null default '{}'::jsonb,
    data_ingestao timestamptz not null
);

alter table bronze.bronze_macroeconomia enable row level security;

create index if not exists bronze_macroeconomia_data_ingestao_idx
    on bronze.bronze_macroeconomia (data_ingestao);
create index if not exists bronze_macroeconomia_serie_idx
    on bronze.bronze_macroeconomia ((parametros->>'serie'));
