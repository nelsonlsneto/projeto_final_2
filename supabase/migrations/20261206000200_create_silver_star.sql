create schema if not exists silver;

create table if not exists silver.silver_dim_regiao (
    codigo_regiao text primary key,
    nome_regiao text not null
);

create table if not exists silver.silver_dim_estado (
    codigo_estado text primary key,
    sigla_uf text not null unique,
    codigo_regiao text not null references silver.silver_dim_regiao (codigo_regiao)
);

create table if not exists silver.silver_dim_municipio (
    codigo_municipio text primary key,
    municipio text not null,
    codigo_estado text not null references silver.silver_dim_estado (codigo_estado)
);

create table if not exists silver.silver_dim_calendario (
    data date primary key,
    ano integer not null,
    mes smallint not null,
    dia smallint not null
);

create table if not exists silver.silver_fato_indicador_municipal (
    codigo_municipio text not null references silver.silver_dim_municipio (codigo_municipio),
    data date not null references silver.silver_dim_calendario (data),
    ano_referencia integer not null,
    indicador text not null check (indicador in ('populacao', 'pib_total', 'pib_per_capita')),
    valor double precision,
    data_ingestao timestamptz not null,
    primary key (codigo_municipio, data, indicador)
);

create table if not exists silver.silver_fato_indicador_macro (
    data date not null references silver.silver_dim_calendario (data),
    indicador text not null check (indicador in ('selic', 'ipca', 'cambio')),
    valor double precision,
    data_ingestao timestamptz not null,
    primary key (data, indicador)
);

create index if not exists silver_fato_municipal_indicador_ano_idx
    on silver.silver_fato_indicador_municipal (indicador, ano_referencia);
create index if not exists silver_fato_macro_indicador_data_idx
    on silver.silver_fato_indicador_macro (indicador, data);

alter table silver.silver_dim_regiao enable row level security;
alter table silver.silver_dim_estado enable row level security;
alter table silver.silver_dim_municipio enable row level security;
alter table silver.silver_dim_calendario enable row level security;
alter table silver.silver_fato_indicador_municipal enable row level security;
alter table silver.silver_fato_indicador_macro enable row level security;
