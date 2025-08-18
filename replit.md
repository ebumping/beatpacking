# Overview

This is a Google Drive Audio Processing Bot that automatically monitors a Google Drive folder for new audio files, processes them using LibROSA for beat detection and audio analysis, and creates organized sample packs. The bot uses machine learning techniques to analyze audio characteristics like tempo, key, and rhythm patterns, then segments the audio into categorized samples (drums, bass, melody, etc.) and uploads the results back to Google Drive as organized sample packs.

## Recent Changes (August 17-18, 2025)
- ✓ Fixed Google Drive authentication to gracefully handle demo mode
- ✓ Added missing error.html template for web interface error handling
- ✓ Resolved type errors in audio processing and logging modules
- ✓ Successfully deployed web interface on port 5000 with real-time status monitoring
- ✓ Bot now runs in demo mode when Google credentials are not configured
- ✓ All core components initialized and operational
- ✓ Fixed Google Drive API query malformation that caused 400 errors
- ✓ Resolved "parents not in" syntax issue by using post-query filtering instead
- ✓ Added missing logs.html template and logs API endpoint  
- ✓ Added favicon route to prevent 404 errors
- ✓ Created requirements-dev.txt for local development setup
- ✓ Updated dev-run.md with comprehensive setup instructions
- ✓ Added automatic folder name to ID resolution (supports both names and IDs)
- ✓ Created FOLDER_SETUP.md guide for Google Drive folder configuration
- ✅ **MAJOR**: Completely redesigned audio segmentation system for musical coherence
  - Replaced beat-by-beat segmentation with intelligent musical phrase detection
  - Segments are now 8-32 measures long (15-60 seconds) suitable for DAWs and beat pads
  - Uses dynamics analysis, spectral changes, and musical structure for intelligent boundaries
  - Added fallback system for robust operation across different music styles
- ✓ Fixed web interface issues with processed files and logs display
- ✓ Added "Clear Processed Files" functionality for easy re-processing
- ✓ Improved file validation with better logging and size estimation
- ✓ Suppressed NumPy runtime warnings from LibROSA correlation calculations
- ✓ Added safe error handling for audio analysis edge cases
- ✅ **NEW**: Google Drive service account authentication support
  - Replaced OAuth2 with service account credentials for headless operation
  - Bot now fully operational with proper Google Drive integration
- ✅ **MAJOR**: Advanced genre detection and classification (August 18, 2025)
  - **ENHANCED**: Deep genre analysis (dubstep-drop, trap-808, tech-house, deep-house, hip-hop-808, dnb-break, lofi-groove, funk-bass, lead-synth, sub-bass)
  - Frequency domain analysis for accurate genre classification
  - Tempo-based and spectral feature detection for precise categorization
  - Professional naming: pale-strata-{genre}-{type}{number}.wav
- ✅ **NEW**: Larger, more cohesive sample packs
  - Increased minimum segment duration to 15 seconds, maximum to 60 seconds
  - Reduced segmentation sensitivity to create longer, more musical phrases
  - Combined pack creation from multiple source files (15-50 segments per pack)
  - Better utilization of source material with advanced segment selection
- ✅ **NEW**: Professional file naming system (August 18, 2025)
  - Replaced timestamp-based names with clean "pale-strata-{genre}-beat{number}.wav" format
  - Genre-based naming using improved genre classification
  - Zero-padded beat numbers for proper sorting
  - Fallback naming system for error handling
- ✅ **MAJOR**: Professional beat pad ready samples (August 18, 2025)
  - **CRITICAL**: Automatic silence removal from beginning and end of all segments
  - **CRITICAL**: Perfect looping with musical grid snapping for seamless beat pad use
  - Enhanced edge smoothing to eliminate awkward segment boundaries  
  - Applied micro-fades and normalization for professional sound quality
  - Segments now loop perfectly without manual adjustment in DAWs
- ✅ **NEW**: Fixed ZIP file duplicate warnings
  - Added duplicate tracking system during ZIP archive creation
  - Prevents multiple entries of same files in sample packs
  - Clean warning messages for debugging
- ✅ **NEW**: Improved Google Drive upload error handling
  - Clear error messages for service account upload limitations
  - Helpful solutions and alternatives for upload issues
  - Local backup confirmation when cloud upload fails
- ✅ **SECURITY**: Enhanced gitignore and credential protection (August 18, 2025)
  - Added comprehensive .gitignore to prevent credential leaks
  - Excluded attached_assets/, temp/, logs/, and all sensitive files
  - Implemented secure credential regeneration workflow
- ✅ **MAJOR**: Professional pack naming and smart musical segmentation (August 18, 2025)
  - **CLEAN NAMING**: Removed "AutoPack" and "prompt-dj-jam" prefixes for professional pack names
  - **FORMAT**: Clean pack naming: "Dubstep_140BPM_AMaj_0818.zip" instead of messy auto-generated names
  - **SMART SEGMENTATION**: Complete musical ideas kept together instead of arbitrary splits
  - **HARMONIC ANALYSIS**: Detects musical phrases and structural changes (drops, builds, breakdowns)
  - **INTELLIGENT BOUNDARIES**: Groups segments based on harmonic stability and energy patterns
  - **MUSICAL COMPLETENESS**: Prefers 15, 30, 45, 60-second phrase lengths for complete ideas
- ✅ **MAJOR**: Live mix intelligent analysis and variable length segmentation (August 18, 2025)
  - **LIVE MIX AWARE**: Multi-layered analysis specifically for DJ mixes and live performances
  - **VARIABLE LENGTHS**: Segments range from 4-32 seconds based on actual musical content
  - **HARMONIC DETECTION**: Advanced chord progression and key change detection
  - **ENERGY TRANSITIONS**: Identifies drops, builds, breakdowns, and filter sweeps  
  - **MUSICAL SCORING**: Segments scored for musicality, beat alignment, and natural boundaries
  - **FUNDAMENTAL AWARENESS**: Cuts only happen at musically appropriate moments
- ✅ **ADJUSTED**: Longer sections for user chopping (August 18, 2025)
  - **MAJOR CHANGES ONLY**: Algorithm now only detects huge structural shifts in the music
  - **LONGER SECTIONS**: 16-120 second segments (vs previous 4-32) for substantial musical ideas  
  - **USER CHOPPING**: Provides longer sections that users can manually chop into smaller pieces
  - **LESS AGGRESSIVE**: Much higher thresholds to avoid over-segmentation
  - **COMPLETE IDEAS**: Focus on verse/chorus/drop sections rather than micro-segments
- ✅ **ULTRA-CONSERVATIVE**: Extremely long sections (August 18, 2025)
  - **MASSIVE CHANGES ONLY**: 4-5x higher detection thresholds = only complete track changes
  - **45s-5min SECTIONS**: Much longer segments for complete musical ideas
  - **2-5 SEGMENTS**: Per 10-minute mix instead of 30+ small pieces
  - **CLEANER NAMING**: Simplified pale-strata-{genre}{number}.wav format
- ✅ **FINAL**: Earth-shaking changes only (August 18, 2025)
  - **60s-10min SECTIONS**: Ultra-long segments for complete song sections
  - **6.0x THRESHOLD**: Massive detection threshold = only biggest structural changes
  - **SIMPLIFIED DETECTION**: Only RMS energy analysis with heavy smoothing
  - **TARGET: ~20 SAMPLES**: Instead of 40+ micro-segments per 10-minute mix
- ✅ **CRITICAL**: DAW compatibility and doubled lengths (August 18, 2025)
  - **2-MINUTE MINIMUM**: Doubled minimum segment length from 60s to 120s
  - **DAW-READY EXPORT**: 24-bit PCM, 44.1kHz, proper normalization for Ableton Live compatibility
  - **BEAT ALIGNMENT**: Added 2-measure buffer to prevent cutting off kicks and musical phrases
  - **SMOOTH LOOPING**: Small fades and proper audio processing for seamless beat pad use
  - **QUALITY ASSURANCE**: File size validation and enhanced error handling
- ✅ **GOLDEN SETTINGS**: User's tested configuration (August 18, 2025)
  - **PERFECT SEGMENTATION**: DYNAMICS_SENSITIVITY=0.3, STRUCTURAL_CHANGE_THRESHOLD=0.9
  - **IDEAL DURATIONS**: MIN_SEGMENT_DURATION_SECONDS=60.0, MAX_SEGMENT_DURATION_SECONDS=240.0
  - **USER VALIDATED**: Settings found after extensive pain and suffering, now hardcoded as defaults
- ✅ **MAJOR**: Audio corruption issues completely fixed (August 18, 2025)
  - **INVALID NORMALIZE**: Replaced broken .normalize() with proper PyDub amplitude normalization
  - **TYPE ERRORS**: Fixed float/numpy conversion issues causing audio corruption
  - **24-BIT EXPORT**: Enhanced WAV export with proper PCM encoding for Ableton Live
  - **SAMPLE RATE**: Force integer conversion to prevent format corruption
  - **VALIDATED**: Files now load properly in DAWs without corruption warnings
- ✅ **SICK**: Procedural pack naming system with infinite variations (August 18, 2025)
  - **INFINITE NAMES**: Procedural generation using vibes (neon, quantum, neural) + elements (bass, drive, slice)
  - **MUSICAL DATA**: Includes tempo/key data: "cyber-deep-bass-128bpm-Cmaj"
  - **UNIQUE SEEDS**: Uses file characteristics to ensure consistent but unique names
  - **PATTERN VARIETY**: 6 different naming patterns for maximum variation
  - **EXAMPLES**: "quantum-x-drive-140bpm", "neural-raw-slice-120bpm-Amin", "phantom-collection-128bpm"

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Core Components

### Audio Processing Engine
- **LibROSA Integration**: Uses LibROSA library for comprehensive audio analysis including beat detection, tempo estimation, spectral analysis, and audio segmentation
- **Multi-format Support**: Handles various audio formats (MP3, WAV, FLAC, AIFF, OGG, M4A) with configurable duration limits
- **Intelligent Segmentation**: Automatically categorizes audio segments into drums, bass, melody, and other musical elements based on audio characteristics

### Google Drive Integration
- **OAuth2 Authentication**: Secure authentication flow using Google's OAuth2 with persistent token storage
- **Automated Monitoring**: Continuously monitors specified Google Drive folders for new audio files
- **Bidirectional Sync**: Downloads audio files for processing and uploads completed sample packs back to organized folder structures

### Sample Pack Generation
- **Automatic Organization**: Creates structured sample packs with categorized folders and metadata
- **ZIP Packaging**: Bundles processed samples into downloadable ZIP archives with JSON metadata files
- **Naming Conventions**: Generates consistent, descriptive names for samples and packs based on audio analysis results

### Scheduling System
- **APScheduler Integration**: Configurable scheduling using either interval-based or cron-based triggers
- **Background Processing**: Non-blocking audio processing workflow that can handle multiple files
- **Graceful Shutdown**: Signal handling for clean shutdowns and resource cleanup

### Web Interface
- **Flask Dashboard**: Real-time monitoring dashboard showing bot status, processing statistics, and recent activity
- **Bootstrap UI**: Responsive web interface with status indicators, log viewing, and manual controls
- **AJAX Updates**: Auto-refreshing status updates without page reloads

### Configuration Management
- **Environment-based Config**: Centralized configuration using environment variables and .env files
- **Flexible Parameters**: Configurable audio processing parameters, scheduling options, and Drive folder settings
- **Development/Production Ready**: Separate configurations for different deployment environments

### File Management
- **Temporary File Handling**: Secure temporary file management with automatic cleanup
- **Safe Filename Generation**: Handles special characters and ensures cross-platform filename compatibility
- **Duplicate Detection**: Tracks processed files to avoid reprocessing using JSON-based storage

### Logging System
- **Multi-level Logging**: Comprehensive logging with configurable levels (DEBUG, INFO, WARNING, ERROR)
- **File and Console Output**: Dual logging to both files and console with different formatting
- **Rotating Log Files**: Automatic log rotation to manage disk space

## Design Patterns

### Singleton Pattern
- Logger class implements singleton pattern to ensure consistent logging across all modules

### Factory Pattern
- Flask app creation uses factory pattern for flexible configuration and testing

### Observer Pattern
- Drive monitoring system observes folder changes and triggers processing workflows

### Strategy Pattern
- Audio processing allows different analysis strategies based on audio characteristics

# External Dependencies

## Core Libraries
- **LibROSA**: Primary audio analysis and signal processing library for beat detection, tempo estimation, and spectral analysis
- **SoundFile**: Audio file I/O operations for reading and writing various audio formats
- **PyDub**: Audio manipulation and format conversion utilities
- **NumPy**: Numerical computing foundation for audio signal processing

## Google Services
- **Google Drive API v3**: File monitoring, download, and upload operations
- **Google OAuth2**: Authentication and authorization for Drive access
- **Google Auth Libraries**: Token management and credential handling

## Web Framework
- **Flask**: Web application framework for the monitoring dashboard
- **Bootstrap 5**: Frontend UI framework for responsive design
- **Font Awesome**: Icon library for dashboard interface

## Scheduling and Background Tasks
- **APScheduler**: Advanced Python Scheduler for automated processing workflows
- **Threading**: Background task execution for non-blocking operations

## Data Storage
- **JSON Files**: Simple file-based storage for processed file tracking and metadata
- **Temporary File System**: Secure temporary storage for audio processing workflows

## Development and Production
- **Python-dotenv**: Environment variable management for configuration
- **Pathlib**: Modern path handling for cross-platform file operations
- **Signal Handling**: Graceful shutdown mechanisms for production deployment