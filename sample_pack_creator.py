"""
Sample pack creation and organization functionality
"""
import os
import json
import zipfile
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional
import shutil

from config import Config
from utils.logger import Logger
from utils.file_manager import FileManager
from audio_processor import AudioProcessor

class SamplePackCreator:
    """Creates organized sample packs from audio segments"""
    
    def __init__(self):
        self.config = Config()
        self.logger = Logger().get_logger(__name__)
        self.file_manager = FileManager()
        self.audio_processor = AudioProcessor()
        
        self.logger.info("SamplePackCreator initialized")
        
        # Track segments across files for creating larger combined packs
        self.accumulated_segments = []
        self.accumulated_analyses = []
    
    def create_sample_pack(self, segments: List[Dict[str, Any]], analysis: Dict[str, Any], original_filename: str) -> Optional[Dict[str, Any]]:
        """Create a complete sample pack from audio segments"""
        try:
            self.logger.info(f"Creating sample pack from {len(segments)} segments")
            
            # Generate pack name and metadata
            pack_name = self._generate_pack_name(original_filename, analysis)
            pack_metadata = self._create_pack_metadata(segments, analysis, original_filename)
            
            # Create temporary working directory
            work_dir = self.config.TEMP_DIR / f"pack_{pack_name}"
            work_dir.mkdir(exist_ok=True)
            
            # Organize segments by type
            organized_segments = self._organize_segments(segments)
            
            # Export segments to files
            exported_files = []
            for category, category_segments in organized_segments.items():
                category_dir = work_dir / category
                category_dir.mkdir(exist_ok=True)
                
                for segment in category_segments:
                    file_info = self._export_segment_file(segment, category_dir, category)
                    if file_info:
                        exported_files.append(file_info)
            
            # Create metadata files if enabled
            if self.config.INCLUDE_METADATA_FILES:
                metadata_files = self._create_metadata_files(pack_metadata, work_dir)
                exported_files.extend(metadata_files)
            
            # Create final pack based on format preference
            if self.config.PACK_FORMAT == 'zip':
                pack_path = self._create_zip_pack(work_dir, pack_name, exported_files)
            else:
                pack_path = str(work_dir)  # Keep as folder
            
            if pack_path:
                sample_pack = {
                    'name': pack_name,
                    'path': pack_path,
                    'type': self.config.PACK_FORMAT,
                    'metadata': pack_metadata,
                    'files': exported_files,
                    'segment_count': len(segments),
                    'categories': list(organized_segments.keys()),
                    'created_at': datetime.now().isoformat()
                }
                
                self.logger.info(f"Successfully created sample pack: {pack_name}")
                return sample_pack
            else:
                self.logger.error("Failed to create sample pack file")
                return None
                
        except Exception as e:
            self.logger.error(f"Error creating sample pack: {str(e)}")
            return None
    
    def create_combined_sample_pack(self, source_files: List[str]) -> Optional[Dict[str, Any]]:
        """Create a large sample pack combining segments from multiple source files"""
        try:
            if not self.config.COMBINE_SOURCE_FILES:
                self.logger.info("Source file combination disabled in config")
                return None
                
            self.logger.info(f"Creating combined sample pack from {len(source_files)} source files")
            
            all_segments = []
            combined_analysis = {
                'combined_from': source_files,
                'source_count': len(source_files),
                'combined_duration': 0,
                'genre_distribution': {},
                'tempo_range': [999, 0],  # [min, max]
                'key_distribution': {}
            }
            
            # Process each source file and collect segments
            for source_file in source_files:
                file_analysis = self.audio_processor.analyze_audio(source_file)
                if not file_analysis:
                    continue
                    
                file_segments = self.audio_processor.segment_audio(source_file, file_analysis)
                if not file_segments:
                    continue
                
                # Add source info to each segment
                for segment in file_segments:
                    segment['source_file'] = Path(source_file).name
                    segment['source_genre'] = file_analysis.get('genre', 'Unknown')
                    segment['source_tempo'] = file_analysis.get('tempo', 0)
                    
                all_segments.extend(file_segments)
                
                # Update combined analysis
                combined_analysis['combined_duration'] += file_analysis.get('duration', 0)
                
                # Track genre distribution
                genre = file_analysis.get('genre', 'Unknown')
                combined_analysis['genre_distribution'][genre] = combined_analysis['genre_distribution'].get(genre, 0) + 1
                
                # Track tempo range
                tempo = file_analysis.get('tempo', 0)
                if tempo > 0:
                    combined_analysis['tempo_range'][0] = min(combined_analysis['tempo_range'][0], tempo)
                    combined_analysis['tempo_range'][1] = max(combined_analysis['tempo_range'][1], tempo)
                
                # Track key distribution
                key = file_analysis.get('key', 'Unknown')
                if key != 'Unknown':
                    combined_analysis['key_distribution'][key] = combined_analysis['key_distribution'].get(key, 0) + 1
            
            if len(all_segments) < self.config.MIN_SEGMENTS_PER_PACK:
                self.logger.warning(f"Not enough segments for combined pack: {len(all_segments)} < {self.config.MIN_SEGMENTS_PER_PACK}")
                return None
                
            # Limit segments to avoid overly large packs
            if len(all_segments) > self.config.MAX_SEGMENTS_PER_PACK:
                # Sort by energy/quality and take the best ones
                all_segments.sort(key=lambda s: s.get('energy', 0), reverse=True)
                all_segments = all_segments[:self.config.MAX_SEGMENTS_PER_PACK]
                self.logger.info(f"Limited combined pack to top {len(all_segments)} segments")
            
            # Determine dominant genre for pack naming
            if combined_analysis['genre_distribution']:
                dominant_genre = max(combined_analysis['genre_distribution'].items(), key=lambda x: x[1])[0]
                combined_analysis['genre'] = dominant_genre
                combined_analysis['genre_confidence'] = 0.8  # High confidence for combined analysis
            
            # Generate sick procedural pack name for combined pack
            pack_name = self._generate_procedural_pack_name(combined_analysis, f"combined_{len(all_segments)}")
            pack_name = self.file_manager.create_safe_filename(pack_name, max_length=60)
            
            # Create the combined sample pack
            return self._create_pack_from_segments(all_segments, combined_analysis, pack_name)
            
        except Exception as e:
            self.logger.error(f"Error creating combined sample pack: {str(e)}")
            return None
    
    def _create_pack_from_segments(self, segments: List[Dict[str, Any]], analysis: Dict[str, Any], pack_name: str) -> Optional[Dict[str, Any]]:
        """Create pack from pre-processed segments"""
        try:
            # Create temporary working directory
            work_dir = self.config.TEMP_DIR / f"pack_{pack_name}"
            work_dir.mkdir(exist_ok=True)
            
            # Organize segments by type and genre
            organized_segments = self._organize_segments_advanced(segments)
            
            # Export segments to files
            exported_files = []
            for category, category_segments in organized_segments.items():
                category_dir = work_dir / category
                category_dir.mkdir(exist_ok=True)
                
                for segment in category_segments:
                    file_info = self._export_segment_file(segment, category_dir, category)
                    if file_info:
                        exported_files.append(file_info)
            
            # Create metadata files
            pack_metadata = self._create_combined_pack_metadata(segments, analysis, pack_name)
            if self.config.INCLUDE_METADATA_FILES:
                metadata_files = self._create_metadata_files(pack_metadata, work_dir)
                exported_files.extend(metadata_files)
            
            # Create final pack
            if self.config.PACK_FORMAT == 'zip':
                pack_path = self._create_zip_pack(work_dir, pack_name, exported_files)
            else:
                pack_path = str(work_dir)
            
            if pack_path:
                return {
                    'name': pack_name,
                    'path': pack_path,
                    'type': self.config.PACK_FORMAT,
                    'metadata': pack_metadata,
                    'files': exported_files,
                    'segment_count': len(segments),
                    'categories': list(organized_segments.keys()),
                    'created_at': datetime.now().isoformat(),
                    'is_combined_pack': True
                }
            return None
            
        except Exception as e:
            self.logger.error(f"Error creating pack from segments: {str(e)}")
            return None
    
    def _generate_pack_name(self, original_filename: str, analysis: Dict[str, Any]) -> str:
        """Generate procedural sick pack names with infinite variations"""
        try:
            import random
            import hashlib
            
            # Musical/technical data points
            tempo = analysis.get('tempo', 0)
            key = analysis.get('key', '')
            mode = analysis.get('mode', '')
            energy = analysis.get('rms_energy_mean', 0)
            
            # Sick name components for infinite procedural generation
            vibes = [
                'neon', 'chrome', 'phantom', 'digital', 'cyber', 'matrix', 'quantum', 'neural',
                'cosmic', 'void', 'apex', 'prism', 'flux', 'synth', 'pulse', 'wave', 'beam',
                'echo', 'drift', 'storm', 'blaze', 'frost', 'shadow', 'titan', 'nexus', 'ultra',
                'macro', 'micro', 'hyper', 'meta', 'omega', 'alpha', 'delta', 'gamma', 'sigma'
            ]
            
            elements = [
                'bass', 'drive', 'slice', 'grid', 'core', 'loop', 'flow', 'rush', 'burn', 'glow',
                'cut', 'drop', 'rise', 'fade', 'shift', 'bang', 'crush', 'roll', 'snap', 'hit',
                'kick', 'slam', 'pop', 'click', 'slide', 'swing', 'bump', 'push', 'pull', 'twist'
            ]
            
            modifiers = [
                'raw', 'deep', 'wide', 'tight', 'smooth', 'rough', 'sharp', 'soft', 'hard', 'clean',
                'dirty', 'bright', 'dark', 'warm', 'cold', 'thick', 'thin', 'heavy', 'light', 'dense',
                'sparse', 'rich', 'minimal', 'maximal', 'subtle', 'bold', 'crisp', 'fuzzy', 'pure', 'wild'
            ]
            
            # Create seed from file characteristics for consistent but unique names
            seed_string = f"{original_filename}{tempo}{key}{int(energy*1000)}"
            seed = int(hashlib.md5(seed_string.encode()).hexdigest()[:8], 16)
            random.seed(seed)
            
            # Generate base name with procedural components
            vibe = random.choice(vibes)
            element = random.choice(elements)
            modifier = random.choice(modifiers)
            
            # Choose naming pattern randomly
            patterns = [
                f"{vibe}-{modifier}-{element}",
                f"{modifier}-{vibe}",
                f"{element}-{vibe}",
                f"{vibe}-{element}",
                f"{modifier}-{element}-{vibe}",
                f"{vibe}-x-{element}"
            ]
            
            base_name = random.choice(patterns)
            
            # Add musical data for functionality
            name_parts = [base_name]
            
            # Add tempo if available 
            if tempo > 0:
                name_parts.append(f"{int(tempo)}bpm")
            
            # Add key and mode if available
            if key and key != 'Unknown':
                if mode == 'Major':
                    name_parts.append(f"{key}maj")
                elif mode == 'Minor':
                    name_parts.append(f"{key}min")
                else:
                    name_parts.append(key.lower())
            
            # Energy level indicator for extra flavor
            if energy > 0:
                if energy > 0.3:
                    name_parts.append("x")  # High energy marker
                elif energy < 0.1:
                    name_parts.append("lo")  # Low energy marker
            
            # Final assembly
            pack_name = "-".join(name_parts)
            
            return self.file_manager.create_safe_filename(pack_name, max_length=60)
            
        except Exception as e:
            self.logger.error(f"Error generating procedural pack name: {str(e)}")
            # Fallback still sick
            import random
            random.seed()
            return f"quantum-{random.choice(['bass', 'drive', 'flow'])}-{datetime.now().strftime('%m%d')}"
    
    def _generate_procedural_pack_name(self, analysis: Dict[str, Any], suffix: str = "") -> str:
        """Generate procedural pack names for combined packs"""
        try:
            import random
            import hashlib
            
            # Get data points
            tempo = analysis.get('tempo', analysis.get('tempo_range', [120, 120])[0] if analysis.get('tempo_range') else 120)
            key_dist = analysis.get('key_distribution', {})
            dominant_key = max(key_dist.keys()) if key_dist else 'Unknown'
            
            # Create unique seed
            seed_string = f"{suffix}{tempo}{dominant_key}"
            seed = int(hashlib.md5(seed_string.encode()).hexdigest()[:8], 16)
            random.seed(seed)
            
            # Generate name components
            vibes = ['cyber', 'neural', 'quantum', 'cosmic', 'matrix', 'phantom', 'nexus', 'apex']
            elements = ['pack', 'collection', 'vault', 'archive', 'series', 'bundle']
            
            base = f"{random.choice(vibes)}-{random.choice(elements)}"
            
            # Add tempo if available
            name_parts = [base]
            if tempo > 0:
                name_parts.append(f"{int(tempo)}bpm")
            
            return "-".join(name_parts)
            
        except:
            return f"neural-pack-{datetime.now().strftime('%m%d')}"
    
    def _clean_genre_for_pack(self, genre: str) -> str:
        """Clean genre names for pack titles"""
        if not genre or genre == 'Unknown':
            return ''
        
        # Map complex genre names to clean pack names
        genre_map = {
            'dubstep-drop': 'Dubstep',
            'trap-808': 'Trap', 
            'tech-house': 'TechHouse',
            'deep-house': 'DeepHouse',
            'hip-hop-808': 'HipHop',
            'dnb-break': 'DnB',
            'lofi-groove': 'LoFi',
            'funk-bass': 'Funk',
            'lead-synth': 'Synth',
            'sub-bass': 'Bass'
        }
        
        return genre_map.get(genre.lower(), genre.title())
    
    def _create_clean_segment_name(self, segment_type: str, segment_number: int) -> str:
        """Create ultra-clean segment names without any timestamps"""
        try:
            # Map segment types to clean names - simpler approach
            clean_type_map = {
                'dubstep-drop': 'dubstep',
                'trap-808': 'trap',
                'tech-house': 'techhouse',
                'deep-house': 'deephouse',
                'hip-hop-808': 'hiphop',
                'dnb-break': 'dnb',
                'lofi-groove': 'lofi',
                'funk-bass': 'funk',
                'lead-synth': 'synth',
                'sub-bass': 'bass',
                'percussion': 'drums',
                'melodic': 'melody',
                'harmonic': 'harmony'
            }
            
            clean_type = clean_type_map.get(segment_type, 'section')
            return f"pale-strata-{clean_type}{segment_number:02d}.wav"
            
        except Exception:
            return f"pale-strata-section{segment_number:02d}.wav"
    
    def _create_pack_metadata(self, segments: List[Dict[str, Any]], analysis: Dict[str, Any], original_filename: str) -> Dict[str, Any]:
        """Create comprehensive metadata for the sample pack"""
        try:
            # Count segments by type
            segment_types = {}
            total_duration = 0
            
            for segment in segments:
                # Determine segment type based on characteristics
                segment_type = self._classify_segment(segment)
                segment_types[segment_type] = segment_types.get(segment_type, 0) + 1
                total_duration += segment.get('duration', 0)
            
            # Create metadata structure
            metadata = {
                'pack_info': {
                    'name': self._generate_pack_name(original_filename, analysis),
                    'original_file': original_filename,
                    'created_at': datetime.now().isoformat(),
                    'created_by': 'Audio Processing Bot',
                    'version': '1.0'
                },
                'audio_analysis': {
                    'tempo': analysis.get('tempo', 0),
                    'key': analysis.get('key', 'Unknown'),
                    'mode': analysis.get('mode', 'Unknown'),
                    'key_confidence': analysis.get('key_confidence', 0),
                    'genre': analysis.get('genre', 'Unknown'),
                    'genre_confidence': analysis.get('genre_confidence', 0),
                    'subgenre': analysis.get('subgenre', ''),
                    'duration': analysis.get('duration', 0),
                    'beat_count': analysis.get('beat_count', 0),
                    'beat_consistency': analysis.get('beat_consistency', 0),
                    'rhythm_complexity': analysis.get('rhythm_complexity', 0)
                },
                'pack_contents': {
                    'total_samples': len(segments),
                    'total_duration': total_duration,
                    'segment_types': segment_types,
                    'format': self.config.SAMPLE_FORMAT,
                    'sample_rate': self.config.LIBROSA_SAMPLE_RATE,
                    'bit_depth': self.config.SAMPLE_QUALITY
                },
                'usage_info': {
                    'license': 'Creative Commons',
                    'tags': self._generate_tags(analysis, segments),
                    'genre_hints': self._suggest_genres(analysis),
                    'bpm_range': self._calculate_bpm_range(analysis)
                },
                'technical_info': {
                    'processing_date': datetime.now().isoformat(),
                    'librosa_version': '0.11.0',
                    'beat_detection_method': 'librosa.beat.beat_track',
                    'key_detection_method': self.config.KEY_DETECTION_METHOD,
                    'fade_applied': self.config.SEGMENT_FADE_MS > 0,
                    'fade_duration_ms': self.config.SEGMENT_FADE_MS
                }
            }
            
            return metadata
            
        except Exception as e:
            self.logger.error(f"Error creating pack metadata: {str(e)}")
            return {'error': str(e), 'created_at': datetime.now().isoformat()}
    
    def _organize_segments_advanced(self, segments: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """Advanced organization with genre-based categorization"""
        try:
            organized = {}
            
            for segment in segments:
                # Primary categorization by musical type
                segment_type = segment.get('segment_type', 'Unknown')
                
                # Secondary categorization by genre if available
                source_genre = segment.get('source_genre', '')
                if source_genre and source_genre != 'Unknown':
                    category = f"{segment_type}_{source_genre.replace(' ', '_')}"
                else:
                    category = segment_type
                
                if category not in organized:
                    organized[category] = []
                
                organized[category].append(segment)
            
            # Ensure minimum organization structure
            if not organized:
                organized['Segments'] = segments
                
            return organized
            
        except Exception as e:
            self.logger.error(f"Error organizing segments: {str(e)}")
            return {'Segments': segments}
    
    def _create_combined_pack_metadata(self, segments: List[Dict[str, Any]], analysis: Dict[str, Any], pack_name: str) -> Dict[str, Any]:
        """Create metadata for combined packs"""
        try:
            # Count segments by type and source
            segment_analysis = {
                'total_segments': len(segments),
                'source_files': list(set(s.get('source_file', 'Unknown') for s in segments)),
                'genres': list(set(s.get('source_genre', 'Unknown') for s in segments if s.get('source_genre') != 'Unknown')),
                'tempo_range': analysis.get('tempo_range', [0, 0]),
                'total_duration': sum(s.get('duration', 0) for s in segments),
                'average_segment_duration': sum(s.get('duration', 0) for s in segments) / len(segments) if segments else 0
            }
            
            return {
                'pack_info': {
                    'name': pack_name,
                    'type': 'combined_pack',
                    'created_at': datetime.now().isoformat(),
                    'created_by': 'Audio Processing Bot',
                    'version': '1.0'
                },
                'source_analysis': analysis,
                'pack_contents': segment_analysis,
                'usage_notes': {
                    'intended_use': 'Beat making, music production, DJ sets',
                    'segment_lengths': 'Optimized for DAW compatibility (15-60 seconds)',
                    'organization': 'Genre-based folders with musical categorization'
                }
            }
            
        except Exception as e:
            self.logger.error(f"Error creating combined pack metadata: {str(e)}")
            return {}
    
    def _organize_segments(self, segments: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """Organize segments into categories based on characteristics"""
        categories = {
            'kicks': [],
            'snares': [],
            'percussion': [],
            'melodic': [],
            'loops': [],
            'misc': []
        }
        
        try:
            for segment in segments:
                category = self._classify_segment(segment)
                categories[category].append(segment)
            
            # Remove empty categories
            return {k: v for k, v in categories.items() if v}
            
        except Exception as e:
            self.logger.error(f"Error organizing segments: {str(e)}")
            # Put all segments in misc if classification fails
            return {'misc': segments}
    
    def _classify_segment(self, segment: Dict[str, Any]) -> str:
        """Classify a segment based on its characteristics"""
        try:
            duration = segment.get('duration', 0)
            energy = segment.get('energy', 0)
            has_kick = segment.get('has_kick', False)
            has_snare = segment.get('has_snare', False)
            
            # Classification logic
            if has_kick and duration < 0.5:  # Short with kick = kick drum
                return 'kicks'
            elif has_snare and duration < 0.8:  # Short with snare = snare drum
                return 'snares'
            elif duration < 0.3:  # Very short = percussion
                return 'percussion'
            elif duration > 2.0:  # Long segments = loops
                return 'loops'
            elif energy > 0.5:  # Medium duration, high energy = melodic
                return 'melodic'
            else:
                return 'misc'
                
        except Exception as e:
            self.logger.error(f"Error classifying segment: {str(e)}")
            return 'misc'
    
    def _generate_clean_filename(self, original_filename: str, segment: Dict[str, Any], segment_index: int, analysis: Dict[str, Any]) -> str:
        """Generate clean, professional filenames with enhanced genre detection"""
        try:
            # Use enhanced segment type from audio processor if available
            segment_type = segment.get('segment_type', 'unknown')
            
            # Map detailed segment types to clean genre names
            genre_map = {
                'dubstep-drop': 'dubstep',
                'trap-808': 'trap',
                'tech-house': 'techhouse', 
                'deep-house': 'deephouse',
                'hip-hop-808': 'hiphop',
                'dnb-break': 'dnb',
                'lofi-groove': 'lofi',
                'funk-bass': 'funk',
                'lead-synth': 'lead',
                'sub-bass': 'bass',
                'percussion': 'perc',
                'percussive': 'perc',
                'melodic': 'melody',
                'harmonic': 'harmony'
            }
            
            # Get clean genre name
            if segment_type in genre_map:
                clean_genre = genre_map[segment_type]
            else:
                # Fallback to analysis genre
                genre = analysis.get('genre', 'Unknown')
                clean_genre = genre.replace(' ', '-').lower() if genre != 'Unknown' else 'loop'
            
            # Generate sick procedural individual sample names
            import random
            import hashlib
            
            # Create unique seed for this specific segment
            seed_string = f"{original_filename}{segment_index}{segment.get('start_time', 0)}"
            seed = int(hashlib.md5(seed_string.encode()).hexdigest()[:8], 16)
            random.seed(seed)
            
            # Procedural name components
            elements = ['loop', 'cut', 'slice', 'chop', 'shot', 'hit', 'roll', 'drop', 'rise']
            modifiers = ['raw', 'deep', 'tight', 'crisp', 'smooth', 'heavy', 'clean', 'dark', 'bright']
            
            element = random.choice(elements)
            modifier = random.choice(modifiers)
            
            # Build filename with procedural components
            filename = f"{modifier}-{clean_genre}-{element}{segment_index:02d}.wav"
            
            # Ensure safe filename
            return self.file_manager.create_safe_filename(filename, max_length=80)
            
        except Exception as e:
            self.logger.error(f"Error generating clean filename: {str(e)}")
            # Fallback to simple naming
            return f"pale-strata-loop{segment_index:02d}.wav"

    def _export_segment_file(self, segment: Dict[str, Any], output_dir: Path, category: str) -> Optional[Dict[str, Any]]:
        """Export a single segment to file"""
        try:
            # Generate clean professional filename without timestamps
            segment_number = segment.get('segment_index', segment.get('index', 0)) + 1
            segment_type = segment.get('segment_type', 'unknown')
            
            # Create clean filename based on segment type and number only
            filename = self._create_clean_segment_name(segment_type, segment_number)
            output_path = output_dir / filename
            
            # Export using audio processor
            success = self.audio_processor.export_segment(segment, str(output_path))
            
            if success:
                file_info = {
                    'name': filename,
                    'path': str(output_path),
                    'category': category,
                    'duration': segment.get('duration', 0),
                    'tempo': segment.get('tempo', 0),
                    'key': segment.get('key', 'Unknown'),
                    'energy': segment.get('energy', 0),
                    'has_kick': segment.get('has_kick', False),
                    'has_snare': segment.get('has_snare', False),
                    'start_time': segment.get('start_time', 0),
                    'index': segment.get('index', 0)
                }
                
                return file_info
            else:
                self.logger.error(f"Failed to export segment: {segment_name}")
                return None
                
        except Exception as e:
            self.logger.error(f"Error exporting segment file: {str(e)}")
            return None
    
    def _create_metadata_files(self, metadata: Dict[str, Any], work_dir: Path) -> List[Dict[str, Any]]:
        """Create metadata files for the sample pack"""
        metadata_files = []
        
        try:
            # Create JSON metadata file
            json_path = work_dir / "metadata.json"
            with open(json_path, 'w') as f:
                json.dump(metadata, f, indent=2, default=str)
            
            metadata_files.append({
                'name': 'metadata.json',
                'path': str(json_path),
                'category': 'metadata',
                'type': 'json'
            })
            
            # Create human-readable info file
            info_path = work_dir / "pack_info.txt"
            with open(info_path, 'w') as f:
                self._write_readable_metadata(f, metadata)
            
            metadata_files.append({
                'name': 'pack_info.txt',
                'path': str(info_path),
                'category': 'metadata',
                'type': 'text'
            })
            
            # Create sample list/index file
            if metadata.get('pack_contents', {}).get('total_samples', 0) > 0:
                index_path = work_dir / "sample_index.txt"
                with open(index_path, 'w') as f:
                    self._write_sample_index(f, metadata)
                
                metadata_files.append({
                    'name': 'sample_index.txt',
                    'path': str(index_path),
                    'category': 'metadata',
                    'type': 'text'
                })
            
        except Exception as e:
            self.logger.error(f"Error creating metadata files: {str(e)}")
        
        return metadata_files
    
    def _write_readable_metadata(self, f, metadata: Dict[str, Any]):
        """Write human-readable metadata to file"""
        pack_info = metadata.get('pack_info', {})
        audio_analysis = metadata.get('audio_analysis', {})
        pack_contents = metadata.get('pack_contents', {})
        usage_info = metadata.get('usage_info', {})
        
        f.write("=" * 50 + "\n")
        f.write(f"SAMPLE PACK: {pack_info.get('name', 'Unknown')}\n")
        f.write("=" * 50 + "\n\n")
        
        f.write("PACK INFORMATION:\n")
        f.write(f"  Original File: {pack_info.get('original_file', 'Unknown')}\n")
        f.write(f"  Created: {pack_info.get('created_at', 'Unknown')}\n")
        f.write(f"  Created By: {pack_info.get('created_by', 'Unknown')}\n\n")
        
        f.write("AUDIO ANALYSIS:\n")
        f.write(f"  Tempo: {audio_analysis.get('tempo', 0):.1f} BPM\n")
        f.write(f"  Key: {audio_analysis.get('key', 'Unknown')} {audio_analysis.get('mode', '')}\n")
        f.write(f"  Key Confidence: {audio_analysis.get('key_confidence', 0):.2f}\n")
        f.write(f"  Duration: {audio_analysis.get('duration', 0):.1f} seconds\n")
        f.write(f"  Beat Count: {audio_analysis.get('beat_count', 0)}\n")
        f.write(f"  Beat Consistency: {audio_analysis.get('beat_consistency', 0):.2f}\n\n")
        
        f.write("PACK CONTENTS:\n")
        f.write(f"  Total Samples: {pack_contents.get('total_samples', 0)}\n")
        f.write(f"  Total Duration: {pack_contents.get('total_duration', 0):.1f} seconds\n")
        f.write(f"  Format: {pack_contents.get('format', 'Unknown')}\n")
        f.write(f"  Sample Rate: {pack_contents.get('sample_rate', 0)} Hz\n")
        f.write(f"  Bit Depth: {pack_contents.get('bit_depth', 0)} bit\n\n")
        
        segment_types = pack_contents.get('segment_types', {})
        if segment_types:
            f.write("SEGMENT BREAKDOWN:\n")
            for segment_type, count in segment_types.items():
                f.write(f"  {segment_type.title()}: {count} samples\n")
            f.write("\n")
        
        tags = usage_info.get('tags', [])
        if tags:
            f.write("SUGGESTED TAGS:\n")
            f.write(f"  {', '.join(tags)}\n\n")
        
        genres = usage_info.get('genre_hints', [])
        if genres:
            f.write("GENRE SUGGESTIONS:\n")
            f.write(f"  {', '.join(genres)}\n\n")
        
        f.write("USAGE:\n")
        f.write(f"  License: {usage_info.get('license', 'Unknown')}\n")
        f.write(f"  BPM Range: {usage_info.get('bpm_range', 'Unknown')}\n\n")
        
        f.write("TECHNICAL INFO:\n")
        tech_info = metadata.get('technical_info', {})
        f.write(f"  Processing Date: {tech_info.get('processing_date', 'Unknown')}\n")
        f.write(f"  Beat Detection: {tech_info.get('beat_detection_method', 'Unknown')}\n")
        f.write(f"  Key Detection: {tech_info.get('key_detection_method', 'Unknown')}\n")
        if tech_info.get('fade_applied', False):
            f.write(f"  Fade Applied: {tech_info.get('fade_duration_ms', 0)}ms\n")
    
    def _write_sample_index(self, f, metadata: Dict[str, Any]):
        """Write sample index to file"""
        f.write("SAMPLE INDEX\n")
        f.write("=" * 30 + "\n\n")
        
        segment_types = metadata.get('pack_contents', {}).get('segment_types', {})
        for category, count in segment_types.items():
            f.write(f"{category.upper()} ({count} samples):\n")
            f.write("-" * 20 + "\n")
            # Note: In a full implementation, you'd list individual files here
            f.write(f"  Contains {count} {category} samples\n")
            f.write(f"  Located in /{category}/ folder\n\n")
    
    def _generate_tags(self, analysis: Dict[str, Any], segments: List[Dict[str, Any]]) -> List[str]:
        """Generate descriptive tags for the sample pack"""
        tags = []
        
        try:
            # Tempo-based tags
            tempo = analysis.get('tempo', 0)
            if tempo > 0:
                if tempo < 80:
                    tags.extend(['slow', 'downtempo', 'chill'])
                elif tempo < 100:
                    tags.extend(['medium', 'groove'])
                elif tempo < 130:
                    tags.extend(['upbeat', 'dance'])
                else:
                    tags.extend(['fast', 'energetic', 'uptempo'])
            
            # Key-based tags
            key = analysis.get('key', '')
            mode = analysis.get('mode', '')
            if key != 'Unknown':
                tags.append(key.lower())
                if mode == 'Minor':
                    tags.extend(['minor', 'dark', 'moody'])
                elif mode == 'Major':
                    tags.extend(['major', 'bright', 'happy'])
            
            # Content-based tags
            segment_types = {}
            for segment in segments:
                segment_type = self._classify_segment(segment)
                segment_types[segment_type] = segment_types.get(segment_type, 0) + 1
            
            if 'kicks' in segment_types and segment_types['kicks'] > 3:
                tags.extend(['drums', 'percussion', 'rhythm'])
            if 'melodic' in segment_types and segment_types['melodic'] > 2:
                tags.extend(['melodic', 'musical'])
            if 'loops' in segment_types:
                tags.extend(['loops', 'extended'])
            
            # Rhythm complexity tags
            complexity = analysis.get('rhythm_complexity', 0)
            if complexity > 0.7:
                tags.extend(['complex', 'polyrhythm'])
            elif complexity < 0.3:
                tags.extend(['simple', 'straightforward'])
            
            # Beat consistency tags
            consistency = analysis.get('beat_consistency', 0)
            if consistency > 0.8:
                tags.extend(['tight', 'steady'])
            elif consistency < 0.5:
                tags.extend(['loose', 'organic'])
            
            # Remove duplicates and limit
            unique_tags = list(set(tags))
            return unique_tags[:10]  # Limit to 10 tags
            
        except Exception as e:
            self.logger.error(f"Error generating tags: {str(e)}")
            return ['samples', 'beats', 'audio']
    
    def _suggest_genres(self, analysis: Dict[str, Any]) -> List[str]:
        """Suggest possible music genres based on analysis"""
        genres = []
        
        try:
            tempo = analysis.get('tempo', 0)
            key = analysis.get('key', '')
            mode = analysis.get('mode', '')
            complexity = analysis.get('rhythm_complexity', 0)
            
            # Tempo-based genre suggestions
            if 60 <= tempo <= 80:
                genres.extend(['Hip Hop', 'Trap', 'Downtempo'])
            elif 80 <= tempo <= 100:
                genres.extend(['R&B', 'Soul', 'Neo-Soul'])
            elif 100 <= tempo <= 120:
                genres.extend(['Pop', 'Rock', 'Alternative'])
            elif 120 <= tempo <= 140:
                genres.extend(['House', 'Techno', 'Dance'])
            elif 140 <= tempo <= 180:
                genres.extend(['Drum & Bass', 'Jungle', 'Breakbeat'])
            
            # Mode-based suggestions
            if mode == 'Minor':
                genres.extend(['Dark', 'Ambient', 'Experimental'])
            elif mode == 'Major':
                genres.extend(['Pop', 'Commercial', 'Uplifting'])
            
            # Complexity-based suggestions
            if complexity > 0.7:
                genres.extend(['Jazz', 'Progressive', 'Experimental'])
            elif complexity < 0.3:
                genres.extend(['Minimal', 'Lo-Fi', 'Simple'])
            
            # Remove duplicates and limit
            unique_genres = list(set(genres))
            return unique_genres[:5]  # Limit to 5 genre suggestions
            
        except Exception as e:
            self.logger.error(f"Error suggesting genres: {str(e)}")
            return ['Electronic', 'Samples']
    
    def _calculate_bpm_range(self, analysis: Dict[str, Any]) -> str:
        """Calculate usable BPM range for the samples"""
        try:
            base_tempo = analysis.get('tempo', 120)
            
            # Calculate half-time and double-time options
            half_time = base_tempo / 2
            double_time = base_tempo * 2
            
            return f"{half_time:.0f}-{double_time:.0f} BPM (base: {base_tempo:.0f})"
            
        except Exception as e:
            self.logger.error(f"Error calculating BPM range: {str(e)}")
            return "Variable BPM"
    
    def _create_zip_pack(self, work_dir: Path, pack_name: str, files: List[Dict[str, Any]]) -> Optional[str]:
        """Create ZIP file from sample pack directory"""
        try:
            zip_path = self.config.TEMP_DIR / f"{pack_name}.zip"
            
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                # Track added files to prevent duplicates
                added_paths = set()
                
                # Add all files to ZIP (primary list)
                for file_info in files:
                    file_path = Path(file_info['path'])
                    if file_path.exists():
                        # Create archive path relative to work_dir
                        archive_path = file_path.relative_to(work_dir)
                        archive_str = str(archive_path)
                        
                        if archive_str not in added_paths:
                            zipf.write(file_path, archive_path)
                            added_paths.add(archive_str)
                        else:
                            self.logger.warning(f"Skipping duplicate: {archive_str}")
                
                # Add any additional files in work_dir that weren't in the list
                for file_path in work_dir.rglob('*'):
                    if file_path.is_file():
                        archive_path = file_path.relative_to(work_dir)
                        archive_str = str(archive_path)
                        
                        if archive_str not in added_paths:
                            try:
                                zipf.write(file_path, archive_path)
                                added_paths.add(archive_str)
                            except FileNotFoundError:
                                pass  # File might have been moved/deleted
            
            if zip_path.exists():
                self.logger.info(f"Created ZIP pack: {zip_path}")
                return str(zip_path)
            else:
                self.logger.error("ZIP file was not created")
                return None
                
        except Exception as e:
            self.logger.error(f"Error creating ZIP pack: {str(e)}")
            return None
