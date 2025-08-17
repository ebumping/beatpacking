"""
File management utilities
"""
import os
import shutil
import tempfile
import hashlib
import mimetypes
from pathlib import Path
from typing import List, Optional, Dict, Any
import re
from datetime import datetime, timedelta

from config import Config
from utils.logger import Logger

class FileManager:
    """Utilities for file operations and management"""
    
    def __init__(self):
        self.config = Config()
        self.logger = Logger().get_logger(__name__)
        
        # Ensure temp directory exists
        self.config.TEMP_DIR.mkdir(exist_ok=True)
    
    def create_safe_filename(self, filename: str, max_length: int = 100) -> str:
        """Create a safe filename by removing/replacing invalid characters"""
        try:
            # Remove or replace problematic characters
            safe_name = re.sub(r'[<>:"/\\|?*]', '_', filename)
            safe_name = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', safe_name)  # Remove control characters
            safe_name = re.sub(r'\s+', '_', safe_name)  # Replace spaces with underscores
            safe_name = re.sub(r'_+', '_', safe_name)  # Collapse multiple underscores
            safe_name = safe_name.strip('._')  # Remove leading/trailing dots and underscores
            
            # Ensure filename isn't too long
            if len(safe_name) > max_length:
                name_part, ext = os.path.splitext(safe_name)
                max_name_length = max_length - len(ext)
                safe_name = name_part[:max_name_length] + ext
            
            # Ensure filename isn't empty
            if not safe_name or safe_name in ['.', '..']:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                safe_name = f"file_{timestamp}"
            
            return safe_name
            
        except Exception as e:
            self.logger.error(f"Error creating safe filename from '{filename}': {str(e)}")
            # Fallback to timestamp-based name
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            return f"file_{timestamp}"
    
    def get_file_hash(self, file_path: str, hash_type: str = 'md5') -> Optional[str]:
        """Calculate file hash for duplicate detection"""
        try:
            hash_func = hashlib.new(hash_type)
            
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hash_func.update(chunk)
            
            return hash_func.hexdigest()
            
        except Exception as e:
            self.logger.error(f"Error calculating {hash_type} hash for {file_path}: {str(e)}")
            return None
    
    def get_file_info(self, file_path: str) -> Dict[str, Any]:
        """Get comprehensive file information"""
        try:
            path_obj = Path(file_path)
            
            if not path_obj.exists():
                return {'error': 'File not found'}
            
            stat = path_obj.stat()
            
            info = {
                'path': str(path_obj.absolute()),
                'name': path_obj.name,
                'stem': path_obj.stem,
                'suffix': path_obj.suffix,
                'size': stat.st_size,
                'size_mb': stat.st_size / (1024 * 1024),
                'created': datetime.fromtimestamp(stat.st_ctime).isoformat(),
                'modified': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                'mime_type': mimetypes.guess_type(str(path_obj))[0],
                'is_audio': self.is_audio_file(str(path_obj)),
                'hash_md5': self.get_file_hash(file_path, 'md5')
            }
            
            return info
            
        except Exception as e:
            self.logger.error(f"Error getting file info for {file_path}: {str(e)}")
            return {'error': str(e)}
    
    def is_audio_file(self, file_path: str) -> bool:
        """Check if file is a supported audio format"""
        try:
            suffix = Path(file_path).suffix.lower().lstrip('.')
            return suffix in self.config.SUPPORTED_AUDIO_FORMATS
        except:
            return False
    
    def cleanup_temp_files(self, max_age_hours: int = 24) -> int:
        """Clean up temporary files older than specified age"""
        try:
            if not self.config.CLEANUP_TEMP_FILES:
                self.logger.debug("Temp file cleanup disabled in config")
                return 0
            
            cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
            deleted_count = 0
            total_size_deleted = 0
            
            for file_path in self.config.TEMP_DIR.rglob('*'):
                if file_path.is_file():
                    try:
                        file_modified = datetime.fromtimestamp(file_path.stat().st_mtime)
                        
                        if file_modified < cutoff_time:
                            file_size = file_path.stat().st_size
                            file_path.unlink()
                            deleted_count += 1
                            total_size_deleted += file_size
                            self.logger.debug(f"Deleted temp file: {file_path.name}")
                    except Exception as e:
                        self.logger.warning(f"Could not delete temp file {file_path}: {str(e)}")
            
            # Clean up empty directories
            for dir_path in self.config.TEMP_DIR.rglob('*'):
                if dir_path.is_dir() and not any(dir_path.iterdir()):
                    try:
                        dir_path.rmdir()
                        self.logger.debug(f"Deleted empty temp directory: {dir_path.name}")
                    except Exception as e:
                        self.logger.debug(f"Could not delete empty directory {dir_path}: {str(e)}")
            
            if deleted_count > 0:
                size_mb = total_size_deleted / (1024 * 1024)
                self.logger.info(f"Cleaned up {deleted_count} temp files ({size_mb:.1f} MB)")
            
            return deleted_count
            
        except Exception as e:
            self.logger.error(f"Error during temp file cleanup: {str(e)}")
            return 0
    
    def create_backup(self, source_path: str, backup_dir: Optional[str] = None) -> Optional[str]:
        """Create a backup of a file"""
        try:
            source = Path(source_path)
            
            if not source.exists():
                self.logger.error(f"Source file not found: {source_path}")
                return None
            
            # Determine backup directory
            if backup_dir:
                backup_path = Path(backup_dir)
            else:
                backup_path = self.config.TEMP_DIR / "backups"
            
            backup_path.mkdir(parents=True, exist_ok=True)
            
            # Create backup filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_filename = f"{source.stem}_{timestamp}{source.suffix}"
            backup_file = backup_path / backup_filename
            
            # Copy file
            shutil.copy2(source, backup_file)
            
            self.logger.info(f"Created backup: {backup_file}")
            return str(backup_file)
            
        except Exception as e:
            self.logger.error(f"Error creating backup of {source_path}: {str(e)}")
            return None
    
    def move_file_safely(self, source_path: str, destination_path: str, create_backup: bool = True) -> bool:
        """Move file with optional backup and error handling"""
        try:
            source = Path(source_path)
            destination = Path(destination_path)
            
            if not source.exists():
                self.logger.error(f"Source file not found: {source_path}")
                return False
            
            # Create destination directory if needed
            destination.parent.mkdir(parents=True, exist_ok=True)
            
            # Create backup if destination exists
            if destination.exists() and create_backup:
                backup_path = self.create_backup(str(destination))
                if backup_path:
                    self.logger.info(f"Created backup before overwrite: {backup_path}")
            
            # Move file
            shutil.move(str(source), str(destination))
            
            self.logger.info(f"Moved file: {source_path} -> {destination_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error moving file {source_path} to {destination_path}: {str(e)}")
            return False
    
    def ensure_directory_exists(self, directory_path: str) -> bool:
        """Ensure directory exists, create if needed"""
        try:
            Path(directory_path).mkdir(parents=True, exist_ok=True)
            return True
        except Exception as e:
            self.logger.error(f"Error creating directory {directory_path}: {str(e)}")
            return False
    
    def get_directory_size(self, directory_path: str) -> Dict[str, Any]:
        """Get directory size and file count"""
        try:
            total_size = 0
            file_count = 0
            
            for file_path in Path(directory_path).rglob('*'):
                if file_path.is_file():
                    total_size += file_path.stat().st_size
                    file_count += 1
            
            return {
                'total_size_bytes': total_size,
                'total_size_mb': total_size / (1024 * 1024),
                'file_count': file_count
            }
            
        except Exception as e:
            self.logger.error(f"Error getting directory size for {directory_path}: {str(e)}")
            return {'error': str(e)}
    
    def find_duplicate_files(self, directory_path: str) -> Dict[str, List[str]]:
        """Find duplicate files based on hash"""
        try:
            hash_map = {}
            
            for file_path in Path(directory_path).rglob('*'):
                if file_path.is_file():
                    file_hash = self.get_file_hash(str(file_path))
                    
                    if file_hash:
                        if file_hash not in hash_map:
                            hash_map[file_hash] = []
                        hash_map[file_hash].append(str(file_path))
            
            # Return only hashes with multiple files (duplicates)
            duplicates = {k: v for k, v in hash_map.items() if len(v) > 1}
            
            if duplicates:
                total_duplicates = sum(len(files) - 1 for files in duplicates.values())
                self.logger.info(f"Found {total_duplicates} duplicate files in {len(duplicates)} groups")
            
            return duplicates
            
        except Exception as e:
            self.logger.error(f"Error finding duplicates in {directory_path}: {str(e)}")
            return {}
    
    def create_temp_directory(self, prefix: str = "audio_bot_") -> Optional[str]:
        """Create a temporary directory"""
        try:
            temp_dir = tempfile.mkdtemp(prefix=prefix, dir=self.config.TEMP_DIR)
            self.logger.debug(f"Created temp directory: {temp_dir}")
            return temp_dir
        except Exception as e:
            self.logger.error(f"Error creating temp directory: {str(e)}")
            return None
    
    def get_available_space(self, path: str = None) -> Dict[str, Any]:
        """Get available disk space for given path"""
        try:
            if path is None:
                path = str(self.config.TEMP_DIR)
            
            stat = shutil.disk_usage(path)
            
            return {
                'total_bytes': stat.total,
                'used_bytes': stat.used,
                'free_bytes': stat.free,
                'total_gb': stat.total / (1024**3),
                'used_gb': stat.used / (1024**3),
                'free_gb': stat.free / (1024**3),
                'usage_percent': (stat.used / stat.total) * 100
            }
            
        except Exception as e:
            self.logger.error(f"Error getting disk space for {path}: {str(e)}")
            return {'error': str(e)}
    
    def validate_file_path(self, file_path: str) -> Dict[str, Any]:
        """Validate file path and return status"""
        try:
            path_obj = Path(file_path)
            
            validation = {
                'path': str(path_obj.absolute()),
                'exists': path_obj.exists(),
                'is_file': path_obj.is_file() if path_obj.exists() else False,
                'is_directory': path_obj.is_dir() if path_obj.exists() else False,
                'readable': os.access(path_obj, os.R_OK) if path_obj.exists() else False,
                'writable': os.access(path_obj, os.W_OK) if path_obj.exists() else False,
                'parent_exists': path_obj.parent.exists(),
                'parent_writable': os.access(path_obj.parent, os.W_OK) if path_obj.parent.exists() else False
            }
            
            # Additional checks for audio files
            if validation['is_file']:
                validation['is_audio'] = self.is_audio_file(file_path)
                validation['size_bytes'] = path_obj.stat().st_size
                validation['size_mb'] = validation['size_bytes'] / (1024 * 1024)
            
            return validation
            
        except Exception as e:
            return {'error': str(e), 'path': file_path}
