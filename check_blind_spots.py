"""Точечная проверка категорий, которые отчет показал как проваленные."""
from anonlex.finder import find_spans
from anonlex.categories import default_enabled

# Тестовые данные, которые система должна была найти, но пропустила
test_cases = [
    ("SNILS", "СНИЛС сотрудника: 123-456-789 00 или 123 456 789 00"),
    ("DIAGNOSIS", "Пациенту поставлен диагноз: острый бронхит J20.9"),
    ("ADDRESS", "Адрес регистрации: г. Москва, ул. Ленина, д. 10, кв. 5"),
    ("PERSON", "Директор: ИВАНОВ ИВАН ИВАНОВИЧ и иванов и.и."),
    ("INN", "ИНН организации 7707083893 и ИНН 12 цифр 770708389301"),
]

enabled = default_enabled()

print("🔍 ПРОВЕРКА СЛЕПЫХ ЗОН\n" + "="*50)
for category, text in test_cases:
    # Ищем только конкретную категорию для чистоты эксперимента
    spans = find_spans(text, enabled_categories={category})
    
    if spans:
        found_values = [s.value for s in spans]
        print(f"✅ {category:12} | НАЙДЕНО: {found_values}")
    else:
        print(f"❌ {category:12} | ПРОПУЩЕНО (0 результатов)")
        
print("="*50)
print("💡 Если есть ❌, нужно проверить регулярные выражения в finder.py или словари в knowledge.py")