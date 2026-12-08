"""Demonstrate the assessment engine without Streamlit, no internet required."""
from src.recommendation import assess
from src.workbook_loader import load_markets, load_programs


def main():
    markets=load_markets(); programs=load_programs()
    print(f"Catalogue: {len(markets)} markets, {len(programs)} course concepts")
    for market, program, audience, delivery, currency in [
        ('RU-OMS','P01','Школьники','Очно','RUB'),
        ('RU-MOW','P02','Студенты и взрослые','Онлайн','RUB'),
        ('KZ-ALA','P01','Компании','Онлайн','KZT'),
    ]:
        result=assess(market,program,audience,delivery,currency,demo=True)
        finance=result['financial'] or {}
        print(f"{market} {program} [{audience}, {delivery}]: {result['decision']} — {result['hypothetical_decision']}, price/h: {finance.get('recommended_per_hour')} {currency}")
    verified=assess('RU-OMS','P01','Школьники','Очно','RUB',demo=False)
    print('Without real evidence:',verified['decision'],' | '.join(verified['missing']))


if __name__ == '__main__':
    main()
