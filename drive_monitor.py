"""
Google Drive monitoring and file management functionality
"""
import os
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional, Any
import io
import zipfile

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google.oauth2.service_account import Credentials as ServiceAccountCredentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseDownload, MediaFileUpload

from config import Config
from utils.logger import Logger
from utils.file_manager import FileManager

class DriveMonitor:
    """Handles Google Drive operations for the audio processing bot"""
    
    SCOPES = ['https://www.googleapis.com/auth/drive']
    
    def __init__(self):
        self.config = Config()
        self.logger = Logger().get_logger(__name__)
        self.file_manager = FileManager()
        self.service = None
        self.packs_folder_id = None
        
        # Initialize Google Drive service (gracefully handle auth failures)
        try:
            self._authenticate()
            if self.service:
                # Resolve folder name to ID if needed
                if self.config.DRIVE_FOLDER_ID:
                    resolved_id = self._resolve_folder_id(self.config.DRIVE_FOLDER_ID)
                    if resolved_id and resolved_id != self.config.DRIVE_FOLDER_ID:
                        self.logger.info(f"📁 Resolved folder '{self.config.DRIVE_FOLDER_ID}' to ID: {resolved_id}")
                        # Update the config with the resolved ID
                        self.config.DRIVE_FOLDER_ID = resolved_id
                    elif not resolved_id:
                        raise Exception(f"Could not find folder: {self.config.DRIVE_FOLDER_ID}")
                
                self._ensure_packs_folder()
        except Exception as e:
            self.logger.warning(f"Google Drive authentication failed: {str(e)}")
            self.logger.info("Running in demo mode without Google Drive access")
            self.service = None
            self.packs_folder_id = None
        
        self.logger.info("DriveMonitor initialized")
    
    def _authenticate(self):
        """Authenticate with Google Drive API using credentials from file or environment"""
        try:
            credentials_json = None
            
            # Temporarily disable service account to force OAuth2
            # First, try to get credentials from environment variable (Replit Secrets)
            if False: # self.config.GOOGLE_DRIVE_CREDENTIALS:
                self.logger.info("Using Google Drive credentials from environment variable")
                credentials_json = self.config.GOOGLE_DRIVE_CREDENTIALS
                
                # Check for demo credentials
                if 'your-client-id' in credentials_json:
                    raise ValueError("Demo credentials detected - authentication skipped")
                    
                # Write credentials to file for Google API
                with open(self.config.GOOGLE_CREDENTIALS_FILE, 'w') as f:
                    f.write(credentials_json)
                    
            # If no environment credentials, check for credentials file
            elif os.path.exists(self.config.GOOGLE_CREDENTIALS_FILE):
                self.logger.info("Using Google Drive credentials from file")
                with open(self.config.GOOGLE_CREDENTIALS_FILE, 'r') as f:
                    credentials_json = f.read()
                    if 'your-client-id' in credentials_json:
                        raise ValueError("Demo credentials detected - authentication skipped")
            else:
                raise FileNotFoundError("No Google Drive credentials found in environment or file")
            
            # Parse the credentials JSON to determine type
            import json
            creds_dict = json.loads(credentials_json)
            
            # Check if this is a service account key
            if 'type' in creds_dict and creds_dict['type'] == 'service_account':
                self.logger.info("Using service account authentication")
                creds = ServiceAccountCredentials.from_service_account_info(
                    creds_dict, scopes=self.SCOPES
                )
            else:
                # OAuth2 flow for user accounts - try to use existing token first
                creds = None
                
                # Load existing token
                if os.path.exists(self.config.GOOGLE_TOKEN_FILE):
                    creds = Credentials.from_authorized_user_file(
                        self.config.GOOGLE_TOKEN_FILE, 
                        self.SCOPES
                    )
                
                # If there are no valid credentials available, need manual OAuth setup
                if not creds or not creds.valid:
                    if creds and creds.expired and creds.refresh_token:
                        self.logger.info("Refreshing expired Google Drive credentials")
                        creds.refresh(Request())
                        
                        # Save refreshed credentials
                        with open(self.config.GOOGLE_TOKEN_FILE, 'w') as token:
                            token.write(creds.to_json())
                    else:
                        # For server environments, we need a pre-authorized token
                        # This will fail gracefully and provide instructions
                        raise ValueError(
                            "OAuth2 credentials require manual authorization. "
                            "Please use service account credentials for server environments, "
                            "or complete OAuth flow manually and provide a token.json file."
                        )
            
            # Build service
            self.service = build('drive', 'v3', credentials=creds)
            self.logger.info("Successfully authenticated with Google Drive")
            
        except Exception as e:
            self.logger.error(f"Failed to authenticate with Google Drive: {str(e)}")
            raise
    
    def _resolve_folder_id(self, folder_identifier: str) -> Optional[str]:
        """Resolve folder name to folder ID if needed"""
        if not self.service or not folder_identifier:
            return folder_identifier
            
        try:
            # If it looks like a folder ID (long alphanumeric string), use it directly
            if len(folder_identifier) > 20 and folder_identifier.replace('_', '').replace('-', '').isalnum():
                self.logger.info(f"Using provided folder ID: {folder_identifier}")
                return folder_identifier
            
            # Otherwise, search for folder by name
            self.logger.info(f"🔍 Searching for folder by name: '{folder_identifier}'")
            
            results = self.service.files().list(
                q=f"name='{folder_identifier}' and mimeType='application/vnd.google-apps.folder' and trashed=false",
                fields='files(id, name, parents)',
                pageSize=10
            ).execute()
            
            folders = results.get('files', [])
            
            if not folders:
                self.logger.warning(f"⚠️ No folder found with name '{folder_identifier}'")
                return None
            elif len(folders) == 1:
                folder_id = folders[0]['id']
                self.logger.info(f"✅ Found folder '{folder_identifier}' with ID: {folder_id}")
                return folder_id
            else:
                # Multiple folders with same name, use the first one
                folder_id = folders[0]['id']
                self.logger.warning(f"⚠️ Multiple folders named '{folder_identifier}' found, using first one: {folder_id}")
                return folder_id
                
        except Exception as e:
            self.logger.error(f"Error resolving folder '{folder_identifier}': {str(e)}")
            return None
    
    def _ensure_packs_folder(self):
        """Ensure the packs folder exists and get its ID"""
        try:
            # Search for existing packs folder
            folder_query = f"name='{self.config.PACKS_FOLDER_NAME}' and mimeType='application/vnd.google-apps.folder'"
            
            if self.config.DRIVE_FOLDER_ID:
                # Search within specific parent folder
                folder_query += f" and parents in '{self.config.DRIVE_FOLDER_ID}'"
            
            results = self.service.files().list(
                q=folder_query,
                fields='files(id, name, parents)'
            ).execute()
            
            folders = results.get('files', []) if results else []
            
            if folders:
                # Use existing folder
                self.packs_folder_id = folders[0]['id']
                self.logger.info(f"Found existing packs folder: {self.packs_folder_id}")
            else:
                # Create new packs folder
                self.logger.info(f"Creating new packs folder: {self.config.PACKS_FOLDER_NAME}")
                folder_metadata = {
                    'name': self.config.PACKS_FOLDER_NAME,
                    'mimeType': 'application/vnd.google-apps.folder'
                }
                
                if self.config.DRIVE_FOLDER_ID:
                    folder_metadata['parents'] = [self.config.DRIVE_FOLDER_ID]
                
                folder = self.service.files().create(
                    body=folder_metadata,
                    fields='id'
                ).execute()
                
                self.packs_folder_id = folder.get('id')
                self.logger.info(f"Created packs folder: {self.packs_folder_id}")
                
        except Exception as e:
            self.logger.error(f"Error ensuring packs folder exists: {str(e)}")
            raise
    
    def check_for_new_files(self) -> List[Dict[str, Any]]:
        """Check Google Drive for new audio files to process"""
        if not self.service:
            self.logger.warning("Google Drive service not available - skipping file check")
            return []
            
        try:
            # Get list of processed files
            processed_files = self._load_processed_files()
            processed_ids = set(processed_files.keys())
            is_initial_run = len(processed_ids) == 0
            
            if is_initial_run:
                self.logger.info("🔍 INITIAL RUN: Scanning Google Drive for ALL existing audio files...")
            else:
                self.logger.info("🔍 Checking for NEW audio files in Google Drive...")
            
            # Build query for audio files - construct proper OR conditions
            extension_queries = []
            for ext in self.config.SUPPORTED_AUDIO_FORMATS:
                extension_queries.append(f"name contains '.{ext}'")
            
            query = f"({' or '.join(extension_queries)}) and trashed=false"
            
            # Limit to specific folder if configured
            if self.config.DRIVE_FOLDER_ID:
                query += f" and parents in '{self.config.DRIVE_FOLDER_ID}'"
                self.logger.info(f"📁 Searching within specific folder: {self.config.DRIVE_FOLDER_ID}")
            else:
                self.logger.info("📁 Searching entire Google Drive")
            
            # Note: We'll filter out packs folder files after getting results
            # The "not in parents" query syntax is problematic in Google Drive API
            
            self.logger.info(f"🔎 Google Drive query: {query}")
            
            # Get files with pagination to ensure we see all files
            all_files = []
            page_token = None
            page_count = 0
            
            while True:
                page_count += 1
                self.logger.info(f"📄 Fetching page {page_count} of results...")
                
                request_params = {
                    'q': query,
                    'fields': 'files(id, name, modifiedTime, size, mimeType, parents), nextPageToken',
                    'orderBy': 'modifiedTime desc',
                    'pageSize': 100  # Increased from 50 to get more files per page
                }
                
                if page_token:
                    request_params['pageToken'] = page_token
                
                results = self.service.files().list(**request_params).execute()
                
                if not results:
                    self.logger.warning("⚠️ No results returned from Google Drive API")
                    break
                    
                files = results.get('files', [])
                all_files.extend(files)
                
                self.logger.info(f"📋 Page {page_count}: Found {len(files)} audio files")
                
                page_token = results.get('nextPageToken')
                if not page_token:
                    break
                    
                if page_count > 10:  # Safety limit
                    self.logger.warning("⚠️ Reached page limit (10), may be more files available")
                    break
            
            self.logger.info(f"📊 TOTAL FILES FOUND: {len(all_files)} audio files in Google Drive")
            
            # Process files and check which ones are new
            new_files = []
            already_processed = []
            invalid_files = []
            
            for file in all_files:
                file_id = file['id']
                file_name = file['name']
                file_parents = file.get('parents', [])
                
                # Skip files in packs folder
                if self.packs_folder_id and self.packs_folder_id in file_parents:
                    self.logger.debug(f"⏭️  SKIPPING: {file_name} (in packs folder)")
                    continue
                
                # Skip if already processed
                if file_id in processed_ids:
                    already_processed.append(file_name)
                    continue
                
                # Validate file
                if self._validate_audio_file(file):
                    new_files.append(file)
                    self.logger.info(f"✅ NEW FILE: {file_name} (ID: {file_id})")
                else:
                    invalid_files.append(file_name)
                    self.logger.debug(f"❌ INVALID: {file_name} (doesn't meet criteria)")
            
            # Summary logging
            self.logger.info("="*60)
            self.logger.info("📋 DISCOVERY SUMMARY:")
            self.logger.info(f"📂 Total audio files found: {len(all_files)}")
            self.logger.info(f"🆕 New files to process: {len(new_files)}")
            self.logger.info(f"✅ Already processed: {len(already_processed)}")
            self.logger.info(f"❌ Invalid/skipped: {len(invalid_files)}")
            self.logger.info("="*60)
            
            if is_initial_run and len(all_files) > 0:
                self.logger.info("🎉 Initial scan complete! All existing files have been discovered.")
            
            return new_files
            
        except Exception as e:
            self.logger.error(f"Error checking for new files: {str(e)}")
            self.logger.error(f"Full error details: {repr(e)}")
            return []
    
    def _validate_audio_file(self, file: Dict[str, Any]) -> bool:
        """Validate if audio file meets processing criteria"""
        try:
            file_name = file['name']
            file_size = int(file.get('size', 0))
            
            # Check file extension
            extension = Path(file_name).suffix.lower().lstrip('.')
            if extension not in self.config.SUPPORTED_AUDIO_FORMATS:
                self.logger.info(f"❌ Skipping {file_name}: Unsupported format '{extension}'")
                return False
            
            # More realistic file size estimation based on format
            # WAV/FLAC: ~10MB per minute, MP3/M4A: ~1MB per minute, OGG: ~2MB per minute
            if extension in ['wav', 'flac', 'aiff']:
                estimated_duration = file_size / (1024 * 1024) * 6  # 6 seconds per MB for uncompressed
            elif extension in ['mp3', 'm4a']:
                estimated_duration = file_size / (1024 * 1024) * 60  # 60 seconds per MB for compressed
            else:  # ogg and others
                estimated_duration = file_size / (1024 * 1024) * 30  # 30 seconds per MB for mid compression
            
            # Be more lenient with file size validation since it's just an estimate
            # Only reject files that are clearly too small or huge
            if file_size < 1024 * 100:  # Less than 100KB is definitely too small
                self.logger.info(f"❌ Skipping {file_name}: File too small ({file_size} bytes)")
                return False
            
            if file_size > 1024 * 1024 * 200:  # More than 200MB is probably too big
                self.logger.info(f"❌ Skipping {file_name}: File too large ({file_size / (1024*1024):.1f}MB)")
                return False
            
            # Log the estimation for debugging
            self.logger.debug(f"✅ Validating {file_name}: {file_size / (1024*1024):.1f}MB, estimated ~{estimated_duration:.1f}s")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error validating file {file.get('name', 'unknown')}: {str(e)}")
            return False
    
    def download_audio_file(self, file_id: str, file_name: str) -> Optional[str]:
        """Download audio file from Google Drive"""
        if not self.service:
            self.logger.warning("Google Drive service not available - cannot download file")
            return None
            
        try:
            self.logger.info(f"Downloading file: {file_name}")
            
            # Create safe filename
            safe_filename = self.file_manager.create_safe_filename(file_name)
            local_path = self.config.TEMP_DIR / safe_filename
            
            # Download file
            request = self.service.files().get_media(fileId=file_id)
            
            with open(local_path, 'wb') as fh:
                downloader = MediaIoBaseDownload(fh, request)
                done = False
                
                while done is False:
                    status, done = downloader.next_chunk()
                    if status:
                        progress = int(status.progress() * 100)
                        if progress % 20 == 0:  # Log every 20%
                            self.logger.info(f"Download progress: {progress}%")
            
            # Verify download
            if local_path.exists() and local_path.stat().st_size > 0:
                self.logger.info(f"Successfully downloaded: {safe_filename}")
                return str(local_path)
            else:
                self.logger.error(f"Downloaded file is empty or missing: {safe_filename}")
                return None
                
        except Exception as e:
            self.logger.error(f"Error downloading file {file_name}: {str(e)}")
            return None
    
    def upload_sample_pack(self, sample_pack: Dict[str, Any]) -> bool:
        """Upload sample pack to Google Drive packs folder"""
        if not self.service:
            self.logger.warning("Google Drive service not available - cannot upload sample pack")
            return False
            
        try:
            pack_name = sample_pack['name']
            pack_path = sample_pack['path']
            
            self.logger.info(f"Uploading sample pack: {pack_name}")
            
            # Determine upload method based on pack format
            if self.config.PACK_FORMAT == 'zip':
                return self._upload_zip_pack(pack_path, pack_name)
            else:
                return self._upload_folder_pack(sample_pack)
                
        except Exception as e:
            self._handle_upload_error(e, pack_path if 'pack_path' in locals() else "unknown")
            return False
    
    def _handle_upload_error(self, e: Exception, pack_path: str) -> None:
        """Handle upload errors with helpful messages"""
        error_msg = str(e)
        if "Service Accounts do not have storage quota" in error_msg:
            self.logger.error("❌ UPLOAD FAILED: Service accounts cannot upload to regular Google Drive")
            self.logger.info("💡 SOLUTION OPTIONS:")
            self.logger.info("   1. Use OAuth2 credentials instead of service account")
            self.logger.info("   2. Use Google Shared Drives")
            self.logger.info("   3. Configure different upload destination")
            self.logger.info(f"📁 Sample pack saved locally: {pack_path}")
        else:
            self.logger.error(f"Upload error: {error_msg}")
    
    def _upload_zip_pack(self, pack_path: str, pack_name: str) -> bool:
        """Upload sample pack as ZIP file"""
        try:
            if not os.path.exists(pack_path):
                self.logger.error(f"Pack file not found: {pack_path}")
                return False
            
            # Upload ZIP file
            media = MediaFileUpload(
                pack_path,
                mimetype='application/zip',
                resumable=True
            )
            
            file_metadata = {
                'name': f"{pack_name}.zip",
                'parents': [self.packs_folder_id]
            }
            
            file = self.service.files().create(
                body=file_metadata,
                media_body=media,
                fields='id'
            ).execute()
            
            self.logger.info(f"Successfully uploaded ZIP pack: {pack_name}.zip (ID: {file.get('id')})")
            return True
            
        except Exception as e:
            self.logger.error(f"Error uploading ZIP pack: {str(e)}")
            return False
    
    def _upload_folder_pack(self, sample_pack: Dict[str, Any]) -> bool:
        """Upload sample pack as folder structure"""
        try:
            # Create folder for sample pack
            folder_metadata = {
                'name': sample_pack['name'],
                'mimeType': 'application/vnd.google-apps.folder',
                'parents': [self.packs_folder_id]
            }
            
            pack_folder = self.service.files().create(
                body=folder_metadata,
                fields='id'
            ).execute()
            
            pack_folder_id = pack_folder.get('id')
            self.logger.info(f"Created pack folder: {pack_folder_id}")
            
            # Upload individual files
            files_uploaded = 0
            for file_info in sample_pack['files']:
                if self._upload_single_file(file_info, pack_folder_id):
                    files_uploaded += 1
            
            self.logger.info(f"Uploaded {files_uploaded} files to pack folder")
            return files_uploaded > 0
            
        except Exception as e:
            self.logger.error(f"Error uploading folder pack: {str(e)}")
            return False
    
    def _upload_single_file(self, file_info: Dict[str, Any], parent_folder_id: str) -> bool:
        """Upload a single file to Google Drive"""
        try:
            file_path = file_info['path']
            file_name = file_info['name']
            
            if not os.path.exists(file_path):
                self.logger.error(f"File not found for upload: {file_path}")
                return False
            
            # Determine MIME type based on extension
            extension = Path(file_name).suffix.lower()
            mime_type_map = {
                '.wav': 'audio/wav',
                '.mp3': 'audio/mpeg',
                '.flac': 'audio/flac',
                '.json': 'application/json',
                '.txt': 'text/plain'
            }
            mime_type = mime_type_map.get(extension, 'application/octet-stream')
            
            # Upload file
            media = MediaFileUpload(
                file_path,
                mimetype=mime_type,
                resumable=True
            )
            
            file_metadata = {
                'name': file_name,
                'parents': [parent_folder_id]
            }
            
            file = self.service.files().create(
                body=file_metadata,
                media_body=media,
                fields='id'
            ).execute()
            
            self.logger.debug(f"Uploaded file: {file_name} (ID: {file.get('id')})")
            return True
            
        except Exception as e:
            self.logger.error(f"Error uploading file {file_info.get('name', 'unknown')}: {str(e)}")
            return False
    
    def mark_file_as_processed(self, file_id: str, file_name: str):
        """Mark file as processed to avoid reprocessing"""
        try:
            processed_files = self._load_processed_files()
            processed_files[file_id] = {
                'name': file_name,
                'processed_at': datetime.now().isoformat(),
                'status': 'completed'
            }
            self._save_processed_files(processed_files)
            
            self.logger.info(f"Marked file as processed: {file_name}")
            
        except Exception as e:
            self.logger.error(f"Error marking file as processed: {str(e)}")
    
    def _load_processed_files(self) -> Dict[str, Any]:
        """Load list of processed files from storage"""
        try:
            if os.path.exists(self.config.PROCESSED_FILES_DB):
                with open(self.config.PROCESSED_FILES_DB, 'r') as f:
                    return json.load(f)
            return {}
        except Exception as e:
            self.logger.error(f"Error loading processed files database: {str(e)}")
            return {}
    
    def _save_processed_files(self, processed_files: Dict[str, Any]):
        """Save list of processed files to storage"""
        try:
            with open(self.config.PROCESSED_FILES_DB, 'w') as f:
                json.dump(processed_files, f, indent=2)
        except Exception as e:
            self.logger.error(f"Error saving processed files database: {str(e)}")
    
    def get_processed_files_count(self) -> int:
        """Get count of processed files"""
        processed_files = self._load_processed_files()
        return len(processed_files)
    
    def get_last_run_time(self) -> Optional[datetime]:
        """Get timestamp of last processing run"""
        processed_files = self._load_processed_files()
        if not processed_files:
            return None
        
        # Find most recent processing time
        most_recent = None
        for file_info in processed_files.values():
            processed_at = file_info.get('processed_at')
            if processed_at:
                try:
                    dt = datetime.fromisoformat(processed_at)
                    if most_recent is None or dt > most_recent:
                        most_recent = dt
                except ValueError:
                    continue
        
        return most_recent
    
    def cleanup_old_processed_entries(self, days_old: int = 30):
        """Clean up old entries from processed files database"""
        try:
            processed_files = self._load_processed_files()
            cutoff_date = datetime.now() - timedelta(days=days_old)
            
            cleaned_files = {}
            removed_count = 0
            
            for file_id, file_info in processed_files.items():
                processed_at = file_info.get('processed_at')
                if processed_at:
                    try:
                        dt = datetime.fromisoformat(processed_at)
                        if dt > cutoff_date:
                            cleaned_files[file_id] = file_info
                        else:
                            removed_count += 1
                    except ValueError:
                        # Keep entries with invalid dates
                        cleaned_files[file_id] = file_info
                else:
                    # Keep entries without dates
                    cleaned_files[file_id] = file_info
            
            if removed_count > 0:
                self._save_processed_files(cleaned_files)
                self.logger.info(f"Cleaned up {removed_count} old processed file entries")
            
        except Exception as e:
            self.logger.error(f"Error cleaning up processed files database: {str(e)}")
