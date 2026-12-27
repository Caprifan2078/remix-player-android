# Remix Player

Локальный MP3-плеер и студия ремиксов: Android-приложение на Kotlin (Media3 ExoPlayer, эффекты, субтитры/LRC, стемы, локальное распознавание речи) и отдельная ПК-версия (Go + Edge `--app` + JS).

## Android (v0.66)

- Исходники: `RemixPlayer_v0.66_source.zip` в корне (проект `RemixPlayer_v0.66/` внутри).
- Дополнительные патчи и QA-скрипты: `patches/`, `model-qa/`, `qa/`.
- CI: `.github/workflows/remix-build.yml` — проверяет SHA-256 архива, распаковывает его, применяет патчи, запускает JVM-тесты, собирает debug APK и прогоняет QA.
- Внутренний `README.md` в архиве начинается с описания v0.64.0 и считается историческим; актуальный релиз — **0.66**.

### Что важно знать

- APK требует Android SDK 35, JDK 17, Gradle 8.9; в CI он собирается, но на устройстве автором не проверялся.
- Модели Vosk (распознавание речи) загружаются из каталога издателя без закреплённого SHA-256; остальные модели (Demucs/AST) имеют проверенные хеши.

## ПК-версия

Лежит в ветке `qa/desktop-preview-polish-20261218`, каталог `desktop-preview/`:

```powershell
cd desktop-preview
go run .
```

Сервер слушает `127.0.0.1` на случайном порту, открывает Edge в режиме приложения; локальная библиотека, импорт ZIP, режимы скорости/тона, реверб, стемы.

## Сборка Android вручную

```powershell
Expand-Archive .\RemixPlayer_v0.66_source.zip -DestinationPath .\source
cd .\source\RemixPlayer_v0.66
gradle :app:assembleDebug
```

APK появится в `app/build/outputs/apk/debug/app-debug.apk`.
