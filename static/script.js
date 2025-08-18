/**
 * JavaScript functionality for Audio Processing Bot Web Interface
 */

// Global variables
let statusUpdateInterval;
let processingInProgress = false;

/**
 * Initialize the application
 */
document.addEventListener('DOMContentLoaded', function() {
    initializeApp();
});

/**
 * Initialize the application
 */
function initializeApp() {
    updateStatus();
    
    // Set up auto-refresh every 30 seconds
    statusUpdateInterval = setInterval(updateStatus, 30000);
    
    // Initialize tooltips
    initializeTooltips();
}

/**
 * Initialize Bootstrap tooltips
 */
function initializeTooltips() {
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
}

/**
 * Update bot status and dashboard information
 */
async function updateStatus() {
    try {
        const response = await fetch('/api/status');
        const status = await response.json();
        
        // Update status indicators
        updateStatusIndicators(status);
        
        // Update processed files count
        updateProcessedFilesCount();
        
    } catch (error) {
        console.error('Error updating status:', error);
        showErrorStatus();
    }
}

/**
 * Update status indicators on the dashboard
 */
function updateStatusIndicators(status) {
    const statusIcon = document.getElementById('bot-status-icon');
    const statusText = document.getElementById('bot-status-text');
    const lastRunTime = document.getElementById('last-run-time');
    const nextRunTime = document.getElementById('next-run-time');
    
    if (status.error) {
        // Error state
        statusIcon.className = 'fas fa-exclamation-triangle fa-2x text-danger';
        statusText.className = 'badge bg-danger';
        statusText.textContent = 'Error';
        statusIcon.parentElement.parentElement.parentElement.className = 'card status-card bot-unknown';
        return;
    }
    
    // Update bot status
    if (status.running) {
        statusIcon.className = 'fas fa-robot fa-2x text-success';
        statusText.className = 'badge bg-success';
        statusText.textContent = 'Running';
        statusIcon.parentElement.parentElement.parentElement.className = 'card status-card bot-running';
    } else {
        statusIcon.className = 'fas fa-robot fa-2x text-secondary';
        statusText.className = 'badge bg-secondary';
        statusText.textContent = 'Idle';
        statusIcon.parentElement.parentElement.parentElement.className = 'card status-card bot-stopped';
    }
    
    // Update last run time
    if (status.last_run) {
        const lastRun = new Date(status.last_run);
        lastRunTime.textContent = formatRelativeTime(lastRun);
    } else {
        lastRunTime.textContent = 'Never';
    }
    
    // Update next run time
    if (status.next_run) {
        const nextRun = new Date(status.next_run);
        nextRunTime.textContent = formatRelativeTime(nextRun);
    } else if (status.schedule_type === 'interval' && status.schedule_info) {
        nextRunTime.textContent = `Every ${status.schedule_info.interval_hours} hours`;
    } else if (status.schedule_type === 'cron' && status.schedule_info) {
        const hour = String(status.schedule_info.daily_hour).padStart(2, '0');
        const minute = String(status.schedule_info.daily_minute).padStart(2, '0');
        nextRunTime.textContent = `Daily at ${hour}:${minute}`;
    } else {
        nextRunTime.textContent = 'Unknown';
    }
}

/**
 * Show error status
 */
function showErrorStatus() {
    const statusIcon = document.getElementById('bot-status-icon');
    const statusText = document.getElementById('bot-status-text');
    
    statusIcon.className = 'fas fa-exclamation-triangle fa-2x text-danger';
    statusText.className = 'badge bg-danger';
    statusText.textContent = 'Error';
}

/**
 * Update processed files count
 */
async function updateProcessedFilesCount() {
    try {
        const response = await fetch('/api/processed-files');
        const data = await response.json();
        
        const countElement = document.getElementById('files-processed-count');
        if (countElement) {
            countElement.textContent = data.total || 0;
        }
    } catch (error) {
        console.error('Error updating processed files count:', error);
    }
}

/**
 * Clear processed files database
 */
async function clearProcessedFiles() {
    if (!confirm('Are you sure you want to clear all processed files? This will allow all files to be reprocessed.')) {
        return;
    }
    
    const button = document.getElementById('clear-processed-files');
    const originalText = button.innerHTML;
    
    try {
        // Show processing state
        button.disabled = true;
        button.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Clearing...';
        
        const response = await fetch('/api/clear-processed-files', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            }
        });
        
        const result = await response.json();
        
        if (result.success) {
            showNotification('Processed files cleared successfully!', 'success');
            // Refresh the processed files count
            updateProcessedFilesCount();
        } else {
            showNotification('Failed to clear processed files: ' + (result.error || 'Unknown error'), 'error');
        }
        
    } catch (error) {
        console.error('Error clearing processed files:', error);
        showNotification('Error clearing processed files', 'error');
    } finally {
        // Reset button state
        button.disabled = false;
        button.innerHTML = originalText;
    }
}

/**
 * Trigger manual processing
 */
async function triggerProcessing() {
    if (processingInProgress) {
        return;
    }
    
    const button = document.getElementById('trigger-processing');
    const originalText = button.innerHTML;
    
    try {
        // Show processing state
        processingInProgress = true;
        button.classList.add('loading');
        button.disabled = true;
        button.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Processing...';
        
        // Show processing modal
        const processingModal = new bootstrap.Modal(document.getElementById('processingModal'));
        processingModal.show();
        
        const response = await fetch('/api/trigger', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            }
        });
        
        const result = await response.json();
        
        if (result.success) {
            showNotification('Processing started successfully!', 'success');
            
            // Update status after a short delay
            setTimeout(() => {
                updateStatus();
                refreshLogs();
            }, 2000);
        } else {
            showNotification(`Error: ${result.error}`, 'danger');
        }
        
    } catch (error) {
        console.error('Error triggering processing:', error);
        showNotification('Failed to start processing', 'danger');
    } finally {
        // Reset button state
        processingInProgress = false;
        button.classList.remove('loading');
        button.disabled = false;
        button.innerHTML = originalText;
        
        // Hide processing modal
        const processingModal = bootstrap.Modal.getInstance(document.getElementById('processingModal'));
        if (processingModal) {
            processingModal.hide();
        }
    }
}

/**
 * Refresh the entire dashboard
 */
function refreshDashboard() {
    const refreshButton = document.querySelector('a[onclick="refreshDashboard()"]');
    if (refreshButton) {
        refreshButton.classList.add('pulse');
        setTimeout(() => refreshButton.classList.remove('pulse'), 1000);
    }
    
    updateStatus();
    refreshLogs();
    showNotification('Dashboard refreshed', 'info');
}

/**
 * Refresh recent logs
 */
async function refreshLogs() {
    try {
        const response = await fetch('/api/logs?lines=10');
        const data = await response.json();
        
        const logsContainer = document.getElementById('recent-logs');
        if (logsContainer && data.logs) {
            logsContainer.innerHTML = '';
            
            if (data.logs.length === 0) {
                logsContainer.innerHTML = `
                    <div class="text-center text-muted py-4">
                        <i class="fas fa-inbox fa-2x mb-2"></i><br>
                        No recent activity
                    </div>
                `;
            } else {
                data.logs.forEach(log => {
                    const logEntry = createLogEntryElement(log);
                    logsContainer.appendChild(logEntry);
                });
            }
        }
    } catch (error) {
        console.error('Error refreshing logs:', error);
    }
}

/**
 * Create log entry DOM element
 */
function createLogEntryElement(log) {
    const div = document.createElement('div');
    div.className = 'log-entry mb-2 fade-in';
    
    const levelClass = getLevelBadgeClass(log.level);
    const timestamp = log.timestamp || new Date().toISOString();
    
    div.innerHTML = `
        <small class="text-muted">${formatTimestamp(timestamp)}</small>
        <span class="badge ${levelClass}">${log.level}</span>
        <span class="log-message">${escapeHtml(log.message)}</span>
    `;
    
    return div;
}

/**
 * Get CSS class for log level badge
 */
function getLevelBadgeClass(level) {
    switch (level.toUpperCase()) {
        case 'ERROR':
            return 'bg-danger';
        case 'WARNING':
            return 'bg-warning text-dark';
        case 'INFO':
            return 'bg-info';
        case 'DEBUG':
            return 'bg-secondary';
        default:
            return 'bg-secondary';
    }
}

/**
 * View logs page
 */
function viewLogs() {
    window.location.href = '/logs';
}

/**
 * View processed files page
 */
function viewProcessedFiles() {
    window.location.href = '/files';
}

/**
 * View system information
 */
async function viewSystemInfo() {
    const modal = new bootstrap.Modal(document.getElementById('systemInfoModal'));
    const content = document.getElementById('system-info-content');
    
    // Show loading state
    content.innerHTML = `
        <div class="text-center">
            <div class="spinner-border" role="status"></div>
            <p class="mt-2">Loading system information...</p>
        </div>
    `;
    
    modal.show();
    
    try {
        const response = await fetch('/api/system-info');
        const data = await response.json();
        
        if (data.error) {
            content.innerHTML = `
                <div class="alert alert-danger">
                    <i class="fas fa-exclamation-triangle me-2"></i>
                    Error loading system information: ${data.error}
                </div>
            `;
            return;
        }
        
        content.innerHTML = createSystemInfoHTML(data);
        
    } catch (error) {
        console.error('Error loading system info:', error);
        content.innerHTML = `
            <div class="alert alert-danger">
                <i class="fas fa-exclamation-triangle me-2"></i>
                Failed to load system information
            </div>
        `;
    }
}

/**
 * Create system info HTML
 */
function createSystemInfoHTML(data) {
    return `
        <div class="system-info-section">
            <h6><i class="fas fa-desktop me-2"></i>Platform</h6>
            <div class="info-row">
                <span class="info-label">System:</span>
                <span class="info-value">${data.platform?.system || 'Unknown'} ${data.platform?.release || ''}</span>
            </div>
            <div class="info-row">
                <span class="info-label">Python Version:</span>
                <span class="info-value">${data.platform?.python_version || 'Unknown'}</span>
            </div>
        </div>
        
        <div class="system-info-section">
            <h6><i class="fas fa-microchip me-2"></i>Resources</h6>
            <div class="info-row">
                <span class="info-label">CPU Cores:</span>
                <span class="info-value">${data.resources?.cpu_count || 'Unknown'}</span>
            </div>
            <div class="info-row">
                <span class="info-label">Total Memory:</span>
                <span class="info-value">${(data.resources?.memory_total_gb || 0).toFixed(1)} GB</span>
            </div>
            <div class="info-row">
                <span class="info-label">Available Memory:</span>
                <span class="info-value">${(data.resources?.memory_available_gb || 0).toFixed(1)} GB (${(100 - (data.resources?.memory_percent || 0)).toFixed(1)}% free)</span>
            </div>
        </div>
        
        <div class="system-info-section">
            <h6><i class="fas fa-hdd me-2"></i>Storage</h6>
            <div class="info-row">
                <span class="info-label">Temp Directory:</span>
                <span class="info-value">${data.storage?.temp_dir || 'Unknown'}</span>
            </div>
            <div class="info-row">
                <span class="info-label">Total Space:</span>
                <span class="info-value">${(data.storage?.temp_total_gb || 0).toFixed(1)} GB</span>
            </div>
            <div class="info-row">
                <span class="info-label">Free Space:</span>
                <span class="info-value">${(data.storage?.temp_free_gb || 0).toFixed(1)} GB (${(100 - (data.storage?.temp_used_percent || 0)).toFixed(1)}% free)</span>
            </div>
        </div>
        
        <div class="system-info-section">
            <h6><i class="fas fa-cog me-2"></i>Configuration</h6>
            <div class="info-row">
                <span class="info-label">Google Credentials:</span>
                <span class="info-value">
                    ${data.configuration?.google_credentials_configured ? 
                        '<span class="badge bg-success">Configured</span>' : 
                        '<span class="badge bg-danger">Missing</span>'}
                </span>
            </div>
            <div class="info-row">
                <span class="info-label">Supported Formats:</span>
                <span class="info-value">${(data.configuration?.supported_formats || []).join(', ')}</span>
            </div>
        </div>
    `;
}

/**
 * Format relative time (e.g., "2 hours ago", "in 5 minutes")
 */
function formatRelativeTime(date) {
    const now = new Date();
    const diffMs = date - now;
    const diffSeconds = Math.floor(diffMs / 1000);
    const diffMinutes = Math.floor(diffSeconds / 60);
    const diffHours = Math.floor(diffMinutes / 60);
    const diffDays = Math.floor(diffHours / 24);
    
    if (Math.abs(diffDays) > 0) {
        return diffDays > 0 ? `in ${diffDays} day${diffDays > 1 ? 's' : ''}` : `${Math.abs(diffDays)} day${Math.abs(diffDays) > 1 ? 's' : ''} ago`;
    } else if (Math.abs(diffHours) > 0) {
        return diffHours > 0 ? `in ${diffHours} hour${diffHours > 1 ? 's' : ''}` : `${Math.abs(diffHours)} hour${Math.abs(diffHours) > 1 ? 's' : ''} ago`;
    } else if (Math.abs(diffMinutes) > 0) {
        return diffMinutes > 0 ? `in ${diffMinutes} minute${diffMinutes > 1 ? 's' : ''}` : `${Math.abs(diffMinutes)} minute${Math.abs(diffMinutes) > 1 ? 's' : ''} ago`;
    } else {
        return 'Just now';
    }
}

/**
 * Format timestamp for display
 */
function formatTimestamp(timestamp) {
    try {
        const date = new Date(timestamp);
        return date.toLocaleTimeString();
    } catch (error) {
        return timestamp;
    }
}

/**
 * Show notification
 */
function showNotification(message, type = 'info') {
    // Create notification element
    const notification = document.createElement('div');
    notification.className = `alert alert-${type} alert-dismissible fade show position-fixed`;
    notification.style.cssText = 'top: 20px; right: 20px; z-index: 9999; min-width: 300px;';
    
    const icon = type === 'success' ? 'fas fa-check-circle' :
                 type === 'danger' ? 'fas fa-exclamation-triangle' :
                 type === 'warning' ? 'fas fa-exclamation-circle' :
                 'fas fa-info-circle';
    
    notification.innerHTML = `
        <i class="${icon} me-2"></i>${escapeHtml(message)}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    document.body.appendChild(notification);
    
    // Auto-remove after 5 seconds
    setTimeout(() => {
        if (notification.parentElement) {
            notification.remove();
        }
    }, 5000);
}

/**
 * Escape HTML to prevent XSS
 */
function escapeHtml(unsafe) {
    return unsafe
         .replace(/&/g, "&amp;")
         .replace(/</g, "&lt;")
         .replace(/>/g, "&gt;")
         .replace(/"/g, "&quot;")
         .replace(/'/g, "&#039;");
}

/**
 * Handle keyboard shortcuts
 */
document.addEventListener('keydown', function(e) {
    // Ctrl+R or F5: Refresh dashboard
    if ((e.ctrlKey && e.key === 'r') || e.key === 'F5') {
        e.preventDefault();
        refreshDashboard();
    }
    
    // Ctrl+P: Trigger processing
    if (e.ctrlKey && e.key === 'p') {
        e.preventDefault();
        triggerProcessing();
    }
    
    // Ctrl+L: View logs
    if (e.ctrlKey && e.key === 'l') {
        e.preventDefault();
        viewLogs();
    }
});

/**
 * Handle window visibility change (pause updates when hidden)
 */
document.addEventListener('visibilitychange', function() {
    if (document.hidden) {
        // Pause auto-refresh when page is hidden
        if (statusUpdateInterval) {
            clearInterval(statusUpdateInterval);
            statusUpdateInterval = null;
        }
    } else {
        // Resume auto-refresh when page becomes visible
        if (!statusUpdateInterval) {
            statusUpdateInterval = setInterval(updateStatus, 30000);
        }
        // Update immediately when page becomes visible
        updateStatus();
    }
});

/**
 * Handle connection errors gracefully
 */
window.addEventListener('online', function() {
    showNotification('Connection restored', 'success');
    updateStatus();
});

window.addEventListener('offline', function() {
    showNotification('Connection lost - working offline', 'warning');
});

/**
 * Cleanup on page unload
 */
window.addEventListener('beforeunload', function() {
    if (statusUpdateInterval) {
        clearInterval(statusUpdateInterval);
    }
});
