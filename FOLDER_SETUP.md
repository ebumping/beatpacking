# Google Drive Folder Setup Guide

## Setting Up Your Target Folder

The bot can work with Google Drive folders in two ways:

### Option 1: Using Folder Name (Recommended for simplicity)
Set your folder name directly in the environment variable:
```
DRIVE_FOLDER_ID=pale_strata
```

The bot will automatically:
- Search for a folder with this name
- Convert it to the proper folder ID
- Use it for processing

### Option 2: Using Folder ID (More precise)
Get the folder ID from the Google Drive URL and use it directly:
```
DRIVE_FOLDER_ID=1AbCdEfGhIjKlMnOpQrStUvWxYz
```

## How to Find Your Folder ID

1. Open Google Drive in your browser
2. Navigate to the folder you want to monitor
3. Look at the URL - the folder ID is the long string after `/folders/`
   - Example: `https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOpQrStUvWxYz`
   - The ID would be: `1AbCdEfGhIjKlMnOpQrStUvWxYz`

## Folder Structure

The bot will create this structure in your target folder:

```
your-target-folder/           <- Your main folder (pale_strata)
├── song1.mp3                <- Your audio files to process
├── song2.wav
├── mix3.flac
└── packs/                   <- Generated sample packs (created by bot)
    ├── AutoPack_song1_20250818/
    ├── AutoPack_song2_20250818/
    └── AutoPack_mix3_20250818/
```

## Troubleshooting

### Error: "File not found"
- Make sure the folder name is spelled correctly
- Ensure the folder exists and is not in the trash
- Check that you have proper permissions to access the folder

### Error: "Multiple folders found"
- If you have multiple folders with the same name, the bot will use the first one
- Consider using the folder ID instead for precise targeting

### Bot Can't Find Folder
- Make sure your Google Drive credentials are properly set up
- Verify the folder is not nested too deeply
- Try using the full folder ID instead of the name