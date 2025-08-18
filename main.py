#!/usr/bin/env python3
"""
Google Drive Audio Processing Bot
Monitors Google Drive for new audio files, processes them with LibROSA for beat detection,
and uploads organized sample packs back to Drive.
"""

import os
import sys
import signal
from datetime import datetime
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

from config import Config
from drive_monitor import DriveMonitor
from audio_processor import AudioProcessor
from sample_pack_creator import SamplePackCreator
from utils.logger import Logger
from utils.file_manager import FileManager

class AudioProcessingBot:
    def __init__(self):
        """Initialize the audio processing bot"""
        self.config = Config()
        self.logger = Logger().get_logger(__name__)
        self.file_manager = FileManager()
        self.drive_monitor = DriveMonitor()
        self.audio_processor = AudioProcessor()
        self.sample_pack_creator = SamplePackCreator()
        self.scheduler = BlockingScheduler()
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        self.logger.info("Audio Processing Bot initialized")
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        self.logger.info(f"Received signal {signum}, shutting down...")
        self.scheduler.shutdown()
        sys.exit(0)
    
    def process_audio_files(self):
        """Main processing workflow"""
        try:
            self.logger.info("=== Starting audio processing workflow ===")
            
            # Step 1: Check for new audio files in Google Drive
            self.logger.info("Checking Google Drive for new audio files...")
            new_files = self.drive_monitor.check_for_new_files()
            
            if not new_files:
                self.logger.info("No new audio files found")
                return
            
            self.logger.info(f"Found {len(new_files)} new audio files to process")
            
            # Step 2: Process each new audio file
            for file_info in new_files:
                try:
                    self.logger.info(f"Processing file: {file_info['name']}")
                    self._process_single_file(file_info)
                except Exception as e:
                    self.logger.error(f"Error processing file {file_info['name']}: {str(e)}")
                    continue
            
            # Step 3: Cleanup temporary files
            self.file_manager.cleanup_temp_files()
            
            self.logger.info("=== Audio processing workflow completed ===")
            
        except Exception as e:
            self.logger.error(f"Error in main processing workflow: {str(e)}")
            raise
    
    def _process_single_file(self, file_info):
        """Process a single audio file through the complete pipeline"""
        file_id = file_info['id']
        file_name = file_info['name']
        
        try:
            # Step 1: Download the audio file
            self.logger.info(f"Downloading {file_name}...")
            local_path = self.drive_monitor.download_audio_file(file_id, file_name)
            
            if not local_path:
                self.logger.error(f"Failed to download {file_name}")
                return False
            
            # Step 2: Process audio with LibROSA (beat detection, segmentation)
            self.logger.info(f"Analyzing audio: {file_name}")
            audio_analysis = self.audio_processor.analyze_audio(local_path)
            
            if not audio_analysis:
                self.logger.error(f"Failed to analyze audio: {file_name}")
                return False
            
            # Step 3: Create individual beat segments
            self.logger.info(f"Segmenting audio into beats: {file_name}")
            segments = self.audio_processor.segment_audio(local_path, audio_analysis)
            
            if not segments:
                self.logger.error(f"Failed to segment audio: {file_name}")
                return False
            
            # Step 4: Create sample pack with metadata
            self.logger.info(f"Creating sample pack for: {file_name}")
            sample_pack = self.sample_pack_creator.create_sample_pack(
                segments, audio_analysis, file_name
            )
            
            if not sample_pack:
                self.logger.error(f"Failed to create sample pack for: {file_name}")
                return False
            
            # Step 5: Upload sample pack to Drive packs/ folder
            self.logger.info(f"Uploading sample pack: {sample_pack['name']}")
            upload_success = self.drive_monitor.upload_sample_pack(sample_pack)
            
            if upload_success:
                # Mark file as processed
                self.drive_monitor.mark_file_as_processed(file_id, file_name)
                self.logger.info(f"Successfully processed and uploaded: {file_name}")
                
                # Send notification if configured
                if self.config.ENABLE_NOTIFICATIONS:
                    self._send_notification(f"Sample pack created: {sample_pack['name']}")
            else:
                self.logger.error(f"Failed to upload sample pack for: {file_name}")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error processing {file_name}: {str(e)}")
            return False
    
    def _send_notification(self, message):
        """Send notification about processing completion"""
        try:
            # This could be extended to send email, Slack, etc.
            self.logger.info(f"NOTIFICATION: {message}")
        except Exception as e:
            self.logger.error(f"Failed to send notification: {str(e)}")
    
    def run_once(self):
        """Run the processing workflow once"""
        self.logger.info("Running audio processing workflow once...")
        self.process_audio_files()
    
    def start_scheduler(self):
        """Start the scheduled monitoring"""
        try:
            # Add scheduled job based on configuration
            if self.config.SCHEDULE_TYPE == 'interval':
                # Run every N hours
                self.scheduler.add_job(
                    func=self.process_audio_files,
                    trigger=IntervalTrigger(hours=self.config.SCHEDULE_INTERVAL_HOURS),
                    id='audio_processing_job',
                    name='Audio Processing Job',
                    replace_existing=True,
                    max_instances=1
                )
                self.logger.info(f"Scheduled to run every {self.config.SCHEDULE_INTERVAL_HOURS} hours")
                
            elif self.config.SCHEDULE_TYPE == 'cron':
                # Run daily at specified time (default: 09:00)
                self.scheduler.add_job(
                    func=self.process_audio_files,
                    trigger=CronTrigger(
                        hour=self.config.SCHEDULE_HOUR,
                        minute=self.config.SCHEDULE_MINUTE
                    ),
                    id='audio_processing_job',
                    name='Audio Processing Job',
                    replace_existing=True,
                    max_instances=1
                )
                self.logger.info(f"Scheduled to run daily at {self.config.SCHEDULE_HOUR:02d}:{self.config.SCHEDULE_MINUTE:02d}")
            
            # Run once immediately if configured
            if self.config.RUN_ON_STARTUP:
                self.logger.info("🚀 Running initial processing on startup...")
                self.process_audio_files()
            
            self.logger.info("Starting scheduler... Press Ctrl+C to stop")
            self.scheduler.start()
            
        except KeyboardInterrupt:
            self.logger.info("Scheduler stopped by user")
        except Exception as e:
            self.logger.error(f"Error starting scheduler: {str(e)}")
            raise
    
    def get_status(self):
        """Get current bot status for web interface"""
        try:
            processed_files = self.drive_monitor.get_processed_files_count()
            last_run = self.drive_monitor.get_last_run_time()
            
            status = {
                'running': self.scheduler.running if hasattr(self.scheduler, 'running') else False,
                'processed_files_count': processed_files,
                'last_run': last_run.isoformat() if last_run else None,
                'next_run': None,
                'schedule_type': self.config.SCHEDULE_TYPE,
                'schedule_info': {
                    'interval_hours': self.config.SCHEDULE_INTERVAL_HOURS,
                    'daily_hour': self.config.SCHEDULE_HOUR,
                    'daily_minute': self.config.SCHEDULE_MINUTE
                }
            }
            
            # Get next scheduled run time
            if hasattr(self.scheduler, 'get_jobs'):
                jobs = self.scheduler.get_jobs()
                if jobs:
                    next_run = jobs[0].next_run_time
                    status['next_run'] = next_run.isoformat() if next_run else None
            
            return status
            
        except Exception as e:
            self.logger.error(f"Error getting status: {str(e)}")
            return {'error': str(e)}

def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Google Drive Audio Processing Bot')
    parser.add_argument('--run-once', action='store_true', 
                       help='Run the processing workflow once and exit')
    parser.add_argument('--web-interface', action='store_true',
                       help='Start web interface instead of scheduler')
    parser.add_argument('--config-check', action='store_true',
                       help='Check configuration and exit')
    
    args = parser.parse_args()
    
    # Initialize bot
    bot = AudioProcessingBot()
    
    if args.config_check:
        print("Configuration check:")
        config = Config()
        print(f"✓ Google Drive credentials configured: {config.has_google_credentials()}")
        print(f"✓ Audio processing enabled: {config.ENABLE_AUDIO_PROCESSING}")
        print(f"✓ Schedule type: {config.SCHEDULE_TYPE}")
        print(f"✓ Temp directory: {config.TEMP_DIR}")
        print(f"✓ Log level: {config.LOG_LEVEL}")
        return
    
    if args.web_interface:
        # Start web interface
        from web_interface import create_app
        app = create_app(bot)
        print("Starting web interface on http://0.0.0.0:5000")
        app.run(host='0.0.0.0', port=5000, debug=False)
        return
    
    if args.run_once:
        # Run once and exit
        bot.run_once()
        return
    
    # Start scheduled monitoring (default)
    bot.start_scheduler()

if __name__ == "__main__":
    main()
