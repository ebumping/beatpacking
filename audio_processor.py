"""
Audio processing functionality using LibROSA for beat detection and segmentation
"""
import os
import numpy as np
import librosa
import soundfile as sf
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from pydub import AudioSegment
import json
import warnings

from config import Config
from utils.logger import Logger

# Suppress specific NumPy warnings that occur during correlation calculations
warnings.filterwarnings('ignore', category=RuntimeWarning, module='numpy')
warnings.filterwarnings('ignore', message='invalid value encountered in divide')

class AudioProcessor:
    """Handles audio analysis and segmentation using LibROSA"""
    
    def __init__(self):
        self.config = Config()
        self.logger = Logger().get_logger(__name__)
        self.logger.info("AudioProcessor initialized")
    
    def analyze_audio(self, audio_path: str) -> Optional[Dict[str, Any]]:
        """Comprehensive audio analysis using LibROSA"""
        try:
            self.logger.info(f"Analyzing audio file: {audio_path}")
            
            # Load audio file
            y, sr = librosa.load(
                audio_path, 
                sr=self.config.LIBROSA_SAMPLE_RATE,
                duration=None  # Load entire file
            )
            
            duration = len(y) / sr
            self.logger.info(f"Loaded audio: {duration:.1f}s at {sr}Hz")
            
            # Validate audio duration
            if duration < self.config.MIN_AUDIO_DURATION_SECONDS:
                self.logger.warning(f"Audio too short: {duration:.1f}s")
                return None
            
            if duration > self.config.MAX_AUDIO_DURATION_SECONDS:
                self.logger.warning(f"Audio too long: {duration:.1f}s")
                return None
            
            # Perform comprehensive analysis
            analysis = {
                'file_path': audio_path,
                'duration': duration,
                'sample_rate': sr,
                'samples': len(y)
            }
            
            # 1. Tempo and beat tracking
            tempo_info = self._analyze_tempo_and_beats(y, int(sr))
            analysis.update(tempo_info)
            
            # 2. Key detection (if enabled)
            if self.config.ENABLE_KEY_DETECTION:
                key_info = self._analyze_key(y, int(sr))
                analysis.update(key_info)
            
            # 3. Spectral features
            spectral_info = self._analyze_spectral_features(y, int(sr))
            analysis.update(spectral_info)
            
            # 4. Rhythm analysis
            rhythm_info = self._analyze_rhythm_patterns(y, int(sr))
            analysis.update(rhythm_info)
            
            # 5. Genre detection
            if self.config.ENABLE_GENRE_DETECTION:
                genre_info = self._detect_genre(y, int(sr), analysis)
                analysis.update(genre_info)
            
            self.logger.info(f"Analysis complete - Tempo: {analysis.get('tempo', 0):.1f} BPM, "
                           f"Key: {analysis.get('key', 'Unknown')}, "
                           f"Genre: {analysis.get('genre', 'Unknown')}, "
                           f"Beats: {len(analysis.get('beat_times', []))}")
            
            return analysis
            
        except Exception as e:
            self.logger.error(f"Error analyzing audio {audio_path}: {str(e)}")
            return None
    
    def _analyze_tempo_and_beats(self, y: np.ndarray, sr: int) -> Dict[str, Any]:
        """Analyze tempo and detect beats"""
        try:
            # Compute onset strength for better beat tracking
            onset_env = librosa.onset.onset_strength(
                y=y, sr=sr,
                hop_length=self.config.LIBROSA_HOP_LENGTH,
                aggregate=np.median
            )
            
            # Track beats
            tempo, beat_frames = librosa.beat.beat_track(
                onset_envelope=onset_env,
                sr=sr,
                hop_length=self.config.LIBROSA_HOP_LENGTH,
                start_bpm=self.config.DEFAULT_START_BPM,
                tightness=self.config.BEAT_TIGHTNESS,
                trim=True
            )
            
            # Convert beat frames to time
            beat_times = librosa.frames_to_time(
                beat_frames, 
                sr=sr, 
                hop_length=self.config.LIBROSA_HOP_LENGTH
            )
            
            # Calculate beat intervals and consistency
            beat_intervals = np.diff(beat_times)
            avg_beat_interval = np.mean(beat_intervals) if len(beat_intervals) > 0 else 0
            
            # Safe calculation of beat consistency to avoid division by zero
            if avg_beat_interval > 0 and len(beat_intervals) > 1:
                std_beat_interval = np.std(beat_intervals)
                beat_consistency = max(0.0, 1.0 - (std_beat_interval / avg_beat_interval))
            else:
                beat_consistency = 0.0
            
            # Detect downbeats (estimate based on beat strength patterns)
            downbeat_info = self._detect_downbeats(onset_env, beat_frames, sr)
            
            return {
                'tempo': float(tempo),
                'beat_times': beat_times.tolist(),
                'beat_count': len(beat_times),
                'avg_beat_interval': float(avg_beat_interval),
                'beat_consistency': float(max(0.0, min(1.0, beat_consistency))),
                'onset_strength': onset_env.tolist(),
                **downbeat_info
            }
            
        except Exception as e:
            self.logger.error(f"Error in tempo/beat analysis: {str(e)}")
            return {
                'tempo': self.config.DEFAULT_START_BPM,
                'beat_times': [],
                'beat_count': 0,
                'avg_beat_interval': 0,
                'beat_consistency': 0,
                'onset_strength': []
            }
    
    def _detect_downbeats(self, onset_env: np.ndarray, beat_frames: np.ndarray, sr: int, meter: int = 4) -> Dict[str, Any]:
        """Detect downbeats (first beat of each measure)"""
        try:
            if len(beat_frames) < meter * 2:  # Need at least 2 measures
                return {'downbeat_times': [], 'measure_count': 0}
            
            # Group beats into measures
            num_measures = len(beat_frames) // meter
            measure_beats = beat_frames[:num_measures * meter].reshape(-1, meter)
            
            # Get onset strengths at beat positions
            beat_strengths = onset_env[beat_frames[:num_measures * meter]]
            measure_strengths = beat_strengths.reshape(-1, meter)
            
            # Average strength per beat position across all measures
            avg_strengths = np.mean(measure_strengths, axis=0)
            
            # Find the beat position with highest average strength (likely downbeat)
            downbeat_position = np.argmax(avg_strengths)
            
            # Extract downbeat frames
            downbeat_frames = measure_beats[:, downbeat_position]
            downbeat_times = librosa.frames_to_time(
                downbeat_frames, 
                sr=sr, 
                hop_length=self.config.LIBROSA_HOP_LENGTH
            )
            
            return {
                'downbeat_times': downbeat_times.tolist(),
                'measure_count': num_measures,
                'downbeat_confidence': float(avg_strengths[downbeat_position] / np.mean(avg_strengths))
            }
            
        except Exception as e:
            self.logger.error(f"Error detecting downbeats: {str(e)}")
            return {'downbeat_times': [], 'measure_count': 0}
    
    def _analyze_key(self, y: np.ndarray, sr: int) -> Dict[str, Any]:
        """Detect musical key using chroma features"""
        try:
            # Compute chroma features
            chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
            
            # Average chroma across time
            chroma_mean = np.mean(chroma, axis=1)
            
            # Key profiles (Krumhansl-Schmuckler)
            major_profile = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
            minor_profile = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
            
            # Normalize profiles
            major_profile = major_profile / np.sum(major_profile)
            minor_profile = minor_profile / np.sum(minor_profile)
            
            # Calculate correlation with each key
            keys = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
            
            max_correlation = -1
            detected_key = 'Unknown'
            detected_mode = 'Unknown'
            
            for i in range(12):
                # Roll profiles to test each key
                major_rolled = np.roll(major_profile, i)
                minor_rolled = np.roll(minor_profile, i)
                
                # Calculate correlations
                # Safe correlation calculation with NaN handling
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        major_corr_matrix = np.corrcoef(chroma_mean, major_rolled)
                        minor_corr_matrix = np.corrcoef(chroma_mean, minor_rolled)
                        
                        major_corr = major_corr_matrix[0, 1] if not np.isnan(major_corr_matrix[0, 1]) else 0.0
                        minor_corr = minor_corr_matrix[0, 1] if not np.isnan(minor_corr_matrix[0, 1]) else 0.0
                except (ValueError, RuntimeWarning):
                    major_corr = 0.0
                    minor_corr = 0.0
                
                if major_corr > max_correlation:
                    max_correlation = major_corr
                    detected_key = keys[i]
                    detected_mode = 'Major'
                
                if minor_corr > max_correlation:
                    max_correlation = minor_corr
                    detected_key = keys[i]
                    detected_mode = 'Minor'
            
            return {
                'key': detected_key,
                'mode': detected_mode,
                'key_confidence': float(max_correlation) if not np.isnan(max_correlation) else 0.0,
                'chroma_vector': chroma_mean.tolist()
            }
            
        except Exception as e:
            self.logger.error(f"Error in key detection: {str(e)}")
            return {
                'key': 'Unknown',
                'mode': 'Unknown',
                'key_confidence': 0.0,
                'chroma_vector': []
            }
    
    def _analyze_spectral_features(self, y: np.ndarray, sr: int) -> Dict[str, Any]:
        """Analyze spectral characteristics"""
        try:
            # Spectral features
            spectral_centroids = librosa.feature.spectral_centroid(y=y, sr=sr)[0]
            spectral_rolloff = librosa.feature.spectral_rolloff(y=y, sr=sr)[0]
            spectral_bandwidth = librosa.feature.spectral_bandwidth(y=y, sr=sr)[0]
            zero_crossing_rate = librosa.feature.zero_crossing_rate(y)[0]
            
            # MFCC features
            mfccs = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
            
            # RMS energy
            rms = librosa.feature.rms(y=y)[0]
            
            return {
                'spectral_centroid_mean': float(np.mean(spectral_centroids)),
                'spectral_centroid_std': float(np.std(spectral_centroids)),
                'spectral_rolloff_mean': float(np.mean(spectral_rolloff)),
                'spectral_bandwidth_mean': float(np.mean(spectral_bandwidth)),
                'zero_crossing_rate_mean': float(np.mean(zero_crossing_rate)),
                'rms_energy_mean': float(np.mean(rms)),
                'rms_energy_std': float(np.std(rms)),
                'mfcc_means': np.mean(mfccs, axis=1).tolist(),
                'dynamic_range': float(np.max(rms) - np.min(rms))
            }
            
        except Exception as e:
            self.logger.error(f"Error in spectral analysis: {str(e)}")
            return {}
    
    def _analyze_rhythm_patterns(self, y: np.ndarray, sr: int) -> Dict[str, Any]:
        """Analyze rhythm patterns and complexity"""
        try:
            # Tempogram for rhythm analysis
            oenv = librosa.onset.onset_strength(y=y, sr=sr)
            tempogram = librosa.feature.tempogram(onset_envelope=oenv, sr=sr)
            
            # Rhythm complexity (entropy of tempogram)
            tempogram_flat = tempogram.flatten()
            tempogram_flat = tempogram_flat[tempogram_flat > 0]  # Remove zeros
            
            if len(tempogram_flat) > 0:
                # Calculate entropy as measure of rhythm complexity
                probabilities = tempogram_flat / np.sum(tempogram_flat)
                rhythm_entropy = -np.sum(probabilities * np.log2(probabilities + 1e-10))
                rhythm_complexity = rhythm_entropy / np.log2(len(tempogram_flat))
            else:
                rhythm_complexity = 0.0
            
            return {
                'rhythm_complexity': float(rhythm_complexity),
                'tempogram_shape': tempogram.shape,
                'onset_density': float(len(librosa.onset.onset_detect(y=y, sr=sr)) / (len(y) / sr))
            }
            
        except Exception as e:
            self.logger.error(f"Error in rhythm analysis: {str(e)}")
            return {'rhythm_complexity': 0.0, 'onset_density': 0.0}
    
    def _detect_genre(self, y: np.ndarray, sr: int, analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Detect genre based on audio features"""
        try:
            # Extract key features for genre classification
            tempo = analysis.get('tempo', 120.0)
            spectral_centroid = analysis.get('spectral_centroid_mean', 0.0)
            zero_crossing_rate = analysis.get('zero_crossing_rate_mean', 0.0)
            rhythm_complexity = analysis.get('rhythm_complexity', 0.0)
            rms_energy = analysis.get('rms_energy_mean', 0.0)
            dynamic_range = analysis.get('dynamic_range', 0.0)
            
            # Genre classification based on feature rules
            genre = 'Unknown'
            subgenre = None
            confidence = 0.0
            
            # Electronic/EDM genres
            if tempo >= 120 and spectral_centroid > 2000:
                if tempo >= 140:
                    if rhythm_complexity > 0.5:
                        genre = 'Drum & Bass'
                        confidence = 0.8
                    elif tempo >= 160:
                        genre = 'Hardstyle'
                        confidence = 0.7
                    else:
                        genre = 'Techno'
                        confidence = 0.75
                elif tempo >= 128:
                    if dynamic_range > 0.3:
                        genre = 'Progressive House'
                        confidence = 0.7
                    else:
                        genre = 'House'
                        confidence = 0.75
                else:
                    genre = 'Trance'
                    confidence = 0.7
                    
            # Hip-Hop/Trap
            elif 60 <= tempo <= 90 and rhythm_complexity > 0.3:
                if spectral_centroid < 1500:
                    genre = 'Hip-Hop'
                    subgenre = 'Boom Bap'
                    confidence = 0.8
                else:
                    genre = 'Trap'
                    confidence = 0.85
                    
            # Dubstep/Bass Music
            elif 135 <= tempo <= 145 and dynamic_range > 0.4:
                genre = 'Dubstep'
                confidence = 0.8
                
            # Future Bass/Melodic Electronic
            elif 100 <= tempo <= 130 and spectral_centroid > 1800 and dynamic_range > 0.35:
                genre = 'Future Bass'
                confidence = 0.75
                
            # Ambient/Downtempo
            elif tempo < 100 and rms_energy < 0.1:
                if spectral_centroid < 1000:
                    genre = 'Ambient'
                    confidence = 0.7
                else:
                    genre = 'Downtempo'
                    confidence = 0.65
                    
            # Rock/Metal (high energy, mid tempo)
            elif 100 <= tempo <= 180 and zero_crossing_rate > 0.1:
                if rms_energy > 0.2:
                    genre = 'Metal'
                    confidence = 0.6
                else:
                    genre = 'Rock'
                    confidence = 0.6
                    
            # Funk/Soul (groove-based)
            elif 90 <= tempo <= 130 and rhythm_complexity > 0.4:
                genre = 'Funk'
                confidence = 0.65
                
            # Jazz/Blues (complex rhythm, variable tempo)
            elif rhythm_complexity > 0.6:
                genre = 'Jazz'
                confidence = 0.6
                
            # Default fallback based on tempo ranges
            else:
                if tempo < 80:
                    genre = 'Slow/Ballad'
                elif tempo < 100:
                    genre = 'Mid-Tempo'
                elif tempo < 140:
                    genre = 'Upbeat'
                else:
                    genre = 'High Energy'
                confidence = 0.4
            
            result = {
                'genre': genre,
                'genre_confidence': confidence,
            }
            
            if subgenre:
                result['subgenre'] = subgenre
                
            return result
            
        except Exception as e:
            self.logger.error(f"Error in genre detection: {str(e)}")
            return {'genre': 'Unknown', 'genre_confidence': 0.0}
    
    def segment_audio(self, audio_path: str, analysis: Dict[str, Any]) -> Optional[List[Dict[str, Any]]]:
        """Intelligently segment audio into musical phrases suitable for beat pads and DAWs"""
        try:
            self.logger.info(f"🎵 Creating intelligent musical segments from: {audio_path}")
            
            # Load audio data
            y, sr = librosa.load(audio_path, sr=self.config.LIBROSA_SAMPLE_RATE)
            audio_pydub = AudioSegment.from_file(audio_path)
            
            beat_times = np.array(analysis.get('beat_times', []))
            downbeat_times = np.array(analysis.get('downbeat_times', []))
            tempo = analysis.get('tempo', self.config.DEFAULT_START_BPM)
            
            if len(beat_times) < 4:  # Very minimal requirement - was too strict at 8
                self.logger.warning(f"Not enough beats for any segmentation: {len(beat_times)}")
                return self._fallback_segmentation(audio_pydub, beat_times, analysis, audio_path)
            
            # Find intelligent segment boundaries
            segment_boundaries = self._find_musical_boundaries(y, sr, beat_times, downbeat_times, tempo)
            
            # Create segments
            segments = []
            base_name = Path(audio_path).stem
            
            for i, (start_time, end_time) in enumerate(segment_boundaries):
                try:
                    # Convert to milliseconds for PyDub
                    start_ms = int(start_time * 1000)
                    end_ms = int(end_time * 1000)
                    duration = end_time - start_time
                    
                    # Skip segments outside duration range
                    if (duration < self.config.MIN_SEGMENT_DURATION_SECONDS or 
                        duration > self.config.MAX_SEGMENT_DURATION_SECONDS):
                        continue
                    
                    # Extract audio segment
                    segment_audio = audio_pydub[start_ms:end_ms]
                    
                    # CRITICAL: Remove silence from beginning and end for beat pad compatibility
                    segment_audio = self._remove_silence_edges(segment_audio)
                    
                    # CRITICAL: Ensure perfect looping by snapping to musical grid
                    segment_audio = self._ensure_perfect_loop(segment_audio, tempo, beat_times, start_time, end_time)
                    
                    # Add minimal fade for smoothness without destroying the loop point
                    if self.config.SEGMENT_FADE_MS > 0:
                        fade_duration = min(5, len(segment_audio) // 40)  # Very short fade
                        segment_audio = segment_audio.fade_in(fade_duration).fade_out(fade_duration)
                    
                    # Calculate musical properties
                    measures = self._calculate_measures_in_segment(start_time, end_time, tempo)
                    segment_type = self._classify_musical_segment(y[int(start_time*sr):int(end_time*sr)], sr)
                    
                    segment_info = {
                        'index': i,
                        'segment_index': i,
                        'name': f"{base_name}_{segment_type}_{i+1:02d}",
                        'start_time': start_time,
                        'end_time': end_time,
                        'duration': duration,
                        'measures': measures,
                        'audio_segment': segment_audio,
                        'segment_type': segment_type,
                        'source_file': base_name,
                        'analysis': analysis,
                        'tempo': tempo,
                        'key': analysis.get('key', 'Unknown'),
                        'energy': self._calculate_segment_energy(segment_audio),
                        'dynamics_profile': self._analyze_segment_dynamics(y[int(start_time*sr):int(end_time*sr)])
                    }
                    
                    segments.append(segment_info)
                    self.logger.info(f"✅ Segment {i+1}: {duration:.1f}s ({measures} measures) - {segment_type}")
                    
                except Exception as e:
                    self.logger.error(f"Error processing segment {i}: {str(e)}")
                    continue
            
            if not segments:
                self.logger.warning("No valid musical segments created, using fallback")
                return self._fallback_segmentation(audio_pydub, beat_times, analysis, audio_path)
            
            self.logger.info(f"🎼 Successfully created {len(segments)} musical segments (avg: {np.mean([s['duration'] for s in segments]):.1f}s)")
            return segments
            
        except Exception as e:
            self.logger.error(f"Error in intelligent segmentation: {str(e)}")
            return None
    
    def _calculate_segment_energy(self, segment: AudioSegment) -> float:
        """Calculate RMS energy of audio segment"""
        try:
            # Convert to numpy array
            samples = np.array(segment.get_array_of_samples())
            if segment.channels == 2:
                samples = samples.reshape((-1, 2))
                samples = samples.mean(axis=1)
            
            # Calculate RMS
            rms = np.sqrt(np.mean(samples ** 2))
            return float(rms)
        except:
            return 0.0
    
    def _apply_edge_smoothing(self, segment: AudioSegment) -> AudioSegment:
        """Apply advanced edge smoothing to eliminate awkward segment edges"""
        try:
            # Apply very short fade to smooth any abrupt cuts
            smooth_duration = min(10, len(segment) // 20)  # 10ms or 5% of segment, whichever is smaller
            
            if smooth_duration > 0:
                segment = segment.fade_in(smooth_duration).fade_out(smooth_duration)
            
            # Apply gentle gain normalization to even out dynamics near edges
            # This helps reduce jarring volume differences
            if len(segment) > 100:  # Only for segments longer than 100ms
                # Proper PyDub normalization using max volume
                try:
                    max_possible = segment.max_possible_amplitude
                    current_max = segment.max
                    if current_max > 0:
                        gain = max_possible / current_max * 0.8  # Leave some headroom
                        segment = segment + (20 * np.log10(gain))
                except:
                    pass  # Skip normalization if it fails
            
            return segment
        except Exception as e:
            self.logger.warning(f"Edge smoothing failed: {str(e)}")
            return segment  # Return original if smoothing fails
    
    def _remove_silence_edges(self, segment: AudioSegment) -> AudioSegment:
        """Remove silence from beginning and end for perfect beat pad compatibility"""
        try:
            # Convert to numpy for analysis
            samples = np.array(segment.get_array_of_samples(), dtype=np.float32)
            if segment.channels == 2:
                samples = samples.reshape((-1, 2))
                samples = samples.mean(axis=1)
            
            # Normalize samples
            max_sample = float(np.max(np.abs(samples)))
            if max_sample > 0:
                samples = samples / max_sample
            
            # Find silence threshold (dynamic based on segment's content)
            silence_threshold = max(0.01, float(np.percentile(np.abs(samples), 20)))
            
            # Find first non-silent sample
            start_idx = 0
            for i, sample in enumerate(samples):
                if abs(sample) > silence_threshold:
                    start_idx = i
                    break
            
            # Find last non-silent sample
            end_idx = len(samples) - 1
            for i in range(len(samples) - 1, -1, -1):
                if abs(samples[i]) > silence_threshold:
                    end_idx = i
                    break
            
            # Ensure we don't over-trim (keep at least 80% of original)
            min_length = int(len(samples) * 0.8)
            if (end_idx - start_idx) < min_length:
                center = len(samples) // 2
                half_min = min_length // 2
                start_idx = max(0, center - half_min)
                end_idx = min(len(samples) - 1, center + half_min)
            
            # Convert back to milliseconds and trim
            start_ms = int((start_idx / segment.frame_rate) * 1000)
            end_ms = int((end_idx / segment.frame_rate) * 1000)
            
            trimmed = segment[start_ms:end_ms]
            self.logger.debug(f"Trimmed {start_ms}ms from start, {len(segment) - end_ms}ms from end")
            
            return trimmed
            
        except Exception as e:
            self.logger.warning(f"Silence removal failed: {str(e)}")
            return segment
    
    def _ensure_perfect_loop(self, segment: AudioSegment, tempo: float, beat_times: np.ndarray, 
                           start_time: float, end_time: float) -> AudioSegment:
        """Ensure segment loops perfectly by snapping to musical grid"""
        try:
            # Calculate ideal loop length based on tempo and musical phrases
            beats_per_second = tempo / 60.0
            segment_duration_seconds = len(segment) / 1000.0
            
            # Calculate how many beats this segment should contain
            current_beats = segment_duration_seconds * beats_per_second
            
            # Snap to nearest musical division (1, 2, 4, 8, 16 beats)
            ideal_beats_options = [1, 2, 4, 8, 16, 32]
            ideal_beats = min(ideal_beats_options, key=lambda x: abs(x - current_beats))
            
            # If segment is close to a perfect loop length, adjust it
            ideal_duration_seconds = ideal_beats / beats_per_second
            ideal_duration_ms = int(ideal_duration_seconds * 1000)
            
            current_duration_ms = len(segment)
            
            # Only adjust if we're within 15% of an ideal loop length
            if abs(current_duration_ms - ideal_duration_ms) / current_duration_ms <= 0.15:
                if ideal_duration_ms > current_duration_ms:
                    # Slightly extend with fade
                    extension_ms = ideal_duration_ms - current_duration_ms
                    silence = AudioSegment.silent(duration=extension_ms)
                    segment = segment + silence.fade_in(min(50, extension_ms))
                elif ideal_duration_ms < current_duration_ms:
                    # Slightly trim
                    segment = segment[:ideal_duration_ms]
                
                self.logger.debug(f"Adjusted segment to perfect {ideal_beats}-beat loop ({ideal_duration_ms}ms)")
            
            # Ensure loop point continuity by cross-fading edges
            fade_length = min(10, len(segment) // 50)  # Very short crossfade
            if fade_length > 0:
                # Create a tiny crossfade at the loop point
                start_sample = segment[:fade_length]
                end_sample = segment[-fade_length:]
                
                # Blend the end into the beginning for seamless looping
                blended_start = start_sample.overlay(end_sample.fade_in(fade_length).fade_out(fade_length))
                segment = blended_start + segment[fade_length:-fade_length] + end_sample
            
            return segment
            
        except Exception as e:
            self.logger.warning(f"Perfect loop adjustment failed: {str(e)}")
            return segment

    def _detect_kick_in_segment(self, segment: AudioSegment) -> bool:
        """Simple kick drum detection based on low-frequency energy"""
        try:
            # Convert to numpy array
            samples = np.array(segment.get_array_of_samples(), dtype=np.float32)
            if segment.channels == 2:
                samples = samples.reshape((-1, 2))
                samples = samples.mean(axis=1)
            
            # Simple low-pass filter simulation (crude kick detection)
            # Look for strong low-frequency content at the beginning
            sample_rate = segment.frame_rate
            
            if len(samples) < sample_rate * 0.1:  # Less than 0.1 second
                return False
            
            # Check energy in first 100ms
            first_100ms = samples[:int(sample_rate * 0.1)]
            energy_start = np.mean(first_100ms ** 2)
            
            # Check energy in rest of segment
            rest_energy = np.mean(samples[int(sample_rate * 0.1):] ** 2) if len(samples) > int(sample_rate * 0.1) else 0
            
            # Kick if strong energy at start relative to rest
            return energy_start > rest_energy * 2
            
        except:
            return False
    
    def _detect_snare_in_segment(self, segment: AudioSegment) -> bool:
        """Simple snare detection based on mid-frequency energy distribution"""
        try:
            # Very basic snare detection - look for energy in middle portion of segment
            samples = np.array(segment.get_array_of_samples(), dtype=np.float32)
            if segment.channels == 2:
                samples = samples.reshape((-1, 2))
                samples = samples.mean(axis=1)
            
            if len(samples) < segment.frame_rate * 0.05:  # Less than 50ms
                return False
            
            # Divide segment into thirds, check if middle third has higher energy
            third = len(samples) // 3
            
            first_third = np.mean(samples[:third] ** 2)
            middle_third = np.mean(samples[third:2*third] ** 2)
            last_third = np.mean(samples[2*third:] ** 2)
            
            # Snare if middle portion is strongest
            return bool(middle_third > max(float(first_third), float(last_third)) * 1.5)
            
        except:
            return False
    
    def export_segment(self, segment_info: Dict[str, Any], output_path: str) -> bool:
        """Export audio segment to file with DAW compatibility and proper beat alignment"""
        try:
            audio_segment = segment_info['audio_segment']
            
            # Ensure audio quality for DAW compatibility
            # Convert to proper sample rate and bit depth for DAW compatibility
            audio_segment = audio_segment.set_frame_rate(int(self.config.SAMPLE_RATE))
            audio_segment = audio_segment.set_sample_width(3)  # 24-bit = 3 bytes
            
            # Add small fade to prevent clicks and ensure smooth looping
            fade_ms = min(50, len(audio_segment) // 20)  # Small fade, max 50ms
            if len(audio_segment) > fade_ms * 2:
                audio_segment = audio_segment.fade_in(fade_ms).fade_out(fade_ms)
            
            # Proper PyDub normalization to prevent clipping but maintain dynamic range
            try:
                max_possible = audio_segment.max_possible_amplitude
                current_max = audio_segment.max
                if current_max > 0:
                    gain = max_possible / current_max * 0.85  # Leave headroom
                    gain_db = 20 * np.log10(gain)
                    audio_segment = audio_segment + gain_db
            except:
                # Skip normalization if it fails
                pass
            
            # Export with high-quality settings for DAW compatibility
            if self.config.SAMPLE_FORMAT == 'wav':
                # Ensure proper sample rate conversion and bit depth
                audio_segment = audio_segment.set_frame_rate(int(self.config.SAMPLE_RATE))
                
                # Export with proper WAV parameters for Ableton Live compatibility
                audio_segment.export(
                    output_path,
                    format="wav",
                    parameters=[
                        "-acodec", "pcm_s24le",  # 24-bit signed little-endian PCM
                        "-ar", str(int(self.config.SAMPLE_RATE)),  # Force integer sample rate
                        "-ac", "2",  # Stereo output
                        "-sample_fmt", "s32",  # 32-bit samples for processing
                        "-strict", "-2"  # Allow experimental codecs
                    ]
                )
            elif self.config.SAMPLE_FORMAT == 'mp3':
                audio_segment.export(
                    output_path,
                    format="mp3", 
                    bitrate="320k",
                    parameters=["-ar", str(self.config.SAMPLE_RATE)]
                )
            elif self.config.SAMPLE_FORMAT == 'flac':
                audio_segment.export(
                    output_path,
                    format="flac",
                    parameters=["-ar", str(self.config.SAMPLE_RATE)]
                )
            else:
                # Default to high-quality WAV
                audio_segment.export(
                    output_path, 
                    format="wav",
                    parameters=[
                        "-acodec", "pcm_s24le",
                        "-ar", str(self.config.SAMPLE_RATE)
                    ]
                )
            
            # Verify file was created and is valid
            if os.path.exists(output_path) and os.path.getsize(output_path) > 1000:  # At least 1KB
                self.logger.debug(f"Successfully exported segment: {output_path}")
                return True
            else:
                self.logger.error(f"Export failed or file too small: {output_path}")
                return False
            
        except Exception as e:
            self.logger.error(f"Error exporting segment to {output_path}: {str(e)}")
            return False
    
    # NEW INTELLIGENT SEGMENTATION METHODS
    
    def _find_musical_boundaries(self, y: np.ndarray, sr: int, beat_times: np.ndarray, 
                               downbeat_times: np.ndarray, tempo: float) -> List[tuple]:
        """Find intelligent segment boundaries that preserve complete musical ideas"""
        try:
            beats_per_measure = self.config.TIME_SIGNATURE
            
            # IGNORE downbeats - they create too many boundaries! Use much fewer boundaries
            # Create very sparse measure boundaries for ultra-long segments
            measures_per_segment = 32  # 32 measures = ~2+ minutes per segment
            measure_starts = beat_times[::beats_per_measure * measures_per_segment]
            self.logger.info(f"Created {len(measure_starts)} ultra-sparse measure boundaries (every {measures_per_segment} measures)")
            
            # Find major musical changes (phrases, sections, drops, builds)
            musical_phrases = self._find_musical_phrases(y, sr, tempo)
            structural_changes = self._find_structural_changes(y, sr, tempo)
            
            # Prioritize musical completeness over rigid timing
            primary_boundaries = np.concatenate([measure_starts, musical_phrases, structural_changes])
            primary_boundaries = np.unique(np.sort(primary_boundaries))
            
            # Create segments that respect complete musical ideas
            segments = self._create_musical_segments(primary_boundaries, tempo)
            
            self.logger.info(f"Created {len(segments)} intelligent musical segments")
            return segments
            
        except Exception as e:
            self.logger.error(f"Error finding musical boundaries: {str(e)}")
            # Fallback to simple measure-based segmentation
            return self._create_simple_measure_segments(beat_times, tempo)
    
    def _find_musical_phrases(self, y: np.ndarray, sr: int, tempo: float) -> np.ndarray:
        """Detect only major structural changes - very conservative approach"""
        try:
            # ULTRA low resolution to avoid any small changes
            hop_length = sr * 2  # Extremely low resolution - only massive structural changes
            
            # Only use RMS energy for major structural detection
            rms = librosa.feature.rms(y=y, hop_length=hop_length)[0]
            
            # MASSIVE smoothing to eliminate all small variations
            window_size = max(50, int(tempo / 60 * 30))  # ~30 seconds window
            rms_smooth = np.convolve(rms, np.ones(window_size)/window_size, mode='same')
            
            # Find only the most dramatic energy changes
            energy_diff = np.abs(np.diff(rms_smooth))
            
            # ULTRA-MASSIVE threshold - only earth-shaking changes  
            threshold = np.mean(energy_diff) + 15.0 * np.std(energy_diff)  # Absolutely massive threshold
            major_changes = np.where(energy_diff > threshold)[0]
            
            # Convert frame indices to time
            phrase_times = librosa.frames_to_time(major_changes, sr=sr, hop_length=hop_length)
            phrase_times = np.unique(np.sort(phrase_times))
            
            self.logger.debug(f"Found {len(phrase_times)} MAJOR structural boundaries only")
            return phrase_times
            
        except Exception as e:
            self.logger.error(f"Error detecting major structural changes: {str(e)}")
            return np.array([])
    
    def _detect_harmonic_changes(self, chroma: np.ndarray) -> np.ndarray:
        """Detect harmonic/chord changes in the music"""
        try:
            harmonic_change = []
            window_size = 8  # Frames to compare
            
            for i in range(chroma.shape[1] - window_size):
                current_harmony = chroma[:, i:i+window_size//2].mean(axis=1)
                future_harmony = chroma[:, i+window_size//2:i+window_size].mean(axis=1)
                
                # Calculate harmonic distance using cosine similarity
                try:
                    # Normalize vectors
                    current_norm = current_harmony / (np.linalg.norm(current_harmony) + 1e-8)
                    future_norm = future_harmony / (np.linalg.norm(future_harmony) + 1e-8)
                    
                    # Cosine similarity (higher = more similar)
                    similarity = np.dot(current_norm, future_norm)
                    change = 1 - similarity  # Convert to change measure
                    harmonic_change.append(change)
                except:
                    harmonic_change.append(1.0)
            
            harmonic_change = np.array(harmonic_change)
            
            # Find only MASSIVE harmonic changes (complete key changes, major song transitions)
            threshold = np.mean(harmonic_change) + 4.0 * np.std(harmonic_change)  # Extremely high threshold
            change_points = np.where(harmonic_change > threshold)[0]
            
            return change_points
            
        except Exception as e:
            self.logger.error(f"Error in harmonic change detection: {str(e)}")
            return np.array([])
    
    def _detect_energy_transitions(self, rms: np.ndarray, tempo: float) -> np.ndarray:
        """Detect energy transitions like drops, builds, breakdowns"""
        try:
            # Smooth RMS for better transition detection
            window_size = max(3, int(tempo / 60 * 2))  # ~2 seconds window
            rms_smooth = np.convolve(rms, np.ones(window_size)/window_size, mode='same')
            
            # Find rapid energy changes
            energy_diff = np.abs(np.diff(rms_smooth))
            
            # Find only MASSIVE energy transitions (huge drops, major track changes)
            threshold = np.mean(energy_diff) + 5.0 * np.std(energy_diff)  # Extremely high threshold
            energy_changes = np.where(energy_diff > threshold)[0]
            
            return energy_changes
            
        except Exception as e:
            self.logger.error(f"Error in energy transition detection: {str(e)}")
            return np.array([])
    
    def _detect_spectral_shifts(self, spectral_centroid: np.ndarray, spectral_rolloff: np.ndarray) -> np.ndarray:
        """Detect spectral content shifts (frequency changes, filter sweeps)"""
        try:
            # Combine spectral features
            centroid_diff = np.abs(np.diff(spectral_centroid))
            rolloff_diff = np.abs(np.diff(spectral_rolloff))
            
            # Normalize and combine
            centroid_norm = centroid_diff / (np.max(centroid_diff) + 1e-8)
            rolloff_norm = rolloff_diff / (np.max(rolloff_diff) + 1e-8)
            
            combined_change = centroid_norm + rolloff_norm
            
            # Find only MASSIVE spectral shifts (complete track changes, major mix transitions)
            threshold = np.mean(combined_change) + 4.0 * np.std(combined_change)  # Extremely high threshold
            spectral_changes = np.where(combined_change > threshold)[0]
            
            return spectral_changes
            
        except Exception as e:
            self.logger.error(f"Error in spectral shift detection: {str(e)}")
            return np.array([])
    
    def _find_structural_changes(self, y: np.ndarray, sr: int, tempo: float) -> np.ndarray:
        """Detect major structural changes (drops, builds, breakdowns)"""
        try:
            # Analyze energy and spectral changes over longer windows
            hop_length = sr // 4  # Longer hop for structural analysis
            
            # Energy analysis for drops/builds
            rms = librosa.feature.rms(y=y, hop_length=hop_length)[0]
            spectral_centroid = librosa.feature.spectral_centroid(y=y, sr=sr, hop_length=hop_length)[0]
            
            # Smooth for structural patterns
            window_size = max(3, int(sr // hop_length))  # ~1 second windows
            rms_smooth = np.convolve(rms, np.ones(window_size)/window_size, mode='same')
            spec_smooth = np.convolve(spectral_centroid, np.ones(window_size)/window_size, mode='same')
            
            # Find major energy changes (drops, builds)
            energy_diff = np.abs(np.diff(rms_smooth))
            spectral_diff = np.abs(np.diff(spec_smooth))
            
            # Combine changes
            combined_change = energy_diff + (spectral_diff / np.max(spectral_diff) * np.max(energy_diff))
            
            # Find only MASSIVE structural changes - ultra-conservative
            change_threshold = np.mean(combined_change) + 10.0 * np.std(combined_change)  # Ultra-massive threshold
            structural_boundaries = np.where(combined_change > change_threshold)[0]
            
            # Convert to time
            structural_times = librosa.frames_to_time(structural_boundaries, sr=sr, hop_length=hop_length)
            
            self.logger.debug(f"Found {len(structural_times)} structural change points")
            return structural_times
            
        except Exception as e:
            self.logger.error(f"Error detecting structural changes: {str(e)}")
            return np.array([])
    
    def _create_musical_segments(self, boundaries: np.ndarray, tempo: float) -> List[tuple]:
        """Create intelligent segments with variable lengths based on musical content"""
        try:
            segments = []
            min_duration = self.config.MIN_SEGMENT_DURATION_SECONDS
            max_duration = self.config.MAX_SEGMENT_DURATION_SECONDS
            
            # FORCE ultra-long sections - ONLY these lengths allowed
            preferred_lengths = [240, 300, 360, 420, 480, 540, 600]  # Starting at 4 minutes minimum
            
            i = 0
            while i < len(boundaries) - 1:
                start_time = boundaries[i]
                
                # Find the most musical ending point within constraints
                best_end_idx = i + 1
                best_score = float('inf')
                best_reason = "default"
                
                # FORCE much longer segments - look ahead aggressively 
                for j in range(i + 1, min(i + 50, len(boundaries))):  # Look ahead up to 50 boundaries for ultra-long sections
                    end_time = boundaries[j]
                    duration = end_time - start_time
                    
                    # ENFORCE minimum duration strictly - skip anything under 2 minutes
                    if duration < min_duration:
                        continue
                    if duration > max_duration:
                        break
                    
                    # Score this potential segment
                    score = self._score_segment_musicality(start_time, end_time, duration, 
                                                         preferred_lengths, tempo, boundaries, j-i)
                    
                    if score < best_score:
                        best_score = score
                        best_end_idx = j
                        # Determine why this segment was chosen
                        if duration in preferred_lengths:
                            best_reason = f"perfect-{duration}s"
                        elif any(abs(duration - length) <= 1 for length in preferred_lengths):
                            best_reason = f"near-perfect-{duration:.1f}s"
                        else:
                            best_reason = f"musical-{duration:.1f}s"
                
                end_time = boundaries[best_end_idx]
                duration = end_time - start_time
                
                # STRICTLY enforce minimum duration - skip anything under 2 minutes
                if duration >= min_duration:
                    segments.append((start_time, end_time))
                    self.logger.info(f"✅ Long Segment: {start_time:.1f}s-{end_time:.1f}s ({duration:.1f}s) [{best_reason}]")
                    i = best_end_idx
                else:
                    # Skip short segments entirely - jump ahead aggressively
                    i += max(1, (best_end_idx - i) // 2)
            
            return segments
            
        except Exception as e:
            self.logger.error(f"Error creating musical segments: {str(e)}")
            return []
    
    def _score_segment_musicality(self, start_time: float, end_time: float, duration: float,
                                preferred_lengths: list, tempo: float, boundaries: np.ndarray, 
                                boundary_span: int) -> float:
        """Score how musical/natural a segment boundary is"""
        try:
            score = 0.0
            
            # 1. Prefer segments that match common musical phrase lengths
            length_score = min(abs(duration - length) for length in preferred_lengths)
            score += length_score
            
            # 2. Prefer segments that align with strong musical divisions
            beats_per_second = tempo / 60.0
            duration_in_beats = duration * beats_per_second
            
            # Check if duration aligns with musical divisions (1, 2, 4, 8, 16, 32 bars)
            bars_4_4 = duration_in_beats / 4  # Assuming 4/4 time
            musical_divisions = [1, 2, 4, 8, 16, 32]
            bar_alignment_score = min(abs(bars_4_4 - division) for division in musical_divisions)
            score += bar_alignment_score * 0.5
            
            # 3. Prefer segments that don't span too many boundaries (more natural)
            boundary_penalty = boundary_span * 0.1  # Small penalty for spanning many boundaries
            score += boundary_penalty
            
            # 4. MASSIVE bonus for ultra-long sections - prioritize 2+ minute segments
            if duration >= 120:  # 2+ minutes
                score -= 1000.0  # Enormous bonus for any 2+ minute segment
            if duration >= 180:  # 3+ minutes  
                score -= 2000.0  # Even bigger bonus for 3+ minute segments
            if duration >= 240:  # 4+ minutes
                score -= 5000.0  # Massive bonus for 4+ minute segments
            
            # 5. Slight preference for variety in segment lengths
            variety_bonus = abs(duration - 12) * 0.1  # Slight bonus for not being exactly 12s
            score -= variety_bonus
            
            return score
            
        except Exception as e:
            return float('inf')  # Invalid segment if scoring fails
    
    def _find_dynamics_changes(self, y: np.ndarray, sr: int) -> np.ndarray:
        """Find significant volume changes"""
        try:
            hop_length = sr // 10
            rms = librosa.feature.rms(y=y, hop_length=hop_length)[0]
            
            # Simple smoothing without scipy
            window_size = 5
            if len(rms) > window_size:
                rms_smooth = np.convolve(rms, np.ones(window_size)/window_size, mode='same')
            else:
                rms_smooth = rms
            
            # Find significant changes
            rms_diff = np.abs(np.diff(rms_smooth))
            change_threshold = self.config.DYNAMICS_SENSITIVITY * np.std(rms_diff)
            change_indices = np.where(rms_diff > change_threshold)[0]
            
            return librosa.frames_to_time(change_indices, sr=sr, hop_length=hop_length)
            
        except Exception as e:
            self.logger.error(f"Error in dynamics analysis: {str(e)}")
            return np.array([])
    
    def _find_spectral_changes(self, y: np.ndarray, sr: int) -> np.ndarray:
        """Find spectral content changes"""
        try:
            hop_length = sr // 10
            chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop_length)
            spectral_centroid = librosa.feature.spectral_centroid(y=y, sr=sr, hop_length=hop_length)[0]
            
            # Combine features
            combined_features = np.vstack([chroma, spectral_centroid.reshape(1, -1)])
            
            # Calculate simple correlation-based distance
            distances = []
            for i in range(combined_features.shape[1] - 1):
                # Safe correlation calculation for spectral features
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        corr_matrix = np.corrcoef(combined_features[:, i], combined_features[:, i + 1])
                        corr = corr_matrix[0, 1] if not np.isnan(corr_matrix[0, 1]) else 0.0
                        distances.append(1 - abs(corr))
                except (ValueError, RuntimeWarning, IndexError):
                    distances.append(1.0)  # Maximum distance for invalid correlation
            
            distances = np.array(distances)
            change_threshold = self.config.STRUCTURAL_CHANGE_THRESHOLD
            change_indices = np.where(distances > change_threshold)[0]
            
            return librosa.frames_to_time(change_indices, sr=sr, hop_length=hop_length)
            
        except Exception as e:
            self.logger.error(f"Error in spectral analysis: {str(e)}")
            return np.array([])
    
    def _create_simple_measure_segments(self, beat_times: np.ndarray, tempo: float) -> List[tuple]:
        """Simple fallback segmentation"""
        segments = []
        beats_per_measure = self.config.TIME_SIGNATURE
        
        for i in range(0, len(beat_times) - beats_per_measure, beats_per_measure):
            start_time = beat_times[i]
            measures_to_include = 32  # Much longer segments for simple fallback
            end_beat_idx = min(i + (measures_to_include * beats_per_measure), len(beat_times) - 1)
            end_time = beat_times[end_beat_idx]
            
            duration = end_time - start_time
            if (self.config.MIN_SEGMENT_DURATION_SECONDS <= duration <= 
                self.config.MAX_SEGMENT_DURATION_SECONDS):
                segments.append((start_time, end_time))
        
        return segments
    
    def _calculate_measures_in_segment(self, start_time: float, end_time: float, tempo: float) -> int:
        """Calculate measures in segment"""
        duration = end_time - start_time
        beats_per_second = tempo / 60.0
        total_beats = duration * beats_per_second
        measures = total_beats / self.config.TIME_SIGNATURE
        return max(1, round(measures))
    
    def _classify_musical_segment(self, y: np.ndarray, sr: int) -> str:
        """Advanced musical segment classification for proper genre detection"""
        try:
            if len(y) < sr * 0.5:
                return "short"
            
            # Enhanced feature extraction
            rms = np.sqrt(np.mean(y ** 2))
            spectral_centroid = np.mean(librosa.feature.spectral_centroid(y=y, sr=sr)[0])
            spectral_rolloff = np.mean(librosa.feature.spectral_rolloff(y=y, sr=sr)[0])
            zcr = np.mean(librosa.feature.zero_crossing_rate(y)[0])
            mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
            mfcc_mean = np.mean(mfcc, axis=1)
            
            # Tempo and rhythm analysis
            tempo = librosa.beat.tempo(y=y, sr=sr)[0]
            
            # Frequency domain analysis
            stft = librosa.stft(y)
            magnitude = np.abs(stft)
            
            # Sub-bass (20-60 Hz), Bass (60-250 Hz), Low-mid (250-500 Hz)
            # Mid (500-2kHz), High-mid (2k-4kHz), High (4k-8kHz), Very high (8k+)
            freq_bins = librosa.fft_frequencies(sr=sr, n_fft=2048)
            
            sub_bass = np.mean(magnitude[(freq_bins >= 20) & (freq_bins < 60)])
            bass = np.mean(magnitude[(freq_bins >= 60) & (freq_bins < 250)])
            low_mid = np.mean(magnitude[(freq_bins >= 250) & (freq_bins < 500)])
            mid = np.mean(magnitude[(freq_bins >= 500) & (freq_bins < 2000)])
            high_mid = np.mean(magnitude[(freq_bins >= 2000) & (freq_bins < 4000)])
            high = np.mean(magnitude[(freq_bins >= 4000) & (freq_bins < 8000)])
            
            # Genre classification logic
            if tempo > 140 and sub_bass > bass * 0.8 and high > mid:
                if zcr > 0.15:
                    return "dubstep-drop"
                else:
                    return "trap-808"
            elif tempo > 120 and bass > sub_bass and mid > high_mid:
                if tempo > 128:
                    return "tech-house"
                else:
                    return "deep-house"
            elif 80 <= tempo <= 110 and sub_bass > bass * 1.2:
                return "hip-hop-808"
            elif tempo > 160 and high > mid * 1.5:
                return "dnb-break"
            elif bass > mid and spectral_centroid < 1500:
                if tempo < 100:
                    return "lofi-groove"
                else:
                    return "funk-bass"
            elif spectral_centroid > 3000 and high_mid > mid:
                return "lead-synth"
            elif rms > 0.08 and zcr > 0.12:
                return "percussion"
            elif spectral_rolloff < 2000:
                return "sub-bass"
            else:
                return "melodic"
                
        except Exception as e:
            self.logger.error(f"Error classifying segment: {str(e)}")
            return "unknown"
    
    def _analyze_segment_dynamics(self, y: np.ndarray) -> Dict[str, float]:
        """Analyze segment dynamics"""
        try:
            rms = librosa.feature.rms(y=y)[0]
            return {
                'peak_energy': float(np.max(rms)),
                'avg_energy': float(np.mean(rms)),
                'energy_variance': float(np.var(rms)),
                'dynamic_range': float(np.max(rms) - np.min(rms))
            }
        except:
            return {'peak_energy': 0, 'avg_energy': 0, 'energy_variance': 0, 'dynamic_range': 0}
    
    def _fallback_segmentation(self, audio: AudioSegment, beat_times: np.ndarray, 
                             analysis: Dict[str, Any], audio_path: str) -> List[Dict[str, Any]]:
        """Fallback to multi-beat segments"""
        try:
            segments = []
            base_name = Path(audio_path).stem
            tempo = analysis.get('tempo', self.config.DEFAULT_START_BPM)
            beats_per_segment = 64  # 16 measures for much longer segments
            
            for i in range(0, len(beat_times) - beats_per_segment, beats_per_segment // 4):
                start_time = beat_times[i]
                end_idx = min(i + beats_per_segment, len(beat_times) - 1)
                end_time = beat_times[end_idx]
                
                duration = end_time - start_time
                if duration < self.config.MIN_SEGMENT_DURATION_SECONDS:
                    continue
                
                start_ms = int(start_time * 1000)
                end_ms = int(end_time * 1000)
                segment_audio = audio[start_ms:end_ms]
                
                if self.config.SEGMENT_FADE_MS > 0:
                    fade_duration = min(self.config.SEGMENT_FADE_MS, len(segment_audio) // 8)
                    segment_audio = segment_audio.fade_in(fade_duration).fade_out(fade_duration)
                
                measures = self._calculate_measures_in_segment(start_time, end_time, tempo)
                
                segment_info = {
                    'index': len(segments),
                    'name': f"{base_name}_phrase_{len(segments)+1:02d}",
                    'start_time': start_time,
                    'end_time': end_time,
                    'duration': duration,
                    'measures': measures,
                    'audio_segment': segment_audio,
                    'segment_type': 'phrase',
                    'tempo': tempo,
                    'key': analysis.get('key', 'Unknown'),
                    'energy': self._calculate_segment_energy(segment_audio),
                    'dynamics_profile': {}
                }
                
                segments.append(segment_info)
                if len(segments) >= 10:  # Fewer segments for longer pieces
                    break
            
            return segments
            
        except Exception as e:
            self.logger.error(f"Error in fallback segmentation: {str(e)}")
            return []
