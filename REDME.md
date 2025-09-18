# Description
Mobile game bot

# Installation

1. **Install Python dependencies:**

```bash
pip install -r requirements.txt
```

# Copy example Android instances configuration
``
cp conf/android.instance.list.example.ini conf/android.instance.list.ini
``

# Copy main configuration
``
cp conf/config.example.ini conf/config.ini
``

Make sure adb_path in config.ini points to LDPlayer ADB, not the native one.

# Emulator Requirements
Screen resolution: 540x960, vertical

DPI: 240

LDPlayer version: 9

# Compatibility Mode
Enable Windows 7 Compatibility Mode for the LDPlayer headless executable:

``
C:\Program Files\ldplayer9box\Ld9BoxHeadless.exe
``

# ADB Setup
To ensure full functionality, download Android Platform Tools and add them to your system PATH:

``
setx PATH "%PATH%;C:\Program Files\android-sdk-windows\platform-tools"
``
