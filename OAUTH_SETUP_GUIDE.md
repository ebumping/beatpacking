# OAuth2 Setup Guide for Google Drive Access

## 🔧 Quick Setup Steps

### Step 1: Get OAuth2 Credentials
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Enable the **Google Drive API**:
   - Go to "APIs & Services" → "Library"
   - Search for "Google Drive API" and enable it
4. Create OAuth2 credentials:
   - Go to "APIs & Services" → "Credentials"
   - Click "Create Credentials" → "OAuth 2.0 Client IDs"
   - Choose "Desktop application"
   - Download the JSON file

### Step 2: Replace Credentials File
1. Rename the downloaded file to `credentials.json`
2. Replace the existing `credentials.json` in this project
3. Make sure it contains your real client_id and client_secret (not "your-client-id")

### Step 3: Run OAuth Setup
```bash
python oauth_setup.py
```

This will:
- Open your browser for authorization
- Create a `token.json` file with your access token
- Allow the bot to access your Google Drive

### Step 4: Restart the Bot
```bash
python main.py --web-interface
```

## 📁 Folder Structure for Audio Processing

After OAuth setup, create this folder structure in your Google Drive:

```
📁 My Drive
├── 📁 audio-source/          # Put your 10-minute mix files here
│   ├── 🎵 mix1.mp3
│   ├── 🎵 mix2.wav
│   └── 🎵 mix3.flac
└── 📁 packs/                 # Bot creates sample packs here (auto-created)
    ├── 📦 pale-strata-edm-pack-001.zip
    ├── 📦 pale-strata-hiphop-pack-002.zip
    └── 📦 pale-strata-trap-pack-003.zip
```

## 🎵 How It Works

1. **Upload** your 10-minute audio mixes to the `audio-source` folder
2. **Bot scans** for new files automatically
3. **AI analyzes** the music for beats, tempo, and genre
4. **Creates segments** of 15-60 seconds with professional naming
5. **Uploads** organized sample packs back to the `packs` folder

## 🔍 Troubleshooting

**"No files found":**
- Make sure files are in a folder the bot can access
- Check that OAuth2 setup completed successfully
- Verify file formats are supported (MP3, WAV, FLAC, etc.)

**"Authentication failed":**
- Re-run `python oauth_setup.py`
- Check that credentials.json contains real OAuth2 credentials
- Make sure Google Drive API is enabled in your project

**"Permission denied":**
- The bot needs access to your Google Drive
- Complete the browser authorization when prompted
- Check that token.json was created successfully

## 🚀 Ready to Go!

Once setup is complete, your bot will:
- ✅ Automatically monitor Google Drive for new audio files
- ✅ Create professional sample packs with genre-based naming
- ✅ Provide a web interface for monitoring and control
- ✅ Generate high-quality 15-60 second musical segments