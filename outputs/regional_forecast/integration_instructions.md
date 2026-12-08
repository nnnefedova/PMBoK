# Интеграция в PMBOK_EDUTECH_V6 (без изменения приложения)

1. Сделайте копию `data/EDUTECH_REGIONAL_RESEARCH_SOURCES.csv` перед любым импортом. Сопоставьте загрузчик `app.py` / `src/public_market_2026.py` и его обязательные столбцы. У нас нет рабочей копии V6, поэтому исходники не патчены.
2. Загружайте `regional_offers.csv` как новый **staging-файл**; `source_register.csv` — как связанные доказательства. `price_geography=LOCAL_PROVIDER_NATIONAL_ONLINE` и `NATIONAL_CITY_LANDING` НЕ считать местной ценой; `DIRECT_HTML` описывает открытый первоисточник, а не эксклюзивную городскую цену.
3. Записи `FORMAT_UNCONFIRMED`, `ONLY_FROM_PRICE`, `FREE_OR_RESTRICTED`, `SOURCE_NOT_REOPENABLE` исключите из индикатора «цена за ак.час» и медианы. Не изменяйте напрямую `price_readiness` старых строк без перепроверки.
4. `regional_price_matrix_50.csv` — рассчитанный отчет 50 комбинаций. `forecast_50.csv` — 50 строк с недостающими внутренними входами; он не запускает прогноз автоматически. Для Streamlit показывайте `INSUFFICIENT_DATA` и ссылку на `missing_data_register.csv`.
5. После согласования курса и истории продаж заполните шаблоны, вычислите сценарии отдельно по городу/направлению, проверьте прогноз на out-of-time истории, затем подключите отображение. Не забывайте сравнивать валюты RUB и KZT раздельно.
