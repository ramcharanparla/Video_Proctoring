/**
 * Video Proctoring System - Main JavaScript
 * Eye Gaze Detection & Analysis Interface
 */

class VideoProctoringApp {
    constructor() {
        this.apiBaseUrl = '/api/video';
        this.currentFile = null;
        this.analysisId = null;
        this.pollingInterval = null;
        this.uploadResponse = null;
        this.videoRequirements = null;
        
        this.initializeElements();
        this.bindEvents();
        this.loadVideoRequirements();
        this.showWelcomeMessage();
    }

    initializeElements() {
        this.fileInput = document.getElementById('fileInput');
        this.uploadArea = document.getElementById('uploadArea');
        this.uploadBtn = document.getElementById('uploadBtn');
        this.analyzeBtn = document.getElementById('analyzeBtn');
        this.alertBox = document.getElementById('alertBox');
        this.progressContainer = document.getElementById('progressContainer');
        this.progressFill = document.getElementById('progressFill');
        this.progressText = document.getElementById('progressText');
        this.resultsContainer = document.getElementById('resultsContainer');
        this.summaryCards = document.getElementById('summaryCards');
        this.violationsList = document.getElementById('violationsList');
        this.newAnalysisBtn = document.getElementById('newAnalysisBtn');
        this.videoInfoContainer = document.getElementById('videoInfoContainer');
        this.videoInfoContent = document.getElementById('videoInfoContent');

        // Validate critical elements
        if (!this.fileInput || !this.uploadArea || !this.uploadBtn || !this.analyzeBtn) {
            console.error('Critical DOM elements are missing');
            this.showAlert('Application initialization failed. Please refresh the page.', 'error');
        }
    }

    debounce(func, wait) {
        let timeout;
        return function (...args) {
            clearTimeout(timeout);
            timeout = setTimeout(() => func.apply(this, args), wait);
        };
    }

    async loadVideoRequirements() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/requirements`);
            if (!response.ok) {
                throw new Error(`HTTP error ${response.status}`);
            }
            const result = await response.json();
            if (result.success) {
                this.videoRequirements = result.data;
                console.log('Video requirements loaded:', this.videoRequirements);
            } else {
                throw new Error(result.error || 'Failed to load requirements');
            }
        } catch (error) {
            console.warn('Could not load video requirements:', error);
            this.showAlert('Failed to load video requirements. Using defaults.', 'warning');
        }
    }

    bindEvents() {
        this.uploadArea.addEventListener('click', () => this.fileInput.click());
        this.uploadArea.addEventListener('dragover', (e) => this.handleDragOver(e));
        this.uploadArea.addEventListener('dragleave', () => this.handleDragLeave());
        this.uploadArea.addEventListener('drop', this.debounce((e) => this.handleDrop(e), 300));
        this.fileInput.addEventListener('change', this.debounce((e) => this.handleFileSelect(e), 300));
        this.uploadBtn.addEventListener('click', () => this.fileInput.click());
        this.analyzeBtn.addEventListener('click', () => this.startAnalysis());
        this.newAnalysisBtn.addEventListener('click', () => this.resetInterface());
    }

    // Event Handlers
    handleDragOver(e) {
        e.preventDefault();
        this.uploadArea.classList.add('dragover');
    }

    handleDragLeave() {
        this.uploadArea.classList.remove('dragover');
    }

    handleDrop(e) {
        e.preventDefault();
        this.uploadArea.classList.remove('dragover');
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            this.handleFile(files[0]);
        }
    }

    handleFileSelect(e) {
        if (e.target.files.length > 0) {
            this.handleFile(e.target.files[0]);
        }
    }

    // File Processing
    handleFile(file) {
        if (!this.validateFile(file)) {
            return;
        }

        this.currentFile = file;
        this.uploadBtn.textContent = `Selected: ${file.name}`;
        this.uploadBtn.disabled = false;
        
        // Upload file immediately
        this.uploadFile();
    }

    validateFile(file) {
        const validTypes = this.videoRequirements?.validTypes || ['video/mp4', 'video/avi', 'video/mov', 'video/x-msvideo', 'video/quicktime', 'video/x-matroska'];
        const validExtensions = this.videoRequirements?.validExtensions || ['.mp4', '.avi', '.mov', '.mkv'];
        const maxSize = this.videoRequirements?.maxSize || 500 * 1024 * 1024; // 100MB

        const isValidType = file.type
            ? validTypes.includes(file.type.toLowerCase())
            : validExtensions.some(ext => file.name.toLowerCase().endsWith(ext));

        if (!isValidType) {
            this.showAlert('Please select a valid video file (MP4, AVI, MOV, MKV)', 'error');
            return false;
        }

        if (file.size > maxSize) {
            this.showAlert(`File size must be less than ${maxSize / (1024 * 1024)}MB`, 'error');
            return false;
        }

        return true;
    }

    formatTime(seconds) {
        if (!seconds || isNaN(seconds)) return '0:00';
        const minutes = Math.floor(seconds / 60);
        const remainingSeconds = Math.floor(seconds % 60);
        return `${minutes}:${remainingSeconds.toString().padStart(2, '0')}`;
    }

    displayVideoInfo(videoInfo, warnings = []) {
        if (!videoInfo) {
            this.showAlert('Invalid video information', 'error');
            return;
        }

        const resolution = `${videoInfo.width || 0}×${videoInfo.height || 0}`;
        const fps = (videoInfo.fps || 0).toFixed(1);
        const duration = this.formatTime(videoInfo.duration || 0);
        const bitrate = ((videoInfo.bitrate || 0) / 1000000).toFixed(1);
        const fileSize = ((videoInfo.file_size || 0) / (1024 * 1024)).toFixed(1);

        const getQualityStatus = (actual, minimum, unit = '') => {
            const ratio = actual / minimum;
            if (ratio >= 2) return { status: 'excellent', color: '#059669', icon: '🟢' };
            if (ratio >= 1.5) return { status: 'good', color: '#0891b2', icon: '🔵' };
            if (ratio >= 1) return { status: 'acceptable', color: '#ea580c', icon: '🟡' };
            return { status: 'poor', color: '#dc2626', icon: '🔴' };
        };

        const resolutionStatus = getQualityStatus((videoInfo.width || 0) * (videoInfo.height || 0), 640 * 480);
        const fpsStatus = getQualityStatus(videoInfo.fps || 0, 15);
        const bitrateStatus = getQualityStatus(videoInfo.bitrate || 0, 1000000);

        let infoHtml = `
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 15px; margin-bottom: 20px;">
                <div style="padding: 15px; background: #f8fafc; border-radius: 8px; border-left: 4px solid ${resolutionStatus.color};">
                    <div style="font-weight: bold; color: #374151; margin-bottom: 5px;">
                        ${resolutionStatus.icon} Resolution
                    </div>
                    <div style="font-size: 1.2rem; color: ${resolutionStatus.color};">${resolution}</div>
                    <div style="font-size: 0.8rem; color: #6b7280;">Min: 640×480</div>
                </div>
                
                <div style="padding: 15px; background: #f8fafc; border-radius: 8px; border-left: 4px solid ${fpsStatus.color};">
                    <div style="font-weight: bold; color: #374151; margin-bottom: 5px;">
                        ${fpsStatus.icon} Frame Rate
                    </div>
                    <div style="font-size: 1.2rem; color: ${fpsStatus.color};">${fps} FPS</div>
                    <div style="font-size: 0.8rem; color: #6b7280;">Min: 15 FPS</div>
                </div>
                
                <div style="padding: 15px; background: #f8fafc; border-radius: 8px; border-left: 4px solid ${bitrateStatus.color};">
                    <div style="font-weight: bold; color: #374151; margin-bottom: 5px;">
                        ${bitrateStatus.icon} Quality
                    </div>
                    <div style="font-size: 1.2rem; color: ${bitrateStatus.color};">${bitrate} Mbps</div>
                    <div style="font-size: 0.8rem; color: #6b7280;">Min: 1.0 Mbps</div>
                </div>
                
                <div style="padding: 15px; background: #f8fafc; border-radius: 8px; border-left: 4px solid #6b7280;">
                    <div style="font-weight: bold; color: #374151; margin-bottom: 5px;">
                        📏 Duration
                    </div>
                    <div style="font-size: 1.2rem; color: #374151;">${duration}</div>
                    <div style="font-size: 0.8rem; color: #6b7280;">Size: ${fileSize} MB</div>
                </div>
            </div>
        `;

        if (warnings && warnings.length > 0) {
            infoHtml += `
                <div style="background: #fffbeb; border: 1px solid #fbbf24; border-radius: 8px; padding: 15px; margin-top: 15px;">
                    <h4 style="color: #92400e; margin-bottom: 10px;">⚠️ Quality Warnings:</h4>
                    <ul style="margin-left: 20px; color: #92400e;">
                        ${warnings.map(warning => `<li>${warning}</li>`).join('')}
                    </ul>
                </div>
            `;
        }

        const overallQuality = Math.min(resolutionStatus.status, fpsStatus.status, bitrateStatus.status);
        let recommendationColor = '#059669';
        let recommendationText = 'Excellent quality for accurate eye tracking!';
        
        if (warnings.length > 0) {
            recommendationColor = '#ea580c';
            recommendationText = 'Acceptable quality, but higher resolution/fps recommended for better accuracy.';
        }

        infoHtml += `
            <div style="background: ${recommendationColor}15; border: 1px solid ${recommendationColor}; border-radius: 8px; padding: 15px; margin-top: 15px;">
                <div style="color: ${recommendationColor}; font-weight: bold;">
                    🎯 ${recommendationText}
                </div>
            </div>
        `;

        this.videoInfoContent.innerHTML = infoHtml;
        this.videoInfoContainer.style.display = 'block';
        this.videoInfoContainer.classList.add('fade-in');
    }

    showWelcomeMessage() {
        this.showAlert('Welcome to Video Proctoring! Upload a video to start analysis.', 'info');
    }

    showAlert(message, type) {
        if (!this.alertBox) return;
        this.alertBox.innerHTML = `
            <div class="alert alert-${type}" style="padding: 15px; border-radius: 5px;">
                ${message}
            </div>
        `;
        this.alertBox.style.display = 'block';
        setTimeout(() => {
            this.alertBox.style.display = 'none';
        }, 5000);
    }

    // API Calls
    async uploadFile() {
        if (!this.currentFile) return;

        const formData = new FormData();
        formData.append('file', this.currentFile);

        try {
            this.showAlert('Uploading video...', 'warning');
            this.uploadBtn.disabled = true;
            this.uploadBtn.innerHTML = '<span class="loading"></span>Uploading...';
            
            const response = await fetch(`${this.apiBaseUrl}/upload`, {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                throw new Error(`HTTP error ${response.status}`);
            }

            const result = await response.json();

            if (result.success) {
                this.uploadResponse = result.data;
                this.showAlert('Video uploaded successfully! Ready for analysis.', 'success');
                this.showAnalyzeButton();
            } else {
                throw new Error(result.error || 'Upload failed');
            }
        } catch (error) {
            this.showAlert(`Upload error: ${error.message}`, 'error');
            this.resetUploadState();
        }
    }

    async startAnalysis() {
        if (!this.uploadResponse) {
            this.showAlert('No file uploaded for analysis', 'error');
            return;
        }

        try {
            const filename = this.uploadResponse.filename;
            
            const response = await fetch(`${this.apiBaseUrl}/analyze/${encodeURIComponent(filename)}`, {
                method: 'POST'
            });

            if (!response.ok) {
                throw new Error(`HTTP error ${response.status}`);
            }

            const result = await response.json();

            if (result.success) {
                this.analysisId = result.data.analysis_id;
                this.showProgressContainer();
                this.startPolling();
            } else {
                throw new Error(result.error || 'Analysis failed to start');
            }
        } catch (error) {
            this.showAlert(`Analysis error: ${error.message}`, 'error');
        }
    }

    startPolling() {
        this.pollingInterval = setInterval(async () => {
            try {
                const response = await fetch(`${this.apiBaseUrl}/status/${this.analysisId}`);
                if (!response.ok) {
                    throw new Error(`HTTP error ${response.status}`);
                }

                const result = await response.json();

                if (result.success) {
                    const status = result.data.status;
                    const progress = result.data.progress || 0;
                    
                    this.updateProgress(progress);
                    
                    if (status === 'completed') {
                        clearInterval(this.pollingInterval);
                        await this.getResults();
                    } else if (status === 'failed') {
                        clearInterval(this.pollingInterval);
                        this.showAlert(`Analysis failed: ${result.data.error}`, 'error');
                        this.resetInterface();
                    }
                }
            } catch (error) {
                console.error('Polling error:', error);
            }
        }, 2000);
    }

    async getResults() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/result/${this.analysisId}`);
            if (!response.ok) {
                throw new Error(`HTTP error ${response.status}`);
            }

            const result = await response.json();

            if (result.success) {
                this.displayResults(result.data);
                this.hideProgressContainer();
                this.showResultsContainer();
            } else {
                throw new Error(result.error || 'Failed to get results');
            }
        } catch (error) {
            this.showAlert(`Error getting results: ${error.message}`, 'error');
        }
    }

    // UI Updates
    showAnalyzeButton() {
        if (this.analyzeBtn) {
            this.analyzeBtn.style.display = 'block';
            this.analyzeBtn.disabled = false;
        }
    }

    showProgressContainer() {
        if (this.progressContainer) {
            this.progressContainer.style.display = 'block';
            this.uploadArea.style.display = 'none';
            this.analyzeBtn.style.display = 'none';
        }
    }

    hideProgressContainer() {
        if (this.progressContainer) {
            this.progressContainer.style.display = 'none';
        }
    }

    showResultsContainer() {
        if (this.resultsContainer) {
            this.resultsContainer.style.display = 'block';
            this.newAnalysisBtn.style.display = 'block';
        }
    }

    resetInterface() {
        this.currentFile = null;
        this.analysisId = null;
        this.uploadResponse = null;
        if (this.pollingInterval) {
            clearInterval(this.pollingInterval);
        }
        if (this.uploadBtn) {
            this.uploadBtn.textContent = 'Upload Video';
            this.uploadBtn.disabled = true;
        }
        if (this.uploadArea) this.uploadArea.style.display = 'block';
        if (this.analyzeBtn) this.analyzeBtn.style.display = 'none';
        if (this.progressContainer) this.progressContainer.style.display = 'none';
        if (this.resultsContainer) this.resultsContainer.style.display = 'none';
        if (this.videoInfoContainer) this.videoInfoContainer.style.display = 'none';
        if (this.summaryCards) this.summaryCards.innerHTML = '';
        if (this.violationsList) this.violationsList.innerHTML = '';
        if (this.alertBox) this.alertBox.style.display = 'none';
        if (this.fileInput) this.fileInput.value = '';
    }

    resetUploadState() {
        this.currentFile = null;
        this.uploadResponse = null;
        if (this.uploadBtn) {
            this.uploadBtn.textContent = 'Upload Video';
            this.uploadBtn.disabled = true;
            this.uploadBtn.innerHTML = 'Upload Video';
        }
        if (this.analyzeBtn) this.analyzeBtn.style.display = 'none';
    }

    updateProgress(progress) {
        this.progressFill.style.width = `${progress}%`;
        
        let message = 'Initializing analysis...';
        if (progress > 10) message = 'Processing video frames...';
        if (progress > 30) message = 'Detecting eye gaze patterns...';
        if (progress > 60) message = 'Analyzing violations...';
        if (progress > 85) message = 'Generating report...';
        if (progress >= 100) message = 'Analysis complete!';
        
        this.progressText.textContent = `${message} ${progress}%`;
    }

    displayResults(data) {
        this.displaySummaryCards(data);
        this.displayViolationsList(data);
        this.displayViolationChart(data);
    }

    displaySummaryCards(data) {
        this.summaryCards.innerHTML = `
            <div class="summary-card">
                <h3>Video Duration</h3>
                <div class="value">${this.formatTime(data.video_duration)}</div>
            </div>
            <div class="summary-card">
                <h3>Total Violations</h3>
                <div class="value" style="color: ${data.total_violations > 0 ? '#e53e3e' : '#38a169'}">${data.total_violations}</div>
            </div>
            <div class="summary-card">
                <h3>Center Looking</h3>
                <div class="value" style="color: #38a169">${data.center_looking_percentage ? data.center_looking_percentage.toFixed(1) : '0.0'}%</div>
            </div>
            <div class="summary-card">
                <h3>Violation Time</h3>
                <div class="value" style="color: #e53e3e">${data.violation_percentage.toFixed(1)}%</div>
            </div>
            <div class="summary-card">
                <h3>Gaze Violations</h3>
                <div class="value" style="color: #ed8936">${data.summary.gaze_violations}</div>
            </div>
            <div class="summary-card">
                <h3>Face Missing</h3>
                <div class="value" style="color: #e53e3e">${data.summary.face_missing_violations}</div>
            </div>
        `;
    }

    displayViolationsList(data) {
        if (data.violations.length === 0) {
            this.violationsList.innerHTML = `
                <h3>✅ No Violations Detected</h3>
                <p style="color: #22543d; font-size: 1.1rem; margin-top: 15px;">
                    Excellent! The candidate maintained proper eye contact and presence throughout the entire session.
                </p>
                <div style="background: #f0fff4; padding: 20px; border-radius: 10px; margin-top: 20px; border-left: 5px solid #38a169;">
                    <h4 style="color: #22543d; margin-bottom: 10px;">📊 Perfect Score Details:</h4>
                    <ul style="color: #22543d; margin-left: 20px;">
                        <li>✅ 100% center-focused attention</li>
                        <li>✅ No gaze deviations detected</li>
                        <li>✅ Face visible throughout session</li>
                        <li>✅ Professional exam behavior</li>
                    </ul>
                </div>
            `;
            return;
        }

        let violationsHtml = '<h3>⚠️ Detailed Violations</h3>';
        
        violationsHtml += `
            <div style="background: #f7fafc; padding: 15px; border-radius: 10px; margin-bottom: 20px;">
                <h4 style="margin-bottom: 10px;">📈 Violation Summary:</h4>
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px;">
                    <div>👀 Gaze Deviations: <strong>${data.summary.gaze_violations}</strong></div>
                    <div>👤 Face Missing Events: <strong>${data.summary.face_missing_violations}</strong></div>
                    <div>⏱️ Total Violation Time: <strong>${this.formatTime(data.total_violation_time)}</strong></div>
                    <div>📊 Center Looking Time: <strong>${this.formatTime(data.center_looking_time || 0)}</strong></div>
                </div>
            </div>
        `;
        
        data.violations.forEach((violation, index) => {
            const startTime = this.formatTime(violation.start_time);
            const endTime = this.formatTime(violation.end_time);
            const duration = violation.duration.toFixed(1);
            
            let violationType = '';
            let violationIcon = '';
            let severityClass = '';
            
            if (violation.type === 'face_missing') {
                violationType = '👤 Face Missing';
                violationIcon = '🚨';
                severityClass = 'face-missing';
            } else {
                violationType = '👀 Gaze Deviation';
                violationIcon = '⚠️';
                severityClass = 'gaze-deviation';
                
                if (violation.duration > 5) {
                    violationIcon = '🚨';
                    severityClass += ' severe';
                }
            }
            
            violationsHtml += `
                <div class="violation-item ${severityClass}" style="animation: fadeIn 0.5s ease-in-out ${index * 0.1}s both;">
                    <div class="violation-header">
                        <span class="violation-type">
                            ${violationIcon} ${violationType}
                        </span>
                        <span class="violation-time">${startTime} - ${endTime} (${duration}s)</span>
                    </div>
                    <div class="violation-description">
                        ${violation.description}
                        ${violation.direction ? ` • Looking Direction: <strong>${violation.direction.replace('_', ' ')}</strong>` : ''}
                        ${violation.avg_horizontal_ratio ? ` • Deviation Strength: ${(Math.abs(violation.avg_horizontal_ratio) + Math.abs(violation.avg_vertical_ratio || 0)).toFixed(2)}` : ''}
                    </div>
                </div>
            `;
        });
        
        this.violationsList.innerHTML = violationsHtml;
    }

    displayViolationChart(data) {
        console.log('Violation chart would be displayed with data:', data);
        // TODO: Implement chart rendering if needed (e.g., using Chart.js)
    }
}