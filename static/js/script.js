// static/js/script.js - Enhanced Version

// ========== GLOBAL VARIABLES ==========
let currentTheme = localStorage.getItem('theme') || 'light';
let notificationSocket = null;
let chartInstances = {};
let debounceTimer;

// ========== INITIALIZATION ==========
document.addEventListener('DOMContentLoaded', function() {
    console.log('📱 Smart Inventory System - Enhanced Script Loaded');
    
    // Initialize all modules
    initTheme();
    initNotifications();
    initDataTables();
    initCharts();
    initForms();
    initFilters();
    initSearch();
    initModals();
    initTooltips();
    initLoading();
    initKeyboardShortcuts();
    initWebSocket();
    
    // Update time
    updateTime();
    setInterval(updateTime, 1000);
    
    // Check for alerts
    checkAlerts();
});

// ========== THEME MANAGEMENT ==========
function initTheme() {
    const themeToggle = document.getElementById('themeToggle');
    const html = document.documentElement;
    
    // Set initial theme
    html.setAttribute('data-theme', currentTheme);
    updateThemeIcon();
    
    if (themeToggle) {
        themeToggle.addEventListener('click', toggleTheme);
    }
    
    // Listen for theme changes
    document.addEventListener('themeChanged', function(e) {
        console.log('Theme changed to:', e.detail.theme);
    });
}

function toggleTheme() {
    currentTheme = currentTheme === 'light' ? 'dark' : 'light';
    document.documentElement.setAttribute('data-theme', currentTheme);
    localStorage.setItem('theme', currentTheme);
    updateThemeIcon();
    
    // Dispatch custom event
    document.dispatchEvent(new CustomEvent('themeChanged', {
        detail: { theme: currentTheme }
    }));
}

function updateThemeIcon() {
    const themeToggle = document.getElementById('themeToggle');
    if (!themeToggle) return;
    
    const icon = themeToggle.querySelector('i');
    if (currentTheme === 'dark') {
        icon.className = 'fas fa-sun';
        themeToggle.title = 'Switch to Light Mode';
    } else {
        icon.className = 'fas fa-moon';
        themeToggle.title = 'Switch to Dark Mode';
    }
}

// ========== NOTIFICATIONS SYSTEM ==========
function initNotifications() {
    const notificationBell = document.getElementById('notificationBell');
    if (notificationBell) {
        notificationBell.addEventListener('click', function(e) {
            e.preventDefault();
            toggleNotificationPanel();
        });
    }
    
    // Poll for new notifications every 30 seconds
    setInterval(fetchNotifications, 30000);
    
    // Initial fetch
    fetchNotifications();
}

function fetchNotifications() {
    fetch('/api/notifications')
        .then(response => response.json())
        .then(data => {
            updateNotificationBadge(data.unread_count);
            updateNotificationList(data.alerts);
        })
        .catch(error => console.error('Error fetching notifications:', error));
}

function updateNotificationBadge(count) {
    const badge = document.querySelector('.notification-badge');
    if (!badge) return;
    
    if (count > 0) {
        badge.textContent = count;
        badge.style.display = 'inline-block';
        
        // Show desktop notification if count increased
        if (count > parseInt(badge.dataset.lastCount || 0) && Notification.permission === 'granted') {
            showDesktopNotification('New Alert', `You have ${count} unread notifications`);
        }
    } else {
        badge.style.display = 'none';
    }
    
    badge.dataset.lastCount = count;
}

function updateNotificationList(alerts) {
    const container = document.getElementById('notificationList');
    if (!container) return;
    
    if (alerts.length === 0) {
        container.innerHTML = `
            <div class="text-center p-3">
                <i class="fas fa-bell-slash fa-2x text-muted mb-2"></i>
                <p class="text-muted mb-0">No new notifications</p>
            </div>
        `;
        return;
    }
    
    container.innerHTML = alerts.map(alert => `
        <div class="notification-item ${alert.priority}" data-id="${alert.id}">
            <div class="d-flex align-items-start">
                <div class="notification-icon me-3">
                    <i class="fas fa-${getAlertIcon(alert.type)}"></i>
                </div>
                <div class="flex-grow-1">
                    <h6 class="mb-1">${alert.product_name}</h6>
                    <p class="mb-1 small">${alert.message}</p>
                    <small class="text-muted">${alert.created_at}</small>
                </div>
                <button class="btn btn-sm btn-link mark-read" data-id="${alert.id}">
                    <i class="fas fa-check"></i>
                </button>
            </div>
        </div>
    `).join('');
    
    // Add click handlers
    container.querySelectorAll('.mark-read').forEach(btn => {
        btn.addEventListener('click', function(e) {
            e.stopPropagation();
            const alertId = this.dataset.id;
            markNotificationRead(alertId);
        });
    });
    
    container.querySelectorAll('.notification-item').forEach(item => {
        item.addEventListener('click', function() {
            const alertId = this.dataset.id;
            // Navigate to alert or product page
            window.location.href = `/admin/alerts#${alertId}`;
        });
    });
}

function getAlertIcon(type) {
    const icons = {
        'low_stock': 'exclamation-triangle',
        'out_of_stock': 'times-circle',
        'expiry': 'calendar-times',
        'purchase': 'shopping-cart',
        'sale': 'dollar-sign',
        'default': 'bell'
    };
    return icons[type] || icons.default;
}

function markNotificationRead(alertId) {
    fetch(`/admin/alerts/mark-read/${alertId}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        }
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // Remove from UI
            const item = document.querySelector(`.notification-item[data-id="${alertId}"]`);
            if (item) item.remove();
            
            // Update badge
            fetchNotifications();
        }
    })
    .catch(error => console.error('Error marking notification read:', error));
}

function toggleNotificationPanel() {
    const panel = document.getElementById('notificationPanel');
    if (!panel) return;
    
    panel.classList.toggle('show');
    
    // Close when clicking outside
    if (panel.classList.contains('show')) {
        document.addEventListener('click', closeNotificationPanelOnClickOutside);
    } else {
        document.removeEventListener('click', closeNotificationPanelOnClickOutside);
    }
}

function closeNotificationPanelOnClickOutside(e) {
    const panel = document.getElementById('notificationPanel');
    const bell = document.getElementById('notificationBell');
    
    if (!panel.contains(e.target) && !bell.contains(e.target)) {
        panel.classList.remove('show');
        document.removeEventListener('click', closeNotificationPanelOnClickOutside);
    }
}

function requestNotificationPermission() {
    if ('Notification' in window && Notification.permission === 'default') {
        Notification.requestPermission().then(permission => {
            console.log('Notification permission:', permission);
        });
    }
}

function showDesktopNotification(title, body) {
    if ('Notification' in window && Notification.permission === 'granted') {
        new Notification(title, {
            body: body,
            icon: '/static/images/logo.png'
        });
    }
}

// ========== DATA TABLES ==========
function initDataTables() {
    const tables = document.querySelectorAll('.data-table');
    
    tables.forEach(table => {
        const headers = table.querySelectorAll('th[data-sort]');
        const searchInput = table.closest('.table-responsive')?.querySelector('.table-search');
        
        // Add sorting functionality
        headers.forEach(header => {
            header.style.cursor = 'pointer';
            header.addEventListener('click', function() {
                sortTable(table, this.dataset.sort, this.dataset.order || 'asc');
                this.dataset.order = this.dataset.order === 'asc' ? 'desc' : 'asc';
                
                // Update sort indicators
                headers.forEach(h => h.classList.remove('sorting', 'sorting-asc', 'sorting-desc'));
                this.classList.add('sorting', this.dataset.order === 'asc' ? 'sorting-asc' : 'sorting-desc');
            });
        });
        
        // Add search functionality
        if (searchInput) {
            searchInput.addEventListener('input', debounce(function(e) {
                filterTable(table, e.target.value);
            }, 300));
        }
        
        // Add export buttons
        const exportBtn = table.closest('.card')?.querySelector('.export-btn');
        if (exportBtn) {
            exportBtn.addEventListener('click', function() {
                exportTable(table, this.dataset.format);
            });
        }
    });
}

function sortTable(table, column, order) {
    const tbody = table.querySelector('tbody');
    const rows = Array.from(tbody.querySelectorAll('tr'));
    
    rows.sort((a, b) => {
        const aVal = a.querySelector(`td:nth-child(${column})`).textContent.trim();
        const bVal = b.querySelector(`td:nth-child(${column})`).textContent.trim();
        
        // Try to parse as numbers
        const aNum = parseFloat(aVal.replace(/[^0-9.-]+/g, ''));
        const bNum = parseFloat(bVal.replace(/[^0-9.-]+/g, ''));
        
        if (!isNaN(aNum) && !isNaN(bNum)) {
            return order === 'asc' ? aNum - bNum : bNum - aNum;
        }
        
        // Compare as strings
        return order === 'asc' 
            ? aVal.localeCompare(bVal)
            : bVal.localeCompare(aVal);
    });
    
    // Reorder rows
    rows.forEach(row => tbody.appendChild(row));
}

function filterTable(table, query) {
    const rows = table.querySelectorAll('tbody tr');
    const lowerQuery = query.toLowerCase();
    
    rows.forEach(row => {
        const text = row.textContent.toLowerCase();
        row.style.display = text.includes(lowerQuery) ? '' : 'none';
    });
}

function exportTable(table, format) {
    const headers = Array.from(table.querySelectorAll('th')).map(th => th.textContent.trim());
    const rows = Array.from(table.querySelectorAll('tbody tr')).map(row => 
        Array.from(row.querySelectorAll('td')).map(td => td.textContent.trim())
    );
    
    const data = [headers, ...rows];
    
    if (format === 'csv') {
        exportToCSV(data, 'table-export.csv');
    } else if (format === 'excel') {
        exportToExcel(data, 'table-export.xlsx');
    }
}

function exportToCSV(data, filename) {
    const csvContent = data.map(row => 
        row.map(cell => `"${cell.replace(/"/g, '""')}"`).join(',')
    ).join('\n');
    
    const blob = new Blob([csvContent], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

// ========== CHARTS ==========
function initCharts() {
    const chartContainers = document.querySelectorAll('.chart-container');
    
    chartContainers.forEach(container => {
        const canvas = container.querySelector('canvas');
        if (!canvas) return;
        
        const chartType = canvas.dataset.chart || 'bar';
        const endpoint = canvas.dataset.endpoint;
        
        if (endpoint) {
            fetchChartData(endpoint).then(data => {
                renderChart(canvas, chartType, data);
            });
        } else {
            // Use data attributes
            const labels = JSON.parse(canvas.dataset.labels || '[]');
            const datasets = JSON.parse(canvas.dataset.datasets || '[]');
            renderChart(canvas, chartType, { labels, datasets });
        }
    });
}

function fetchChartData(endpoint) {
    return fetch(endpoint)
        .then(response => response.json())
        .catch(error => {
            console.error('Error fetching chart data:', error);
            return { labels: [], datasets: [] };
        });
}

function renderChart(canvas, type, data) {
    const ctx = canvas.getContext('2d');
    const chartId = canvas.id;
    
    // Destroy existing chart
    if (chartInstances[chartId]) {
        chartInstances[chartId].destroy();
    }
    
    // Create new chart
    chartInstances[chartId] = new Chart(ctx, {
        type: type,
        data: {
            labels: data.labels || [],
            datasets: data.datasets || []
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'top',
                    labels: {
                        color: getComputedStyle(document.documentElement).getPropertyValue('--dark-color'),
                        font: {
                            size: 12
                        }
                    }
                },
                tooltip: {
                    backgroundColor: 'rgba(0, 0, 0, 0.7)',
                    titleColor: '#fff',
                    bodyColor: '#fff',
                    padding: 10,
                    cornerRadius: 4
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    grid: {
                        color: 'rgba(0, 0, 0, 0.1)'
                    },
                    ticks: {
                        color: getComputedStyle(document.documentElement).getPropertyValue('--gray-color')
                    }
                },
                x: {
                    grid: {
                        color: 'rgba(0, 0, 0, 0.1)'
                    },
                    ticks: {
                        color: getComputedStyle(document.documentElement).getPropertyValue('--gray-color')
                    }
                }
            }
        }
    });
}

// ========== FORM HANDLING ==========
function initForms() {
    // Real-time validation
    const forms = document.querySelectorAll('form[data-validate]');
    forms.forEach(form => {
        form.addEventListener('submit', validateForm);
        
        // Real-time validation for inputs
        const inputs = form.querySelectorAll('input[data-validate], select[data-validate], textarea[data-validate]');
        inputs.forEach(input => {
            input.addEventListener('blur', validateField);
            input.addEventListener('input', clearFieldError);
        });
    });
    
    // Auto-generate SKU
    const skuInput = document.getElementById('sku');
    const generateSkuBtn = document.getElementById('generateSku');
    const categorySelect = document.getElementById('category');
    
    if (generateSkuBtn && skuInput) {
        generateSkuBtn.addEventListener('click', function() {
            const category = categorySelect?.value || '';
            generateUniqueSku(category).then(sku => {
                skuInput.value = sku;
            });
        });
    }
    
    // Auto-calculate total
    const quantityInput = document.querySelector('[name="quantity"]');
    const priceInput = document.querySelector('[name="price"]');
    const totalInput = document.querySelector('[name="total"]');
    
    if (quantityInput && priceInput && totalInput) {
        const calculateTotal = () => {
            const quantity = parseFloat(quantityInput.value) || 0;
            const price = parseFloat(priceInput.value) || 0;
            totalInput.value = (quantity * price).toFixed(2);
        };
        
        quantityInput.addEventListener('input', calculateTotal);
        priceInput.addEventListener('input', calculateTotal);
    }
}

function validateForm(e) {
    const form = e.target;
    const inputs = form.querySelectorAll('[required], [data-validate]');
    let isValid = true;
    let firstInvalid = null;
    
    inputs.forEach(input => {
        if (!validateField({ target: input })) {
            isValid = false;
            if (!firstInvalid) firstInvalid = input;
        }
    });
    
    if (!isValid) {
        e.preventDefault();
        e.stopPropagation();
        
        if (firstInvalid) {
            firstInvalid.scrollIntoView({ behavior: 'smooth', block: 'center' });
            firstInvalid.focus();
        }
        
        showToast('Please fix the errors in the form', 'danger');
        return false;
    }
    
    // Show loading
    showLoading();
    return true;
}

function validateField(e) {
    const input = e.target;
    const value = input.value.trim();
    const rules = input.dataset.validate ? input.dataset.validate.split(' ') : [];
    let isValid = true;
    let message = '';
    
    // Check required
    if (input.required && !value) {
        isValid = false;
        message = 'This field is required';
    }
    
    // Check email
    if (isValid && rules.includes('email') && value) {
        const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        if (!emailRegex.test(value)) {
            isValid = false;
            message = 'Please enter a valid email address';
        }
    }
    
    // Check number
    if (isValid && rules.includes('number') && value) {
        if (isNaN(parseFloat(value))) {
            isValid = false;
            message = 'Please enter a valid number';
        }
    }
    
    // Check min length
    if (isValid && rules.includes('min') && value) {
        const min = parseInt(input.dataset.min) || 0;
        if (value.length < min) {
            isValid = false;
            message = `Minimum ${min} characters required`;
        }
    }
    
    // Check max length
    if (isValid && rules.includes('max') && value) {
        const max = parseInt(input.dataset.max) || 255;
        if (value.length > max) {
            isValid = false;
            message = `Maximum ${max} characters allowed`;
        }
    }
    
    // Update UI
    if (isValid) {
        clearFieldError({ target: input });
    } else {
        showFieldError(input, message);
    }
    
    return isValid;
}

function showFieldError(input, message) {
    input.classList.add('is-invalid');
    
    let feedback = input.nextElementSibling;
    if (!feedback || !feedback.classList.contains('invalid-feedback')) {
        feedback = document.createElement('div');
        feedback.className = 'invalid-feedback';
        input.parentNode.appendChild(feedback);
    }
    
    feedback.textContent = message;
    feedback.style.display = 'block';
}

function clearFieldError(e) {
    const input = e.target;
    input.classList.remove('is-invalid');
    
    const feedback = input.nextElementSibling;
    if (feedback && feedback.classList.contains('invalid-feedback')) {
        feedback.style.display = 'none';
    }
}

async function generateUniqueSku(category) {
    try {
        const response = await fetch('/api/generate-sku', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ category })
        });
        
        if (!response.ok) throw new Error('Failed to generate SKU');
        
        const data = await response.json();
        return data.sku;
    } catch (error) {
        console.error('Error generating SKU:', error);
        // Fallback: generate client-side SKU
        const timestamp = Date.now().toString(36).toUpperCase();
        const random = Math.random().toString(36).substr(2, 6).toUpperCase();
        const prefix = category ? category.substr(0, 3).toUpperCase() : 'GEN';
        return `${prefix}-${timestamp}-${random}`;
    }
}

// ========== FILTERS & SEARCH ==========
function initFilters() {
    const filterForms = document.querySelectorAll('.filter-form');
    
    filterForms.forEach(form => {
        const inputs = form.querySelectorAll('input, select, textarea');
        const applyBtn = form.querySelector('.apply-filters');
        const resetBtn = form.querySelector('.reset-filters');
        
        // Debounce filter application
        inputs.forEach(input => {
            if (input.type !== 'submit' && input.type !== 'button') {
                input.addEventListener('input', debounce(() => {
                    if (applyBtn) applyBtn.click();
                }, 500));
            }
        });
        
        // Reset filters
        if (resetBtn) {
            resetBtn.addEventListener('click', function(e) {
                e.preventDefault();
                form.reset();
                if (applyBtn) applyBtn.click();
            });
        }
        
        // Date range picker
        const dateInputs = form.querySelectorAll('.date-picker');
        dateInputs.forEach(input => {
            // Add flatpickr if available
            if (typeof flatpickr !== 'undefined') {
                flatpickr(input, {
                    dateFormat: 'Y-m-d',
                    allowInput: true
                });
            }
        });
    });
}

function initSearch() {
    const searchInputs = document.querySelectorAll('.global-search');
    
    searchInputs.forEach(input => {
        const container = input.closest('.search-container');
        const resultsContainer = container?.querySelector('.search-results');
        
        if (!resultsContainer) return;
        
        input.addEventListener('input', debounce(async function(e) {
            const query = e.target.value.trim();
            
            if (query.length < 2) {
                resultsContainer.style.display = 'none';
                return;
            }
            
            try {
                const response = await fetch(`/api/search?q=${encodeURIComponent(query)}`);
                const results = await response.json();
                
                displaySearchResults(resultsContainer, results);
            } catch (error) {
                console.error('Search error:', error);
            }
        }, 300));
        
        // Close results when clicking outside
        document.addEventListener('click', function(e) {
            if (!container.contains(e.target)) {
                resultsContainer.style.display = 'none';
            }
        });
    });
}

function displaySearchResults(container, results) {
    if (!results || results.length === 0) {
        container.innerHTML = '<div class="p-3 text-center text-muted">No results found</div>';
        container.style.display = 'block';
        return;
    }
    
    const html = results.map(result => `
        <a href="${result.url || '#'}" class="search-result-item">
            <div class="d-flex align-items-center">
                <div class="search-result-icon me-3">
                    <i class="fas fa-${result.icon || 'search'}"></i>
                </div>
                <div class="flex-grow-1">
                    <h6 class="mb-1">${result.title}</h6>
                    ${result.subtitle ? `<p class="text-muted small mb-0">${result.subtitle}</p>` : ''}
                </div>
                ${result.badge ? `<span class="badge ${result.badge_class}">${result.badge}</span>` : ''}
            </div>
        </a>
    `).join('');
    
    container.innerHTML = html;
    container.style.display = 'block';
}

// ========== MODALS ==========
function initModals() {
    // Confirmation modals
    const confirmButtons = document.querySelectorAll('[data-confirm]');
    
    confirmButtons.forEach(button => {
        button.addEventListener('click', function(e) {
            if (!this.dataset.confirm) return;
            
            e.preventDefault();
            const message = this.dataset.confirm;
            const action = this.dataset.action || this.href;
            const method = this.dataset.method || 'GET';
            
            showConfirmationModal(message, () => {
                if (method === 'GET') {
                    window.location.href = action;
                } else {
                    // Submit form
                    const form = document.createElement('form');
                    form.method = method;
                    form.action = action;
                    document.body.appendChild(form);
                    form.submit();
                }
            });
        });
    });
    
    // Dynamic modal loading
    const modalLinks = document.querySelectorAll('[data-modal]');
    
    modalLinks.forEach(link => {
        link.addEventListener('click', async function(e) {
            e.preventDefault();
            
            const url = this.dataset.url || this.href;
            const size = this.dataset.size || '';
            const title = this.dataset.title || '';
            
            try {
                showLoading();
                const response = await fetch(url);
                const html = await response.text();
                
                showModal(html, size, title);
            } catch (error) {
                console.error('Error loading modal:', error);
                showToast('Failed to load content', 'danger');
            } finally {
                hideLoading();
            }
        });
    });
}

function showConfirmationModal(message, callback) {
    const modalHtml = `
        <div class="modal fade" id="confirmationModal" tabindex="-1">
            <div class="modal-dialog">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">
                            <i class="fas fa-exclamation-triangle me-2 text-warning"></i>
                            Confirm Action
                        </h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    <div class="modal-body">
                        <p>${message}</p>
                        <p class="text-muted small">This action cannot be undone.</p>
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Cancel</button>
                        <button type="button" class="btn btn-danger" id="confirmAction">Confirm</button>
                    </div>
                </div>
            </div>
        </div>
    `;
    
    // Remove existing modal
    const existingModal = document.getElementById('confirmationModal');
    if (existingModal) existingModal.remove();
    
    // Add new modal
    document.body.insertAdjacentHTML('beforeend', modalHtml);
    
    // Show modal
    const modal = new bootstrap.Modal(document.getElementById('confirmationModal'));
    modal.show();
    
    // Handle confirmation
    document.getElementById('confirmAction').addEventListener('click', function() {
        modal.hide();
        callback();
    });
    
    // Cleanup after hide
    document.getElementById('confirmationModal').addEventListener('hidden.bs.modal', function() {
        this.remove();
    });
}

function showModal(content, size = '', title = '') {
    const modalId = 'dynamicModal';
    
    // Remove existing modal
    const existingModal = document.getElementById(modalId);
    if (existingModal) existingModal.remove();
    
    // Create modal HTML
    const modalHtml = `
        <div class="modal fade" id="${modalId}" tabindex="-1">
            <div class="modal-dialog ${size}">
                <div class="modal-content">
                    ${title ? `
                    <div class="modal-header">
                        <h5 class="modal-title">${title}</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    ` : ''}
                    <div class="modal-body">
                        ${content}
                    </div>
                </div>
            </div>
        </div>
    `;
    
    // Add to DOM
    document.body.insertAdjacentHTML('beforeend', modalHtml);
    
    // Show modal
    const modal = new bootstrap.Modal(document.getElementById(modalId));
    modal.show();
    
    // Cleanup after hide
    document.getElementById(modalId).addEventListener('hidden.bs.modal', function() {
        this.remove();
    });
}

// ========== TOOLTIPS & POPOVERS ==========
function initTooltips() {
    // Initialize Bootstrap tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
    
    // Initialize Bootstrap popovers
    const popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
    popoverTriggerList.map(function (popoverTriggerEl) {
        return new bootstrap.Popover(popoverTriggerEl);
    });
}

// ========== LOADING INDICATORS ==========
function initLoading() {
    // Add loading overlay
    const loadingOverlay = document.createElement('div');
    loadingOverlay.className = 'loading-overlay';
    loadingOverlay.innerHTML = '<div class="spinner"></div>';
    document.body.appendChild(loadingOverlay);
}

function showLoading(message = '') {
    const overlay = document.querySelector('.loading-overlay');
    if (!overlay) return;
    
    if (message) {
        overlay.innerHTML = `
            <div class="text-center">
                <div class="spinner mb-3"></div>
                <p class="text-white">${message}</p>
            </div>
        `;
    }
    
    overlay.classList.add('active');
}

function hideLoading() {
    const overlay = document.querySelector('.loading-overlay');
    if (overlay) {
        overlay.classList.remove('active');
    }
}

// ========== KEYBOARD SHORTCUTS ==========
function initKeyboardShortcuts() {
    document.addEventListener('keydown', function(e) {
        // Don't trigger shortcuts when typing in inputs
        if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.isContentEditable) {
            return;
        }
        
        // Ctrl/Cmd + K for search
        if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
            e.preventDefault();
            const searchInput = document.querySelector('.global-search');
            if (searchInput) searchInput.focus();
        }
        
        // Ctrl/Cmd + N for new
        if ((e.ctrlKey || e.metaKey) && e.key === 'n') {
            e.preventDefault();
            const newBtn = document.querySelector('.btn-primary[href*="add"], .btn-primary[href*="new"]');
            if (newBtn) newBtn.click();
        }
        
        // Escape to close modals
        if (e.key === 'Escape') {
            const openModal = document.querySelector('.modal.show');
            if (openModal) {
                const modal = bootstrap.Modal.getInstance(openModal);
                if (modal) modal.hide();
            }
        }
        
        // T for theme toggle
        if (e.key === 't' && e.altKey) {
            e.preventDefault();
            toggleTheme();
        }
    });
}

// ========== WEBSOCKET (REAL-TIME UPDATES) ==========
function initWebSocket() {
    if (!('WebSocket' in window)) return;
    
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws`;
    
    try {
        notificationSocket = new WebSocket(wsUrl);
        
        notificationSocket.onopen = function() {
            console.log('WebSocket connection established');
        };
        
        notificationSocket.onmessage = function(event) {
            const data = JSON.parse(event.data);
            handleWebSocketMessage(data);
        };
        
        notificationSocket.onclose = function() {
            console.log('WebSocket connection closed');
            // Attempt to reconnect after 5 seconds
            setTimeout(initWebSocket, 5000);
        };
        
        notificationSocket.onerror = function(error) {
            console.error('WebSocket error:', error);
        };
    } catch (error) {
        console.error('Failed to establish WebSocket connection:', error);
    }
}

function handleWebSocketMessage(data) {
    switch (data.type) {
        case 'notification':
            showToast(data.message, data.level || 'info');
            fetchNotifications(); // Refresh notification count
            break;
            
        case 'stock_update':
            updateStockDisplay(data.product_id, data.quantity);
            break;
            
        case 'alert':
            showAlertNotification(data.alert);
            break;
            
        case 'user_activity':
            // Update online users list if needed
            break;
    }
}

function updateStockDisplay(productId, quantity) {
    const stockElement = document.querySelector(`[data-product="${productId}"] .stock-quantity`);
    if (stockElement) {
        stockElement.textContent = quantity;
        
        // Animate update
        stockElement.classList.add('updating');
        setTimeout(() => {
            stockElement.classList.remove('updating');
        }, 500);
    }
}

function showAlertNotification(alert) {
    const notification = new Notification('Inventory Alert', {
        body: alert.message,
        icon: '/static/images/alert.png'
    });
    
    notification.onclick = function() {
        window.focus();
        window.location.href = `/admin/alerts#${alert.id}`;
    };
}

// ========== UTILITY FUNCTIONS ==========
function debounce(func, wait) {
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(debounceTimer);
            func(...args);
        };
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(later, wait);
    };
}

function showToast(message, type = 'info') {
    // Check if Bootstrap toast is available
    if (typeof bootstrap !== 'undefined' && bootstrap.Toast) {
        const toastHtml = `
            <div class="toast align-items-center text-white bg-${type} border-0" role="alert">
                <div class="d-flex">
                    <div class="toast-body">
                        <i class="fas fa-${getToastIcon(type)} me-2"></i>
                        ${message}
                    </div>
                    <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
                </div>
            </div>
        `;
        
        const container = document.querySelector('.toast-container');
        if (!container) {
            const newContainer = document.createElement('div');
            newContainer.className = 'toast-container position-fixed top-0 end-0 p-3';
            document.body.appendChild(newContainer);
        }
        
        document.querySelector('.toast-container').insertAdjacentHTML('beforeend', toastHtml);
        
        const toastEl = document.querySelector('.toast-container .toast:last-child');
        const toast = new bootstrap.Toast(toastEl, { autohide: true, delay: 5000 });
        toast.show();
        
        // Remove after hide
        toastEl.addEventListener('hidden.bs.toast', function() {
            this.remove();
        });
    } else {
        // Fallback to alert
        alert(message);
    }
}

function getToastIcon(type) {
    const icons = {
        'success': 'check-circle',
        'danger': 'exclamation-circle',
        'warning': 'exclamation-triangle',
        'info': 'info-circle',
        'primary': 'bell'
    };
    return icons[type] || 'info-circle';
}

function updateTime() {
    const timeElements = document.querySelectorAll('.current-time, .live-time');
    const now = new Date();
    
    timeElements.forEach(element => {
        if (element.classList.contains('current-time')) {
            element.textContent = now.toLocaleTimeString([], { 
                hour: '2-digit', 
                minute: '2-digit',
                second: '2-digit'
            });
        } else {
            element.textContent = now.toLocaleTimeString();
        }
    });
}

function checkAlerts() {
    // Check for low stock alerts on page load
    const lowStockItems = document.querySelectorAll('.low-stock-alert');
    if (lowStockItems.length > 0) {
        showToast(`You have ${lowStockItems.length} low stock items`, 'warning');
    }
}

// ========== EXPORT FUNCTIONS ==========
async function exportToExcel(data, filename) {
    try {
        // Load xlsx library dynamically
        const XLSX = await import('https://cdn.sheetjs.com/xlsx-0.19.3/package/xlsx.mjs');
        
        const ws = XLSX.utils.json_to_sheet(data);
        const wb = XLSX.utils.book_new();
        XLSX.utils.book_append_sheet(wb, ws, "Sheet1");
        XLSX.writeFile(wb, filename);
    } catch (error) {
        console.error('Error exporting to Excel:', error);
        showToast('Failed to export to Excel', 'danger');
        // Fallback to CSV
        exportToCSV(data, filename.replace('.xlsx', '.csv'));
    }
}

// ========== EVENT LISTENERS FOR DYNAMIC CONTENT ==========
document.addEventListener('ajaxComplete', function(e) {
    // Reinitialize components after AJAX content load
    initDataTables();
    initCharts();
    initTooltips();
});

// Custom event for AJAX completion
function triggerAjaxComplete() {
    document.dispatchEvent(new Event('ajaxComplete'));
}

// ========== EXPORT FOR GLOBAL USAGE ==========
window.InventorySystem = {
    showLoading,
    hideLoading,
    showToast,
    showConfirmationModal,
    debounce,
    updateTime,
    toggleTheme
};

// Export for module usage if needed
if (typeof module !== 'undefined' && module.exports) {
    module.exports = window.InventorySystem;
}