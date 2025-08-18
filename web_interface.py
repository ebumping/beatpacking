"""
Web interface for the Audio Processing Bot
"""
import os
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, Optional

from flask import Flask, render_template, jsonify, request, redirect, url_for, flash
from werkzeug.utils import secure_filename

from config import Config
from utils.logger import Logger

def create_app(bot_instance=None):
    """Create and configure Flask app"""
    app = Flask(__name__)
    app.secret_key = os.getenv('FLASK_SECRET_KEY', 'dev-secret-key-change-in-production')
    
    config = Config()
    logger = Logger().get_logger('web_interface')
    
    # Store bot instance for access in routes
    app.bot = bot_instance
    
    @app.route('/')
    def index():
        """Main dashboard page"""
        try:
            # Get bot status if available
            status = {}
            if app.bot:
                status = app.bot.get_status()
            
            # Get recent log entries
            recent_logs = get_recent_logs(config.LOG_FILE, lines=50)
            
            # Get processed files count
            processed_count = get_processed_files_count(config.PROCESSED_FILES_DB)
            
            return render_template('index.html', 
                                 status=status, 
                                 recent_logs=recent_logs,
                                 processed_count=processed_count,
                                 config=config)
        except Exception as e:
            logger.error(f"Error loading dashboard: {str(e)}")
            return render_template('index.html', 
                                 error=f"Error loading dashboard: {str(e)}",
                                 config=config)
    
    @app.route('/favicon.ico')
    def favicon():
        """Serve favicon or return 204 No Content"""
        return '', 204

    @app.route('/sharing-guide')
    def sharing_guide():
        """Display the sharing setup guide"""
        try:
            with open('SHARING_SETUP.md', 'r') as f:
                content = f.read()
            return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Google Drive Sharing Guide</title>
            <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
            <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
        </head>
        <body>
            <div class="container mt-4">
                <div class="row">
                    <div class="col-12">
                        <a href="/" class="btn btn-secondary mb-3"><i class="fas fa-arrow-left me-1"></i> Back to Dashboard</a>
                        <div class="card">
                            <div class="card-body">
                                <pre style="white-space: pre-wrap; font-family: -apple-system, BlinkMacSystemFont, sans-serif; line-height: 1.5;">{content}</pre>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </body>
        </html>
            """
        except Exception as e:
            return f"Error loading sharing guide: {str(e)}", 500
    
    @app.route('/api/status')
    def api_status():
        """API endpoint for bot status"""
        try:
            if app.bot:
                status = app.bot.get_status()
                return jsonify(status)
            else:
                return jsonify({'error': 'Bot not initialized', 'running': False})
        except Exception as e:
            logger.error(f"Error getting status: {str(e)}")
            return jsonify({'error': str(e), 'running': False})
    
    @app.route('/api/trigger', methods=['POST'])
    def api_trigger():
        """Manually trigger audio processing"""
        try:
            if not app.bot:
                return jsonify({'success': False, 'error': 'Bot not initialized'})
            
            # Run processing in background (simplified for web interface)
            app.bot.run_once()
            
            return jsonify({
                'success': True, 
                'message': 'Processing triggered successfully',
                'timestamp': datetime.now().isoformat()
            })
        except Exception as e:
            logger.error(f"Error triggering processing: {str(e)}")
            return jsonify({'success': False, 'error': str(e)})
    
    @app.route('/api/logs')
    def api_logs():
        """Get recent log entries"""
        try:
            lines = request.args.get('lines', 100, type=int)
            level = request.args.get('level', 'all')
            
            logs = get_recent_logs(config.LOG_FILE, lines=lines, level_filter=level)
            
            # Ensure logs are properly formatted as strings
            formatted_logs = []
            for log_entry in logs:
                if isinstance(log_entry, dict):
                    formatted_logs.append({
                        'timestamp': str(log_entry.get('timestamp', '')),
                        'logger': str(log_entry.get('logger', '')),
                        'level': str(log_entry.get('level', 'INFO')),
                        'message': str(log_entry.get('message', ''))
                    })
                else:
                    # Convert non-dict entries to string
                    formatted_logs.append({
                        'timestamp': datetime.now().isoformat(),
                        'logger': 'system',
                        'level': 'INFO',
                        'message': str(log_entry)
                    })
            
            return jsonify({
                'logs': formatted_logs,
                'total': len(formatted_logs),
                'timestamp': datetime.now().isoformat()
            })
        except Exception as e:
            logger.error(f"Error getting logs: {str(e)}")
            return jsonify({
                'error': str(e), 
                'logs': [{
                    'timestamp': datetime.now().isoformat(),
                    'logger': 'web_interface',
                    'level': 'ERROR',
                    'message': f'Failed to load logs: {str(e)}'
                }],
                'total': 1
            })
    
    @app.route('/api/processed-files')
    def api_processed_files():
        """Get processed files information"""
        try:
            processed_files = load_processed_files(config.PROCESSED_FILES_DB)
            
            # Handle empty or invalid data gracefully
            if not isinstance(processed_files, dict):
                processed_files = {}
            
            # Format for display
            files_list = []
            for file_id, file_info in processed_files.items():
                if isinstance(file_info, dict):
                    files_list.append({
                        'id': str(file_id),
                        'name': str(file_info.get('name', 'Unknown')),
                        'processed_at': str(file_info.get('processed_at', '')),
                        'status': str(file_info.get('status', 'unknown')),
                        'pack_count': file_info.get('pack_count', 0)
                    })
            
            # Sort by processing date (most recent first)
            files_list.sort(key=lambda x: x.get('processed_at', ''), reverse=True)
            
            return jsonify({
                'files': files_list,
                'total': len(files_list),
                'timestamp': datetime.now().isoformat()
            })
        except Exception as e:
            logger.error(f"Error getting processed files: {str(e)}")
            return jsonify({'error': str(e), 'files': [], 'total': 0})
    
    @app.route('/api/clear-processed-files', methods=['POST'])
    def api_clear_processed_files():
        """Clear all processed files to allow reprocessing"""
        try:
            # Clear the processed files database
            with open(config.PROCESSED_FILES_DB, 'w') as f:
                json.dump({}, f, indent=2)
            
            logger.info("Processed files database cleared via API")
            
            return jsonify({
                'success': True, 
                'message': 'All processed files cleared successfully',
                'timestamp': datetime.now().isoformat()
            })
        except Exception as e:
            logger.error(f"Error clearing processed files: {str(e)}")
            return jsonify({'success': False, 'error': str(e)}, 500)
    
    @app.route('/api/config', methods=['GET', 'POST'])
    def api_config():
        """Get or update configuration"""
        try:
            if request.method == 'GET':
                # Return safe configuration (no sensitive data)
                safe_config = {
                    'schedule_type': config.SCHEDULE_TYPE,
                    'schedule_interval_hours': config.SCHEDULE_INTERVAL_HOURS,
                    'schedule_hour': config.SCHEDULE_HOUR,
                    'schedule_minute': config.SCHEDULE_MINUTE,
                    'run_on_startup': config.RUN_ON_STARTUP,
                    'enable_audio_processing': config.ENABLE_AUDIO_PROCESSING,
                    'min_audio_duration': config.MIN_AUDIO_DURATION_SECONDS,
                    'max_audio_duration': config.MAX_AUDIO_DURATION_SECONDS,
                    'pack_format': config.PACK_FORMAT,
                    'sample_format': config.SAMPLE_FORMAT,
                    'enable_key_detection': config.ENABLE_KEY_DETECTION,
                    'cleanup_temp_files': config.CLEANUP_TEMP_FILES,
                    'log_level': config.LOG_LEVEL
                }
                return jsonify(safe_config)
            
            elif request.method == 'POST':
                # Update configuration (simplified - in production, this would need proper validation)
                return jsonify({'success': False, 'error': 'Configuration updates not implemented in this demo'})
                
        except Exception as e:
            logger.error(f"Error handling config request: {str(e)}")
            return jsonify({'error': str(e)})
    
    @app.route('/api/scan-files', methods=['POST'])
    def api_scan_files():
        """Manually trigger file discovery scan"""
        try:
            if not app.bot:
                return jsonify({'error': 'Bot instance not available'}), 500
            
            # Trigger file discovery
            logger.info("Manual file scan triggered via API")
            app.bot.process_audio_files()
            
            return jsonify({'success': True, 'message': 'File scan initiated'})
            
        except Exception as e:
            logger.error(f"Error during manual file scan: {str(e)}")
            return jsonify({'error': str(e)}), 500
    
    @app.route('/api/system-info')
    def api_system_info():
        """Get system information"""
        try:
            import platform
            import psutil
            
            # Get disk usage for temp directory
            temp_dir_usage = psutil.disk_usage(str(config.TEMP_DIR))
            
            system_info = {
                'platform': {
                    'system': platform.system(),
                    'release': platform.release(),
                    'python_version': platform.python_version()
                },
                'resources': {
                    'cpu_count': psutil.cpu_count(),
                    'memory_total_gb': psutil.virtual_memory().total / (1024**3),
                    'memory_available_gb': psutil.virtual_memory().available / (1024**3),
                    'memory_percent': psutil.virtual_memory().percent
                },
                'storage': {
                    'temp_dir': str(config.TEMP_DIR),
                    'temp_total_gb': temp_dir_usage.total / (1024**3),
                    'temp_free_gb': temp_dir_usage.free / (1024**3),
                    'temp_used_percent': (temp_dir_usage.used / temp_dir_usage.total) * 100
                },
                'configuration': {
                    'google_credentials_configured': config.has_google_credentials(),
                    'supported_formats': config.SUPPORTED_AUDIO_FORMATS,
                    'temp_directory': str(config.TEMP_DIR),
                    'logs_directory': str(config.LOGS_DIR)
                }
            }
            
            return jsonify(system_info)
            
        except Exception as e:
            logger.error(f"Error getting system info: {str(e)}")
            return jsonify({'error': str(e)})
    
    @app.route('/logs')
    def logs_page():
        """Dedicated logs viewing page"""
        return render_template('logs.html', config=config)
    
    @app.route('/files')
    def files_page():
        """Processed files viewing page"""
        return render_template('files.html', config=config)
    
    @app.route('/config')
    def config_page():
        """Configuration page"""
        return render_template('config.html', config=config)
    
    @app.errorhandler(404)
    def not_found(error):
        return render_template('error.html', 
                             error_code=404, 
                             error_message="Page not found"), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        logger.error(f"Internal server error: {str(error)}")
        return render_template('error.html', 
                             error_code=500, 
                             error_message="Internal server error"), 500
    
    return app

def get_recent_logs(log_file: str, lines: int = 100, level_filter: str = 'all') -> list:
    """Read recent log entries from log file"""
    try:
        if not os.path.exists(log_file):
            return []
        
        with open(log_file, 'r', encoding='utf-8') as f:
            all_lines = f.readlines()
        
        # Get last N lines
        recent_lines = all_lines[-lines:]
        
        # Parse log entries
        log_entries = []
        for line in recent_lines:
            line = line.strip()
            if not line:
                continue
            
            try:
                # Parse log format: timestamp - name - level - message
                parts = line.split(' - ', 3)
                if len(parts) >= 4:
                    entry = {
                        'timestamp': parts[0],
                        'logger': parts[1],
                        'level': parts[2],
                        'message': parts[3]
                    }
                    
                    # Filter by level if specified
                    if level_filter == 'all' or entry['level'].upper() == level_filter.upper():
                        log_entries.append(entry)
                else:
                    # Fallback for unparseable lines
                    log_entries.append({
                        'timestamp': '',
                        'logger': '',
                        'level': 'INFO',
                        'message': line
                    })
            except:
                # Handle any parsing errors
                continue
        
        return log_entries
        
    except Exception as e:
        return [{'timestamp': datetime.now().isoformat(), 
                'logger': 'web_interface', 
                'level': 'ERROR', 
                'message': f'Error reading logs: {str(e)}'}]

def load_processed_files(db_path: str) -> Dict[str, Any]:
    """Load processed files database"""
    try:
        if os.path.exists(db_path):
            with open(db_path, 'r') as f:
                return json.load(f)
        return {}
    except Exception as e:
        return {}

def get_processed_files_count(db_path: str) -> int:
    """Get count of processed files"""
    try:
        processed_files = load_processed_files(db_path)
        return len(processed_files)
    except:
        return 0

if __name__ == '__main__':
    # Run web interface standalone for testing
    app = create_app()
    app.run(host='0.0.0.0', port=5000, debug=True)
