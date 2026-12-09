create schema if not exists bronze;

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

create table if not exists bronze.bronze_populacao (
    id bigint generated always as identity primary key,
    payload_json jsonb not null,
    fonte text not null check (fonte = 'IBGE'),
    endpoint text not null,
    parametros jsonb not null default '{}'::jsonb,
    data_ingestao timestamptz not null
);

create table if not exists bronze.bronze_pib (
    id bigint generated always as identity primary key,
    payload_json jsonb not null,
    fonte text not null check (fonte = 'IBGE'),
    endpoint text not null,
    parametros jsonb not null default '{}'::jsonb,
    data_ingestao timestamptz not null
);

alter table bronze.bronze_populacao enable row level security;
alter table bronze.bronze_pib enable row level security;

create index if not exists bronze_populacao_data_ingestao_idx
    on bronze.bronze_populacao (data_ingestao);
create index if not exists bronze_pib_data_ingestao_idx
    on bronze.bronze_pib (data_ingestao);
