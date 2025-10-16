import asyncio
import aiohttp
import sys
import json
from datetime import datetime, timedelta
from pathlib import Path


API_URL = "https://api.privatbank.ua/p24api/exchange_rates?json&date="
OUTPUT_FILE = Path("exchange_rates.json")


class ExchangeAPI:
    """Клас для роботи з API ПриватБанку (Single Responsibility)"""

    async def fetch_rates(self, session: aiohttp.ClientSession, date: str) -> dict:
        """Отримати курс валют за конкретну дату"""
        try:
            async with session.get(API_URL + date) as response:
                if response.status != 200:
                    raise aiohttp.ClientResponseError(
                        status=response.status,
                        request_info=response.request_info,
                        history=response.history,
                        message=f"Bad response ({response.status})"
                    )
                return await response.json()
        except Exception as e:
            print(f"❌ Помилка при запиті до API для {date}: {e}")
            return {}


class CurrencyProcessor:
    """Виділення потрібних валют з відповіді API (Open/Closed principle)"""

    TARGET_CURRENCIES = {"EUR", "USD", "GBP"}

    def extract_relevant(self, data: dict) -> dict:
        """Фільтрує тільки EUR, USD та GBP"""
        result = {}
        if not data or "exchangeRate" not in data:
            return result

        for rate in data["exchangeRate"]:
            currency = rate.get("currency")
            if currency in self.TARGET_CURRENCIES:
                result[currency] = {
                    "sale": rate.get("saleRate"),
                    "purchase": rate.get("purchaseRate")
                }
        return result


class ExchangeService:
    """Організовує отримання та обробку даних (Liskov & Dependency Injection)"""

    def __init__(self, api: ExchangeAPI, processor: CurrencyProcessor):
        self.api = api
        self.processor = processor

    async def get_rates_for_days(self, days: int) -> list[dict]:
        """Отримати курси валют за кілька днів"""
        results = []
        async with aiohttp.ClientSession() as session:
            for i in range(days):
                date = (datetime.now() - timedelta(days=i)).strftime("%d.%m.%Y")
                data = await self.api.fetch_rates(session, date)
                extracted = self.processor.extract_relevant(data)
                if extracted:
                    results.append({date: extracted})
        return results


class JSONStorage:
    """Відповідає за збереження результатів у файл (Interface Segregation + Single Responsibility)"""

    def __init__(self, filepath: Path):
        self.filepath = filepath

    def save(self, data: list[dict]):
        """Зберегти або оновити JSON"""
        existing = []
        if self.filepath.exists():
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    existing = json.load(f)
            except json.JSONDecodeError:
                pass  # файл порожній або пошкоджений

        all_data = data + existing
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(all_data, f, indent=2, ensure_ascii=False)
        print(f"💾 Дані збережено у файл: {self.filepath.resolve()}")


async def main():
    """Основна асинхронна функція"""

    if len(sys.argv) != 2:
        print("❗ Використання: python main.py <кількість_днів>")
        sys.exit(1)

    try:
        days = int(sys.argv[1])
        if days < 1 or days > 10:
            print("⚠️ Введіть число від 1 до 10.")
            sys.exit(1)
    except ValueError:
        print("❗ Аргумент має бути числом.")
        sys.exit(1)

    api = ExchangeAPI()
    processor = CurrencyProcessor()
    service = ExchangeService(api, processor)
    storage = JSONStorage(OUTPUT_FILE)

    rates = await service.get_rates_for_days(days)

    if rates:
        print(json.dumps(rates, indent=2, ensure_ascii=False))
        storage.save(rates)
    else:
        print("⚠️ Не вдалося отримати жодного курсу валют.")


if __name__ == "__main__":
    asyncio.run(main())
