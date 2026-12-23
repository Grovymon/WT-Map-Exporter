<div align="center">

<img src="docs/icon.svg" alt="WT Map Exporter" width="200" />

# WT Map Exporter

**Экспорт сцен Blender в редактируемые локации War Thunder CDK**

**[ Русский ](README_RU.md)** &nbsp;|&nbsp; **[ English ](README.md)**

[![Blender](https://img.shields.io/badge/Blender-5.3.1-1E293B?logo=blender&logoColor=F5792A)](https://www.blender.org/)
[![War Thunder](https://img.shields.io/badge/War_Thunder-CDK-1E293B)](https://wiki.warthunder.com/cdk/creation_location)
[![dag4blend](https://img.shields.io/badge/Dagor-dag4blend-1E293B?logo=github&logoColor=76D9B3)](https://github.com/GaijinEntertainment/DagorEngine/tree/main/prog/tools/dag4blend)

[![Releases](https://img.shields.io/github/v/release/Grovymon/WT-Map-Exporter?color=1E293B&logo=github&logoColor=00E676)](https://github.com/Grovymon/WT-Map-Exporter/releases)
[![Downloads](https://img.shields.io/github/downloads/Grovymon/WT-Map-Exporter/total?color=1E293B&logo=github&logoColor=0088CC)](https://github.com/Grovymon/WT-Map-Exporter/releases)
[![Stars](https://img.shields.io/github/stars/Grovymon/WT-Map-Exporter?color=1E293B&logo=github&logoColor=F5A623)](https://github.com/Grovymon/WT-Map-Exporter/stargazers)
[![Issues](https://img.shields.io/github/issues/Grovymon/WT-Map-Exporter?color=1E293B&logo=github&logoColor=E53935)](https://github.com/Grovymon/WT-Map-Exporter/issues)
[![Discord](https://img.shields.io/badge/Discord-Community-1E293B?logo=discord&logoColor=5865F2)](https://discord.gg/gUPsQCnTeN)

**[↓ Скачать WT_Map_Exporter.zip](https://github.com/Grovymon/WT-Map-Exporter/releases/latest/download/WT_Map_Exporter.zip)** &nbsp;·&nbsp; [История версий](https://github.com/Grovymon/WT-Map-Exporter/releases)

</div>

---

## Содержание

1. [О проекте](#1-о-проекте)
2. [Возможности](#2-возможности)
3. [Совместимость](#3-совместимость)
4. [Установка](#4-установка)
5. [Первый экспорт](#5-первый-экспорт)
6. [Обновление карты](#6-обновление-карты)
7. [Сборка и тесты](#7-сборка-и-тесты)
8. [Обратная связь](#8-обратная-связь)

## 1. О проекте

**WT Map Exporter** добавляет вкладку **WT CDK** в боковую панель 3D-вида Blender. Откройте файл `.blend`, укажите рельеф и экспортируйте локацию для дальнейшей работы в DaEditorX. Если на улице стоят десять связанных копий одного дома, в CDK можно передать одну модель DAG и сохранить все десять позиций.

![Площадь с фонтаном, магазинами и часовой башней](docs/clock-square.png)

*Рендер демонстрационной площади в Blender. [Скрипт](tests/demo.py) создаёт сцену на вашем компьютере. Вместо условных моделей деревьев, фонарей и двух домов редактор подставит штатные объекты CDK.*

С помощью плагина мы перенесли локацию с **1 878 размещёнными объектами и 1 649 уникальными моделями**. Проверили сборку уровня и геометрию коллизий. Исходная карта и игровые ресурсы в репозиторий не входят.

## 2. Возможности

| Что подготовить в Blender | Что появится в CDK |
| --- | --- |
| Меши, связанные копии и экземпляры коллекций | Модели DAG с сохранением положения, поворота и масштаба в сцене |
| Principled BSDF и UV-развёртка | Материалы `simple_aces`, текстуры TGA и запекание поддерживаемых каналов на процессоре |
| Одна сетка земли | Редактируемая карта высот с выбранным LandClass |
| Кривые Poly и Bézier | Сплайны с указанным классом CDK |
| Штатные объекты | Ссылки на существующие ресурсы по ID |
| Настройки коллизии | Геометрия модели, габаритный бокс, отдельный меш или отключённая коллизия |

Можно экспортировать всю сцену или выделение. Для вспомогательных объектов и коллекций включите **Исключить**. Для связанных копий используйте **Alt+D**. Модификаторы, собственные коллизии и материалы на уровне объекта могут потребовать отдельных ресурсов.

## 3. Совместимость

| Компонент | Проверенная конфигурация |
| --- | --- |
| Платформа | Windows x64, Blender 5.3.1 |
| War Thunder CDK | DaEditorX ревизии `c8315eb735`, шаблон `flat_location_4_tests` |
| Зависимости Blender | [dag4blend](https://github.com/GaijinEntertainment/DagorEngine/tree/main/prog/tools/dag4blend) и пакет Python `zstandard` для чтения сжатого `riDesc.bin` |
| Интерфейс | Русский и английский |

В каждой точке карты высот сохраняется верхняя поверхность. Мосты, тоннели и навесы делайте отдельными моделями. Обработка шести масок рельефа и усиленных коллизий стен рассчитана на конкретную сцену Enshujyo. В этой версии нет поддержки произвольных схем шейдеров, UDIM, анимации и экспорта навигации для ботов.

## 4. Установка

1. Установите War Thunder CDK в папку War Thunder. Проверьте, что `dagored.cmd` запускает DaEditorX.
2. Установите и включите **dag4blend**. В консоли Python в Blender выполните `import zstandard`. Если модуль не найден, установите его в среду Python самого Blender.
3. Скачайте **[WT_Map_Exporter.zip](https://github.com/Grovymon/WT-Map-Exporter/releases/latest/download/WT_Map_Exporter.zip)** из раздела Releases. Оставьте архив запакованным.
4. Откройте **Правка → Настройки → Дополнения → ▾ → Установить с диска**, выберите ZIP и включите **WT Map Exporter**.
5. Наведите курсор на 3D-вид и нажмите **N → WT CDK**. Язык можно поменять в верхней части панели.

## 5. Первый экспорт

1. Сохраните рабочую копию сцены и перейдите в **Объектный режим**. В разделе **Проект** укажите в поле **Путь к CDK** каталог с `dagored.cmd`. Оставьте поле **Папка** пустым для экспорта прямо в CDK.
2. Задайте новое **Имя карты**, например `clock_square`. Используйте от 2 до 40 строчных латинских букв, цифр и знаков подчёркивания. Первый символ должен быть буквой.
3. Проверьте UV0 у каждой модели и назначьте материалы Principled BSDF всем используемым слотам. Для одной сетки земли выберите тип **Рельеф**. Если пропустить этот шаг, плагин создаст плоскую поверхность.
4. В разделе **Параметры экспорта** подберите значение **Сторона, м**, чтобы карта с центром в начале координат охватила всю сцену. Для демосцены укажите `512` и разрешение карты высот `256`. Ось Z Blender станет осью Y в CDK.
5. Нажмите **Проверить сцену**, затем **Экспортировать всю карту**. Ещё раз сохраните рабочую копию, чтобы Blender запомнил присвоенные объектам ID.
6. Нажмите **Открыть в DaEditorX**. Для демосцены файл проекта находится в `levels/clock_square/clock_square.level.blk`.

> [!NOTE]
> Плагин создаёт редактируемый проект CDK. Чтобы запустить карту в игре, нужно [собрать локацию](https://wiki.warthunder.com/cdk/creation_location), упаковать пользовательские ресурсы и [создать миссию](https://wiki.warthunder.com/cdk/761-singleplayer-mission-creation-basics). Проверка в игровом клиенте проводится отдельно.

## 6. Обновление карты

Закройте проект в DaEditorX и нажмите **Обновить существующую карту**. Плагин синхронизирует всю экспортируемую сцену, включая удаления. Перемещайте объекты в Blender и повторяйте экспорт, чтобы статические коллизии совпадали с моделями.

| Путь | Назначение |
| --- | --- |
| `levels/<имя>/.wtme.json` | Список созданных файлов. При ручных изменениях или отсутствии файла обновление остановится. |
| `develop/assets/entities/wtme_<имя>/` | Модели, текстуры и правила регистрации |
| `wtme_backups/<имя>/` | Резервные копии проекта и ресурсов по дате и времени |
| `wtme_logs/` | Журналы проверки и экспорта |

Если плагин обнаружил ручные правки, экспортируйте сцену под другим именем и сравните проекты. Сохраните исходный файл `.wtme.json`.

## 7. Сборка и тесты

Откройте PowerShell в корне репозитория. Добавьте Python и Blender в PATH и подставьте свой путь к CDK. Первая команда Python создаёт установочный ZIP. Для проверки экспорта Blender использует временную папку.

```powershell
$cdk = "D:\SteamLibrary\steamapps\common\War Thunder\WarThunderCDK"
python tests/release.py
$zip = (Resolve-Path build/WT_Map_Exporter.zip).Path
blender -b --factory-startup --python-exit-code 1 --python tests/regression.py -- $cdk $zip
blender -b --factory-startup --python-exit-code 1 --python tests/demo.py
blender -b --factory-startup --disable-autoexec tests/demo.blend --python-exit-code 1 --python tests/demo_export.py -- $cdk $zip
```

При успешной проверке появятся строки `REGRESSION PASS` и `DEMO PASS`. Чтобы попробовать экспорт вручную, откройте сгенерированный файл `tests/demo.blend`.

## 8. Обратная связь

[Создайте Issue](https://github.com/Grovymon/WT-Map-Exporter/issues), укажите версии Blender и CDK, выбранную команду и шаги для повторения ошибки. Приложите фрагмент журнала из раздела **Открыть журнал**. Скройте личные пути и прикладывайте только те материалы, которые разрешено публиковать.

[Сообщество в Discord](https://discord.gg/gUPsQCnTeN) · [Релизы](https://github.com/Grovymon/WT-Map-Exporter/releases)

Независимый проект [Grovymon](https://github.com/Grovymon). War Thunder, CDK и dag4blend распространяются Gaijin отдельно.
