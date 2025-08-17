"""
Logging configuration and utilities
"""
import logging
import logging.handlers
import sys
from pathlib import Path
from datetime import datetime

from config import Config

class Logger:
    """Centralized logging configuration"""
    
    _instance = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if not self._initialized:
            self.config = Config()
            self._setup_logging()
            self._initialized = True
    
    def _setup_logging(self):
        """Configure logging with file and console handlers"""
        
        # Create logs directory if it doesn't exist
        self.config.LOGS_DIR.mkdir(exist_ok=True)
        
        # Create root logger
        self.root_logger = logging.getLogger('audio_bot')
        self.root_logger.setLevel(getattr(logging, self.config.LOG_LEVEL))
        
        # Remove existing handlers to avoid duplicates
        for handler in self.root_logger.handlers[:]:
            self.root_logger.removeHandler(handler)
        
        # Create formatters
        detailed_formatter = logging.Formatter(
            fmt='%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        console_formatter = logging.Formatter(
            fmt='%(asctime)s - %(levelname)s - %(message)s',
            datefmt='%H:%M:%S'
        )
        
        # File handler with rotation
        file_handler = logging.handlers.RotatingFileHandler(
            filename=self.config.LOG_FILE,
            maxBytes=self.config.LOG_MAX_BYTES,
            backupCount=self.config.LOG_BACKUP_COUNT,
            encoding='utf-8'
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(detailed_formatter)
        
        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(getattr(logging, self.config.LOG_LEVEL))
        console_handler.setFormatter(console_formatter)
        
        # Add handlers to root logger
        self.root_logger.addHandler(file_handler)
        self.root_logger.addHandler(console_handler)
        
        # Create error log handler for errors and above
        error_file_handler = logging.handlers.RotatingFileHandler(
            filename=self.config.LOGS_DIR / 'errors.log',
            maxBytes=self.config.LOG_MAX_BYTES,
            backupCount=self.config.LOG_BACKUP_COUNT,
            encoding='utf-8'
        )
        error_file_handler.setLevel(logging.ERROR)
        error_file_handler.setFormatter(detailed_formatter)
        self.root_logger.addHandler(error_file_handler)
        
        # Log startup
        self.root_logger.info("=" * 60)
        self.root_logger.info(f"Audio Processing Bot Starting - {datetime.now().isoformat()}")
        self.root_logger.info(f"Log Level: {self.config.LOG_LEVEL}")
        self.root_logger.info(f"Log File: {self.config.LOG_FILE}")
        self.root_logger.info("=" * 60)
    
    def get_logger(self, name: str) -> logging.Logger:
        """Get a logger instance for a specific module"""
        return logging.getLogger(f'audio_bot.{name}')
    
    def set_level(self, level: str):
        """Dynamically change log level"""
        try:
            log_level = getattr(logging, level.upper())
            self.root_logger.setLevel(log_level)
            
            # Update console handler level
            for handler in self.root_logger.handlers:
                if isinstance(handler, logging.StreamHandler) and handler.stream == sys.stdout:
                    handler.setLevel(log_level)
            
            self.root_logger.info(f"Log level changed to: {level.upper()}")
        except AttributeError:
            self.root_logger.error(f"Invalid log level: {level}")
    
    def log_system_info(self):
        """Log system and configuration information"""
        import platform
        import psutil
        
        logger = self.get_logger('system')
        
        logger.info("=== SYSTEM INFORMATION ===")
        logger.info(f"Platform: {platform.system()} {platform.release()}")
        logger.info(f"Python: {platform.python_version()}")
        logger.info(f"CPU Count: {psutil.cpu_count()}")
        logger.info(f"Memory: {psutil.virtual_memory().total / (1024**3):.1f} GB")
        logger.info(f"Disk Free: {psutil.disk_usage('/').free / (1024**3):.1f} GB")
        
        logger.info("=== CONFIGURATION ===")
        logger.info(f"Schedule Type: {self.config.SCHEDULE_TYPE}")
        logger.info(f"Drive Folder ID: {self.config.DRIVE_FOLDER_ID}")
        logger.info(f"Temp Directory: {self.config.TEMP_DIR}")
        logger.info(f"Audio Processing: {self.config.ENABLE_AUDIO_PROCESSING}")
        logger.info(f"Supported Formats: {', '.join(self.config.SUPPORTED_AUDIO_FORMATS)}")
        logger.info("=" * 30)
    
    def log_performance_metrics(self, operation: str, duration: float, files_processed: int = 0):
        """Log performance metrics"""
        logger = self.get_logger('performance')
        
        if files_processed > 0:
            avg_time = duration / files_processed
            logger.info(f"PERFORMANCE - {operation}: {duration:.2f}s total, "
                       f"{files_processed} files, {avg_time:.2f}s/file")
        else:
            logger.info(f"PERFORMANCE - {operation}: {duration:.2f}s")
    
    def log_error_with_context(self, error: Exception, context: dict):
        """Log error with additional context information"""
        logger = self.get_logger('error')
        
        logger.error(f"ERROR: {type(error).__name__}: {str(error)}")
        logger.error("Context:")
        for key, value in context.items():
            logger.error(f"  {key}: {value}")
        
        # Log stack trace in debug mode
        if self.root_logger.isEnabledFor(logging.DEBUG):
            logger.exception("Stack trace:")
    
    def create_operation_logger(self, operation_name: str) -> 'OperationLogger':
        """Create a logger for tracking a specific operation"""
        return OperationLogger(self.get_logger(operation_name))

class OperationLogger:
    """Context manager for logging operations with timing"""
    
    def __init__(self, logger: logging.Logger):
        self.logger = logger
        self.start_time = None
        self.operation_name = None
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.start_time and self.operation_name:
            duration = datetime.now().timestamp() - self.start_time
            
            if exc_type:
                self.logger.error(f"OPERATION FAILED - {self.operation_name}: {duration:.2f}s")
                self.logger.error(f"Error: {exc_type.__name__}: {str(exc_val)}")
            else:
                self.logger.info(f"OPERATION COMPLETE - {self.operation_name}: {duration:.2f}s")
    
    def start(self, operation_name: str):
        """Start timing an operation"""
        self.operation_name = operation_name
        self.start_time = datetime.now().timestamp()
        self.logger.info(f"OPERATION START - {operation_name}")
    
    def update(self, message: str):
        """Log an update during the operation"""
        if self.operation_name and self.start_time:
            elapsed = datetime.now().timestamp() - self.start_time
            self.logger.info(f"OPERATION UPDATE - {self.operation_name} ({elapsed:.1f}s): {message}")
    
    def checkpoint(self, checkpoint_name: str):
        """Log a checkpoint during the operation"""
        if self.operation_name and self.start_time:
            elapsed = datetime.now().timestamp() - self.start_time
            self.logger.info(f"CHECKPOINT - {self.operation_name}.{checkpoint_name}: {elapsed:.2f}s")
