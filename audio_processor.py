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

from config import Config
from utils.logger import Logger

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
            
            self.logger.info(f"Analysis complete - Tempo: {analysis.get('tempo', 0):.1f} BPM, "
                           f"Key: {analysis.get('key', 'Unknown')}, "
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
            beat_consistency = 1.0 - (np.std(beat_intervals) / avg_beat_interval) if avg_beat_interval > 0 else 0
            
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
                major_corr = np.corrcoef(chroma_mean, major_rolled)[0, 1]
                minor_corr = np.corrcoef(chroma_mean, minor_rolled)[0, 1]
                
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
    
    def segment_audio(self, audio_path: str, analysis: Dict[str, Any]) -> Optional[List[Dict[str, Any]]]:
        """Segment audio into individual beats/samples"""
        try:
            self.logger.info(f"Segmenting audio: {audio_path}")
            
            beat_times = analysis.get('beat_times', [])
            if not beat_times:
                self.logger.error("No beats found for segmentation")
                return None
            
            # Validate beat count
            if len(beat_times) < self.config.MIN_BEAT_SEGMENTS:
                self.logger.warning(f"Too few beats for segmentation: {len(beat_times)}")
                return None
            
            if len(beat_times) > self.config.MAX_BEAT_SEGMENTS:
                self.logger.info(f"Limiting segments to {self.config.MAX_BEAT_SEGMENTS} beats")
                beat_times = beat_times[:self.config.MAX_BEAT_SEGMENTS]
            
            # Load audio for segmentation
            audio = AudioSegment.from_file(audio_path)
            
            segments = []
            base_name = Path(audio_path).stem
            
            for i, beat_time in enumerate(beat_times):
                try:
                    # Calculate segment boundaries
                    start_ms = int(beat_time * 1000)
                    
                    # Determine end time (next beat or end of file)
                    if i < len(beat_times) - 1:
                        end_ms = int(beat_times[i + 1] * 1000)
                    else:
                        end_ms = len(audio)
                    
                    # Skip very short segments
                    if end_ms - start_ms < 100:  # Less than 100ms
                        continue
                    
                    # Extract segment with fade in/out
                    segment = audio[start_ms:end_ms]
                    
                    if self.config.SEGMENT_FADE_MS > 0:
                        fade_duration = min(self.config.SEGMENT_FADE_MS, len(segment) // 4)
                        segment = segment.fade_in(fade_duration).fade_out(fade_duration)
                    
                    # Create segment info
                    segment_info = {
                        'index': i,
                        'name': f"{base_name}_beat_{i+1:03d}",
                        'start_time': beat_time,
                        'end_time': beat_times[i + 1] if i < len(beat_times) - 1 else analysis['duration'],
                        'duration': (end_ms - start_ms) / 1000,
                        'audio_segment': segment,
                        'tempo': analysis.get('tempo', 0),
                        'key': analysis.get('key', 'Unknown'),
                        'energy': self._calculate_segment_energy(segment),
                        'has_kick': self._detect_kick_in_segment(segment),
                        'has_snare': self._detect_snare_in_segment(segment)
                    }
                    
                    segments.append(segment_info)
                    
                except Exception as e:
                    self.logger.error(f"Error processing segment {i}: {str(e)}")
                    continue
            
            self.logger.info(f"Successfully segmented into {len(segments)} beats")
            return segments
            
        except Exception as e:
            self.logger.error(f"Error segmenting audio: {str(e)}")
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
        """Export audio segment to file"""
        try:
            audio_segment = segment_info['audio_segment']
            
            # Export based on configured format
            if self.config.SAMPLE_FORMAT == 'wav':
                audio_segment.export(
                    output_path,
                    format="wav",
                    parameters=[
                        "-acodec", "pcm_s24le",  # 24-bit PCM
                        "-ar", str(self.config.LIBROSA_SAMPLE_RATE)
                    ]
                )
            elif self.config.SAMPLE_FORMAT == 'mp3':
                audio_segment.export(
                    output_path,
                    format="mp3",
                    bitrate="320k"
                )
            elif self.config.SAMPLE_FORMAT == 'flac':
                audio_segment.export(
                    output_path,
                    format="flac"
                )
            else:
                # Default to WAV
                audio_segment.export(output_path, format="wav")
            
            return os.path.exists(output_path)
            
        except Exception as e:
            self.logger.error(f"Error exporting segment to {output_path}: {str(e)}")
            return False
