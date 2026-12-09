do $$
declare
    macro_table regclass;
begin
    macro_table := coalesce(
        to_regclass('bronze.bronze_macroeconomia'),
        to_regclass('public.bronze_macroeconomia')
    );
    if macro_table is not null then
        execute format(
            'alter table %s drop constraint if exists bronze_macroeconomia_fonte_check',
            macro_table
        );
        execute format(
            'alter table %s add constraint bronze_macroeconomia_fonte_check check (fonte in (''BCB'', ''IBGE''))',
            macro_table
        );
    end if;
end;
$$;
