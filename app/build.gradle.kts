plugins {
    id("com.android.application")
    id("com.chaquo.python")
}

android {
    namespace = "pl.ytaudio"
    compileSdk = 35

    defaultConfig {
        applicationId = "pl.ytaudio"
        minSdk = 24
        targetSdk = 35
        versionCode = 2
        versionName = "0.2-proba"
        // telefon to arm64; -Pemulator dokłada procesor komputera
        ndk { abiFilters += if (project.hasProperty("emulator")) listOf("x86_64") else listOf("arm64-v8a") }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    // ffmpeg i qjs to programy: muszą wylądować na dysku telefonu, nietknięte
    packaging {
        jniLibs {
            useLegacyPackaging = true
            keepDebugSymbols += "**/*.so"
        }
    }
}

chaquopy {
    defaultConfig {
        version = "3.11"
        buildPython("/usr/bin/env", "python3")
        pip {
            install("yt-dlp==2026.12.12")
            install("yt-dlp-ejs==0.9.0")
            install("mutagen==1.48.1")
        }
    }
}
