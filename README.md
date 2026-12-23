# yt-audio dla Androida

**Płytoteka z YouTube w telefonie:** wklejasz link (albo wybierasz „Udostępnij” w aplikacji YouTube), dostajesz plik audio z okładką i tagami i słuchasz go w aplikacji.

*An Android app that saves audio from YouTube into a tagged music library and plays it. Everything runs on the phone. Polish UI.*

Inne wersje: [Linux](https://github.com/danieljan777/yt-audio) · [Windows](https://github.com/danieljan777/yt-audio-windows)

## Możliwości

- Pobieranie ścieżki audio bezpośrednio na telefon, bez zewnętrznego serwera
- Utwory we wspólnym folderze `Muzyka/yt-audio`, widoczne dla innych odtwarzaczy
- Playlisty, kolekcja, odtwarzacz i radio z podobnymi utworami
- Opcjonalne logowanie do YouTube (prywatne playlisty i polubione)

## Wymagania

- Telefon z Androidem 7.0 lub nowszym, procesor **arm64**

## Budowanie i instalacja

Aplikację buduje się ze źródeł na **Linuksie lub macOS**. Potrzebne są:

- JDK 17
- Android SDK (platforma 35), wskazany zmienną `ANDROID_HOME`
- Gradle 8.9 lub nowszy (lub Android Studio)
- Python **3.11** dostępny jako `python3`
- `git`, `curl`, `unzip`, `sha1sum`

```bash
git clone https://github.com/danieljan777/yt-audio-android.git
cd yt-audio-android
./fetch-native.sh        # pobiera ffmpeg i QuickJS z Maven Central
gradle assembleDebug
```

Gotowy plik: `app/build/outputs/apk/debug/app-debug.apk`. Zainstaluj go przez `adb install` albo skopiuj na telefon i otwórz (Android poprosi o zgodę na instalację z nieznanego źródła).

## Konto i prywatność

- Logowanie jest opcjonalne. Odbywa się w oknie logowania Google wewnątrz aplikacji.
- Aplikacja zapisuje tylko ciasteczka `youtube.com`, w swoim prywatnym folderze. „Wyloguj” je usuwa.
- Po zalogowaniu pobrania odbywają się w imieniu Twojego konta. YouTube może ograniczyć konto, z którego pobiera się dużo.
- Wewnętrzny serwer działa tylko na `127.0.0.1` i wymaga losowego tokenu.

`yt-dlp` ma przypiętą wersję w `app/build.gradle.kts`. Gdy pobieranie przestanie działać, podnieś ją i zbuduj aplikację ponownie.

## Zastrzeżenie

Projekt do użytku osobistego. Pobieraj tylko treści, do których masz prawo. Pobieranie z YouTube może naruszać jego regulamin; odpowiedzialność za sposób użycia spoczywa na użytkowniku. Projekt nie jest powiązany z YouTube ani Google.

## Licencja

Kod: [MIT](LICENSE). Krój Bricolage Grotesque: [SIL Open Font License](app/src/main/python/static/fonts/OFL.txt).

`fetch-native.sh` pobiera programy z projektu [youtubedl-android](https://github.com/yausername/youtubedl-android) (GPL-3.0). Jeśli udostępniasz zbudowany plik APK, musisz spełnić warunki licencji dołączonych składników, w tym GPL.
