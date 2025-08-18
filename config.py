"""
Configuration settings for the Audio Processing Bot
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    """Configuration class for the audio processing bot"""
    
    def __init__(self):
        # Base directories
        self.BASE_DIR = Path(__file__).parent.absolute()
        self.TEMP_DIR = self.BASE_DIR / "temp"
        self.LOGS_DIR = self.BASE_DIR / "logs"
        self.CREDENTIALS_DIR = self.BASE_DIR
        
        # Create directories if they don't exist
        self.TEMP_DIR.mkdir(exist_ok=True)
        self.LOGS_DIR.mkdir(exist_ok=True)
        
        # Google Drive Configuration
        self.GOOGLE_CREDENTIALS_FILE = os.getenv(
            'GOOGLE_CREDENTIALS_FILE', 
            str(self.CREDENTIALS_DIR / 'credentials.json')
        )
        # Handle credentials from environment variable (Replit Secrets)
        self.GOOGLE_DRIVE_CREDENTIALS = os.getenv('GOOGLE_DRIVE_CREDENTIALS', '')
        self.GOOGLE_TOKEN_FILE = os.getenv(
            'GOOGLE_TOKEN_FILE',
            str(self.CREDENTIALS_DIR / 'token.json')
        )
        self.DRIVE_FOLDER_ID = os.getenv('DRIVE_FOLDER_ID', '')  # Root folder to monitor
        self.PACKS_FOLDER_NAME = os.getenv('PACKS_FOLDER_NAME', 'packs')
        
        # Scheduling Configuration
        self.SCHEDULE_TYPE = os.getenv('SCHEDULE_TYPE', 'cron')  # 'cron' or 'interval'
        self.SCHEDULE_INTERVAL_HOURS = int(os.getenv('SCHEDULE_INTERVAL_HOURS', '24'))
        self.SCHEDULE_HOUR = int(os.getenv('SCHEDULE_HOUR', '9'))  # 9 AM
        self.SCHEDULE_MINUTE = int(os.getenv('SCHEDULE_MINUTE', '0'))
        self.RUN_ON_STARTUP = os.getenv('RUN_ON_STARTUP', 'false').lower() == 'true'
        
        # Audio Processing Configuration
        self.ENABLE_AUDIO_PROCESSING = os.getenv('ENABLE_AUDIO_PROCESSING', 'true').lower() == 'true'
        self.SUPPORTED_AUDIO_FORMATS = ['mp3', 'wav', 'flac', 'aiff', 'ogg', 'm4a']
        self.MIN_AUDIO_DURATION_SECONDS = int(os.getenv('MIN_AUDIO_DURATION_SECONDS', '30'))
        self.MAX_AUDIO_DURATION_SECONDS = int(os.getenv('MAX_AUDIO_DURATION_SECONDS', '1200'))  # 20 minutes
        
        # Beat Detection Configuration
        self.DEFAULT_START_BPM = float(os.getenv('DEFAULT_START_BPM', '120.0'))
        self.BEAT_TIGHTNESS = int(os.getenv('BEAT_TIGHTNESS', '100'))
        
        # Smart Segmentation Configuration - Larger, more cohesive musical segments
        self.MIN_SEGMENT_MEASURES = int(os.getenv('MIN_SEGMENT_MEASURES', '8'))  # 8 measures minimum
        self.MAX_SEGMENT_MEASURES = int(os.getenv('MAX_SEGMENT_MEASURES', '32'))  # 32 measures maximum  
        self.PREFERRED_SEGMENT_MEASURES = int(os.getenv('PREFERRED_SEGMENT_MEASURES', '16'))  # 16 measures ideal
        self.TIME_SIGNATURE = int(os.getenv('TIME_SIGNATURE', '4'))  # 4/4 time signature
        
        # Ultra-Conservative Segmentation - Massive Sections Only  
        self.DYNAMICS_SENSITIVITY = float(os.getenv('DYNAMICS_SENSITIVITY', '15.0'))  # Almost never cut
        self.STRUCTURAL_CHANGE_THRESHOLD = float(os.getenv('STRUCTURAL_CHANGE_THRESHOLD', '15.0'))  # Only detect earth-shaking changes
        self.MIN_SEGMENT_DURATION_SECONDS = float(os.getenv('MIN_SEGMENT_DURATION_SECONDS', '240.0'))  # 4 minutes minimum - FORCE longer
        self.MAX_SEGMENT_DURATION_SECONDS = float(os.getenv('MAX_SEGMENT_DURATION_SECONDS', '600.0'))  # 10 minutes maximum
        
        # Genre Detection Configuration
        self.ENABLE_GENRE_DETECTION = os.getenv('ENABLE_GENRE_DETECTION', 'true').lower() == 'true'
        self.MIN_SEGMENTS_PER_PACK = int(os.getenv('MIN_SEGMENTS_PER_PACK', '3'))  # Minimum segments to create a pack
        self.MAX_SEGMENTS_PER_PACK = int(os.getenv('MAX_SEGMENTS_PER_PACK', '50'))  # Maximum segments per pack
        self.COMBINE_SOURCE_FILES = os.getenv('COMBINE_SOURCE_FILES', 'true').lower() == 'true'  # Combine multiple files into larger packs
        
        self.SEGMENT_FADE_MS = int(os.getenv('SEGMENT_FADE_MS', '50'))  # Longer fade for musical segments
        
        # Sample Pack Configuration
        self.PACK_NAME_PREFIX = os.getenv('PACK_NAME_PREFIX', '')  # No prefix for clean names
        self.INCLUDE_METADATA_FILES = os.getenv('INCLUDE_METADATA_FILES', 'true').lower() == 'true'
        self.PACK_FORMAT = os.getenv('PACK_FORMAT', 'zip')  # 'zip' or 'folder'
        self.SAMPLE_FORMAT = os.getenv('SAMPLE_FORMAT', 'wav')  # Output format for samples
        self.SAMPLE_QUALITY = int(os.getenv('SAMPLE_QUALITY', '24'))  # Bit depth
        self.SAMPLE_RATE = int(os.getenv('SAMPLE_RATE', '44100'))  # Sample rate for compatibility
        
        # Key Detection Configuration
        self.ENABLE_KEY_DETECTION = os.getenv('ENABLE_KEY_DETECTION', 'true').lower() == 'true'
        self.KEY_DETECTION_METHOD = os.getenv('KEY_DETECTION_METHOD', 'krumhansl')
        
        # File Management Configuration
        self.PROCESSED_FILES_DB = os.getenv(
            'PROCESSED_FILES_DB',
            str(self.BASE_DIR / 'processed_files.json')
        )
        self.CLEANUP_TEMP_FILES = os.getenv('CLEANUP_TEMP_FILES', 'true').lower() == 'true'
        self.KEEP_ORIGINAL_FILES = os.getenv('KEEP_ORIGINAL_FILES', 'false').lower() == 'true'
        
        # Logging Configuration
        self.LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
        self.LOG_FILE = os.getenv('LOG_FILE', str(self.LOGS_DIR / 'audio_bot.log'))
        self.LOG_MAX_BYTES = int(os.getenv('LOG_MAX_BYTES', '10485760'))  # 10MB
        self.LOG_BACKUP_COUNT = int(os.getenv('LOG_BACKUP_COUNT', '5'))
        
        # Notification Configuration
        self.ENABLE_NOTIFICATIONS = os.getenv('ENABLE_NOTIFICATIONS', 'false').lower() == 'true'
        self.NOTIFICATION_EMAIL = os.getenv('NOTIFICATION_EMAIL', '')
        
        # Rate Limiting Configuration
        self.DRIVE_API_REQUESTS_PER_SECOND = int(os.getenv('DRIVE_API_REQUESTS_PER_SECOND', '10'))
        self.MAX_RETRIES = int(os.getenv('MAX_RETRIES', '3'))
        self.RETRY_BACKOFF_FACTOR = int(os.getenv('RETRY_BACKOFF_FACTOR', '2'))
        
        # Performance Configuration
        self.MAX_CONCURRENT_PROCESSING = int(os.getenv('MAX_CONCURRENT_PROCESSING', '1'))
        self.LIBROSA_HOP_LENGTH = int(os.getenv('LIBROSA_HOP_LENGTH', '512'))
        self.LIBROSA_SAMPLE_RATE = int(os.getenv('LIBROSA_SAMPLE_RATE', '22050'))
        
        # Validation
        self._validate_config()
    
    def _validate_config(self):
        """Validate configuration settings"""
        errors = []
        
        # Validate numeric ranges
        if self.SCHEDULE_INTERVAL_HOURS <= 0:
            errors.append("SCHEDULE_INTERVAL_HOURS must be positive")
        
        if not (0 <= self.SCHEDULE_HOUR <= 23):
            errors.append("SCHEDULE_HOUR must be between 0 and 23")
        
        if not (0 <= self.SCHEDULE_MINUTE <= 59):
            errors.append("SCHEDULE_MINUTE must be between 0 and 59")
        
        if self.MIN_AUDIO_DURATION_SECONDS <= 0:
            errors.append("MIN_AUDIO_DURATION_SECONDS must be positive")
        
        if self.MAX_AUDIO_DURATION_SECONDS <= self.MIN_AUDIO_DURATION_SECONDS:
            errors.append("MAX_AUDIO_DURATION_SECONDS must be greater than MIN_AUDIO_DURATION_SECONDS")
        
        # Validate segmentation settings
        if self.MIN_SEGMENT_MEASURES <= 0:
            self.MIN_SEGMENT_MEASURES = 4
        
        if self.MAX_SEGMENT_MEASURES <= self.MIN_SEGMENT_MEASURES:
            self.MAX_SEGMENT_MEASURES = max(self.MIN_SEGMENT_MEASURES + 1, 16)
        
        if self.MIN_SEGMENT_DURATION_SECONDS <= 0:
            self.MIN_SEGMENT_DURATION_SECONDS = 8.0
        
        if self.MAX_SEGMENT_DURATION_SECONDS <= self.MIN_SEGMENT_DURATION_SECONDS:
            self.MAX_SEGMENT_DURATION_SECONDS = max(self.MIN_SEGMENT_DURATION_SECONDS + 1, 32.0)
        
        # Validate enum values
        if self.SCHEDULE_TYPE not in ['cron', 'interval']:
            errors.append("SCHEDULE_TYPE must be 'cron' or 'interval'")
        
        if self.PACK_FORMAT not in ['zip', 'folder']:
            errors.append("PACK_FORMAT must be 'zip' or 'folder'")
        
        if self.SAMPLE_FORMAT not in ['wav', 'mp3', 'flac']:
            errors.append("SAMPLE_FORMAT must be 'wav', 'mp3', or 'flac'")
        
        if self.LOG_LEVEL not in ['DEBUG', 'INFO', 'WARNING', 'ERROR']:
            errors.append("LOG_LEVEL must be DEBUG, INFO, WARNING, or ERROR")
        
        if errors:
            raise ValueError(f"Configuration errors:\n" + "\n".join(f"- {error}" for error in errors))
    
    def has_google_credentials(self):
        """Check if Google credentials are properly configured"""
        # Check if credentials are provided via environment variable (Replit Secrets)
        if self.GOOGLE_DRIVE_CREDENTIALS:
            return True
        
        # Fallback to checking credentials file
        return (
            os.path.exists(self.GOOGLE_CREDENTIALS_FILE) and
            os.path.getsize(self.GOOGLE_CREDENTIALS_FILE) > 0
        )
    
    def to_dict(self):
        """Convert configuration to dictionary (for debugging/logging)"""
        return {
            attr: getattr(self, attr) 
            for attr in dir(self) 
            if not attr.startswith('_') and not callable(getattr(self, attr))
        }
    
    def __repr__(self):
        """String representation of configuration"""
        return f"Config(schedule_type={self.SCHEDULE_TYPE}, drive_folder={self.DRIVE_FOLDER_ID})"
