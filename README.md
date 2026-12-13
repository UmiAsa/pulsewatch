\# Pulsewatch

Фоновый мониторинг сайта и каналов на Python с уведомлениями Telegram, встроенными кнопками и антиспам

\# Pulsewatch



\* ОПИСАНИЕ.

Это фоновой монитор на Python, который проверяет HTTP- и TCP-цели и отправляет уведомления о статусе в Telegram с помощью встроенных кнопок, антиспам-подавления, локальных временных меток и заголовков браузера.



Поддерживаемые типы и функции целевых целей:

\- `http' — HTTP/HTTPS проверяет ожидаемую валидацию статусного кода, перенаправление и необязательное сопоставление подстрок ('contains').

\- `tcp' — проверка доступности сокета по 'host' и 'port'.

\- Заголовки браузера («User-Agent», «Accept», «Accept-Language») и поддержка прокси среды («trust\_env=True» через «httpx»).

\- Оповещения Telegram с встроенными кнопками URL, сохранением состояния и предотвращением дублирования сбоев.

\- Локальные временные метки в журналах/оповещениях и безголовое фоновое выполнение на Windows через 'pythonw.exe'.



\* УСТАНОВКА.

1\. Клонируйте репозиторий и войдите в каталог проектов:

|

&#x20;  ```Powershell

&#x20;git клон \[https://github.com/UmiAsa/Pulsewatch.git](https://github.com/UmiAsa/Pulsewatch.git)

&#x20;CD Pulsewatch

|

\* Создание виртуальной среды и установка зависимостей: в PowerShell

|

python -m venv .venv

.\\.venv\\Scripts\\Activate.ps1

установка PIP HTTPX

|

\* Скопируйте пример конфигурации и шаблона окружения: в PowerShell

|

Copy-item .env.example .env

Copy-Item config.example.toml config.toml

|

Заполните учетные данные Telegram в .env и настройте target, interval\_seconds и timeout\_seconds в config.toml.

&#x20;\*УЗА.

&#x20;Запустите один цикл проверки в консоли: в PowerShell

|

.\\.venv\\Scripts\\python.exe -m Pulsewatch.runner --once

|

Непрерывный запуск в фоновом режиме Windows без окна консоли: в PowerShell

|

Start-Process -WorkingDirectory "D:\\pulsewatch" -FilePath "D:\\pulsewatch\\.venv\\Scripts\\pythonw.exe" -ArgumentList "-m Pulsewatch.runner --log logs\\pulsewatch.log"

&#x20;\*ДОПОЛНИТЕЛЬНЫЕ ФУНКЦИИ.

&#x20;\*Планировщик задач (taskschd.msc): Может запускаться автоматически при входе или запуске, указав действие на .venv\\Scripts\\pythonw.exe с помощью -m Pulsewatch.runner --log logs\\pulsewatch.log и рабочего каталога D:\\pulsewatch.

&#x20;\*Игнорированные артефакты во время выполнения (.gitignore): .env, .venv/, logs/, и data/ исключены из контроля версий, поэтому секреты, журналы и локальное состояние не фиксируются.

