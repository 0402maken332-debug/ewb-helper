# EWB Helper 1.9.4

Плагин с навыком `ewb-cir` для подготовки схем Electronics Workbench 5.12: SPICE `.cir` для импорта и нативные `.ewb`, которые открываются в EWB напрямую.

Плагин находится в каталоге [`ewb-helper`](ewb-helper). Подробности, история версий и границы поддержки — в [`ewb-helper/README.md`](ewb-helper/README.md).

## Возможности

- Схема из SPICE-подобного нетлиста одной командой `native_ewb.py netlist` — соединители, земли и выводы расставляются автоматически.
- Серия файлов с разными номиналами из одного нетлиста: `.param` и `.sweep`.
- Управление EWB без кликов (Windows): `ewbctl.py` открывает схему, читает DC Operating Point текстом и закрывает EWB.
- Подготовка `.cir`, описания соединений и таблиц настроек; инженерные единицы и пересчёт амплитуды/RMS.
- Чтение и запись нативного `.ewb` EWB 5.12: разбор контейнера, изменение номиналов без потери проводки.
- Генерация разведённых схем: провода задаются парами выводов, трассы EWB прокладывает сама.
- Все 154 элемента 13 панелей EWB 5.12 (источники, базовые, диоды, транзисторы, ИС, логика, индикаторы, управление, разное, приборы) с числом выводов, найденным пробой в EWB.
- Модель 2N2222A из библиотеки EWB для NPN, соединитель (Connector) для узлов с тремя и более проводами.

## Пример

> Используй $ewb-cir. Сделай .ewb ключа на 2N2222A: VCC 10 В, RC 1,2 кОм, RB 3 кОм от 3,3 В, с амперметрами IB, IC и вольтметрами UBE, UCE.

## Проверка

```sh
cd ewb-helper
python -m unittest discover -s skills/ewb-cir/tests -v
python skills/ewb-cir/scripts/native_ewb.py generate skills/ewb-cir/assets/native-library/examples/wired_divider_load.json --output divider.ewb
```

Тесты проверяют скрипты и формат, а не симуляцию. Сведения о проверке в самой EWB (открытие, DC Operating Point, пересохранение) — в `ewb-helper/validation.json`.

## Установка

Claude Code: `claude plugin marketplace add <путь>/ewb-helper` и `claude plugin install ewb-helper@ewb-helper-local`. Codex: `codex plugin marketplace add <путь>/ewb-helper` и `codex plugin add ewb-helper@ewb-helper-local`. Либо скопируйте `ewb-helper/skills/ewb-cir` в каталог личных навыков.

Шаблоны `.ewb` и примеры `.cir` хранятся с CRLF и кодировкой cp1251 — это закреплено в `.gitattributes`.

## Лицензия

[MIT](LICENSE).
