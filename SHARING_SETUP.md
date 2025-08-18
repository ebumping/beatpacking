# Google Drive Sharing Setup Guide

## ⚠️ Important: Service Account File Access

Your audio processing bot uses a **service account** for Google Drive access, which means it can only see files and folders that are explicitly shared with it.

## 📧 Service Account Email
**Share files with:** `replit@gen-lang-client-0078021046.iam.gserviceaccount.com`

## 🔧 How to Share Audio Files

### Method 1: Share Individual Files
1. Right-click on your audio file in Google Drive
2. Select "Share"
3. Add the service account email: `replit@gen-lang-client-0078021046.iam.gserviceaccount.com`
4. Set permission to "Editor" or "Viewer"
5. Click "Send"

### Method 2: Share a Folder (Recommended)
1. Create a folder called "audio-source" in Google Drive
2. Right-click on the folder → "Share"  
3. Add the service account email: `replit@gen-lang-client-0078021046.iam.gserviceaccount.com`
4. Set permission to "Editor"
5. Upload your audio files to this shared folder

## 🎵 Supported Audio Formats
- **MP3** (.mp3)
- **WAV** (.wav) 
- **FLAC** (.flac)
- **AIFF** (.aiff)
- **OGG** (.ogg)
- **M4A** (.m4a)

## ✅ Testing the Setup

After sharing files:
1. Go to the bot's web interface
2. Click "Trigger Manual Run"
3. Check the logs to see if files are discovered
4. The bot should show: "Found X audio files to process"

## 🔍 Troubleshooting

**Bot shows "Found 0 audio files":**
- Files are not shared with the service account
- Check that you used the correct email address
- Ensure permission is set to "Editor" or "Viewer"

**Files found but processing fails:**
- Check file size (max ~100MB recommended)
- Ensure files are valid audio formats
- Check bot logs for specific error messages

## 📦 Sample Pack Output

Processed sample packs will appear in the "packs" folder, which is automatically created and managed by the bot.

---

**Need Help?** Check the bot's web interface logs for detailed information about file discovery and processing.