with currency_bounds as (
    select
        quote_currency,
        base_currency,
        min(rate_date) as min_rate_date
    from {{ ref('stg_fx_rates') }}
    group by 1, 2
),

spine as (
    select
        dd.calendar_date,
        cb.quote_currency,
        cb.base_currency
    from {{ ref('dim_dates') }} as dd
    inner join currency_bounds as cb
        on dd.calendar_date >= cb.min_rate_date
    where dd.calendar_date <= date('{{ var("run_date", run_started_at.strftime("%Y-%m-%d")) }}')
),

joined as (
    select s.calendar_date,
           s.quote_currency,
           s.base_currency,
           sfr.rate
     from spine s
left join {{ref('stg_fx_rates')}} sfr
   on (sfr.rate_date = s.calendar_date and sfr.quote_currency =s.quote_currency and sfr.base_currency = s.base_currency)
),

filled as (
    select
        calendar_date as rate_date,
        base_currency,
        quote_currency,
        last_value(rate ignore nulls) over (
            partition by quote_currency,base_currency 
            order by calendar_date
            rows between unbounded preceding and current row
        ) as rate,
        case when joined.rate is null then 1 else 0 end as is_carried_forward
    from joined
)

select * from filled