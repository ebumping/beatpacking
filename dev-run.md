# Development Setup & Run Instructions

## Prerequisites

### Python Environment
- Python 3.11 or higher
- pip package manager

### Required Python Packages
Install all dependencies:
```bash
pip install -r requirements-dev.txt
```

Or install individually:
```bash
pip install apscheduler flask google-api-python-client google-auth google-auth-httplib2 google-auth-oauthlib librosa numpy soundfile pydub psutil python-dotenv werkzeug
```

## Google Drive API Setup

### 1. Create Google Cloud Project
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing one
3. Enable the Google Drive API
4. Go to "Credentials" → "Create Credentials" → "OAuth 2.0 Client IDs"
5. Choose "Desktop application"
6. Download the credentials JSON file

### 2. Configure Credentials
1. Rename downloaded file to `credentials.json`
2. Place it in the project root directory
3. The file should look like:
```json
{
  "installed": {
    "client_id": "your-actual-client-id.apps.googleusercontent.com",
    "project_id": "your-project-id",
    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
    "token_uri": "https://oauth2.googleapis.com/token",
    "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
    "client_secret": "your-actual-client-secret",
    "redirect_uris": ["http://localhost"]
  }
}
```

## Environment Configuration

### 1. Create .env File (Optional)
Copy `.env.example` to `.env` and customize settings:
```bash
cp .env.example .env
```

### 2. Key Configuration Options
- `SCHEDULE_TYPE`: Set to "interval" or "cron"
- `SCHEDULE_INTERVAL_HOURS`: Hours between automated runs (default: 24)
- `DRIVE_FOLDER_ID`: Specific Google Drive folder to monitor (optional)
- `LOG_LEVEL`: Set to DEBUG, INFO, WARNING, or ERROR

## Running the Application

### 1. Command Line Options

#### Start with Web Interface (Recommended)
```bash
python main.py --web-interface
```
Web dashboard will be available at: http://localhost:5000

#### Start in Scheduling Mode Only
```bash
python main.py --schedule
```

#### One-time Processing Run
```bash
python main.py --run-once
```

#### Help and Options
```bash
python main.py --help
```

### 2. First Run Authentication
1. On first run, a browser will open for Google OAuth
2. Sign in with your Google account
3. Grant permissions to access Google Drive
4. The app will save authentication tokens for future use

### 3. Demo Mode
If you haven't set up Google credentials yet, the app runs in demo mode:
- Web interface works fully
- Google Drive integration is disabled
- All other features are functional

## Folder Structure

### Input
- The bot monitors your entire Google Drive by default
- To monitor a specific folder, set `DRIVE_FOLDER_ID` in `.env`

### Output
- Processed sample packs are uploaded to a `packs/` folder in your Google Drive
- Local temp files are stored in `temp/` directory

## Supported Audio Formats
- MP3, WAV, FLAC, AIFF, OGG, M4A
- Duration: 30 seconds to 20 minutes (configurable)

## Web Dashboard Features
- Real-time bot status monitoring
- Processing statistics and recent activity
- Manual processing controls
- Log viewing
- Configuration overview

## Troubleshooting

### Common Issues

#### "Demo credentials detected"
- Replace `credentials.json` with real Google API credentials

#### Port 5000 already in use
- Change port in `config.py` or kill the process using port 5000

#### Audio processing errors
- Ensure audio files are in supported formats
- Check file permissions and disk space

#### Google Drive quota exceeded
- Check your Google Drive storage and API quotas
- Consider processing fewer files per run

### Logs
- Application logs: `logs/audio_bot.log`
- Error logs: `logs/errors.log`
- Console output shows real-time status

## Development Notes

### Adding New Audio Formats
Edit `config.py` and update `SUPPORTED_AUDIO_FORMATS` list

### Customizing Beat Detection
Modify parameters in `config.py`:
- `DEFAULT_START_BPM`: Starting BPM for beat detection
- `BEAT_TIGHTNESS`: Beat tracking sensitivity
- `MIN_BEAT_SEGMENTS`: Minimum beats per sample pack

### Scheduling Customization
- Interval-based: Set hours between runs
- Cron-based: Use standard cron expressions

## Production Deployment
- Use a proper WSGI server (gunicorn, uWSGI)
- Set up SSL/HTTPS for web interface
- Configure proper logging rotation
- Monitor disk space for temp files
- Set up Google Drive API quotas appropriately