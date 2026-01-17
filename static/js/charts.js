// static/js/charts.js - Chart-specific functionality

class InventoryCharts {
    constructor() {
        this.charts = new Map();
        this.defaultColors = [
            '#4361ee', '#3a0ca3', '#4cc9f0', '#4895ef', 
            '#f72585', '#b5179e', '#f8961e', '#f3722c',
            '#7209b7', '#560bad', '#4ade80', '#22c55e'
        ];
    }
    
    init() {
        this.renderDashboardCharts();
        this.setupChartUpdates();
    }
    
    renderDashboardCharts() {
        // Inventory Value by Category
        this.renderCategoryValueChart();
        
        // Stock Status Distribution
        this.renderStockStatusChart();
        
        // Monthly Sales Trend
        this.renderSalesTrendChart();
        
        // Top Products
        this.renderTopProductsChart();
    }
    
    async renderCategoryValueChart() {
        const canvas = document.getElementById('categoryValueChart');
        if (!canvas) return;
        
        try {
            const response = await fetch('/api/charts/category-value');
            const data = await response.json();
            
            this.createDoughnutChart(canvas, {
                labels: data.labels,
                datasets: [{
                    data: data.values,
                    backgroundColor: this.defaultColors.slice(0, data.labels.length),
                    borderWidth: 2,
                    borderColor: '#fff'
                }]
            }, {
                plugins: {
                    legend: {
                        position: 'right'
                    },
                    tooltip: {
                        callbacks: {
                            label: function(context) {
                                const label = context.label || '';
                                const value = context.raw || 0;
                                const total = context.chart.data.datasets[0].data.reduce((a, b) => a + b, 0);
                                const percentage = Math.round((value / total) * 100);
                                return `${label}: $${value.toFixed(2)} (${percentage}%)`;
                            }
                        }
                    }
                }
            });
        } catch (error) {
            console.error('Error loading category value chart:', error);
        }
    }
    
    async renderStockStatusChart() {
        const canvas = document.getElementById('stockStatusChart');
        if (!canvas) return;
        
        try {
            const response = await fetch('/api/charts/stock-status');
            const data = await response.json();
            
            this.createPieChart(canvas, {
                labels: ['In Stock', 'Low Stock', 'Out of Stock'],
                datasets: [{
                    data: [data.in_stock, data.low_stock, data.out_of_stock],
                    backgroundColor: ['#4cc9f0', '#f8961e', '#f72585'],
                    borderWidth: 2,
                    borderColor: '#fff'
                }]
            });
        } catch (error) {
            console.error('Error loading stock status chart:', error);
        }
    }
    
    async renderSalesTrendChart() {
        const canvas = document.getElementById('salesTrendChart');
        if (!canvas) return;
        
        try {
            const response = await fetch('/api/charts/sales-trend');
            const data = await response.json();
            
            this.createLineChart(canvas, {
                labels: data.labels,
                datasets: [{
                    label: 'Sales ($)',
                    data: data.values,
                    borderColor: '#4361ee',
                    backgroundColor: 'rgba(67, 97, 238, 0.1)',
                    fill: true,
                    tension: 0.4
                }]
            }, {
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            callback: function(value) {
                                return '$' + value;
                            }
                        }
                    }
                }
            });
        } catch (error) {
            console.error('Error loading sales trend chart:', error);
        }
    }
    
    async renderTopProductsChart() {
        const canvas = document.getElementById('topProductsChart');
        if (!canvas) return;
        
        try {
            const response = await fetch('/api/charts/top-products');
            const data = await response.json();
            
            this.createBarChart(canvas, {
                labels: data.labels,
                datasets: [{
                    label: 'Quantity Sold',
                    data: data.values,
                    backgroundColor: this.defaultColors.slice(0, data.labels.length),
                    borderRadius: 8
                }]
            });
        } catch (error) {
            console.error('Error loading top products chart:', error);
        }
    }
    
    createDoughnutChart(canvas, data, options = {}) {
        return this.createChart(canvas, 'doughnut', data, options);
    }
    
    createPieChart(canvas, data, options = {}) {
        return this.createChart(canvas, 'pie', data, options);
    }
    
    createLineChart(canvas, data, options = {}) {
        return this.createChart(canvas, 'line', data, options);
    }
    
    createBarChart(canvas, data, options = {}) {
        return this.createChart(canvas, 'bar', data, options);
    }
    
    createChart(canvas, type, data, options = {}) {
        // Destroy existing chart if it exists
        if (this.charts.has(canvas.id)) {
            this.charts.get(canvas.id).destroy();
        }
        
        const defaultOptions = {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'top',
                },
                tooltip: {
                    backgroundColor: 'rgba(0, 0, 0, 0.8)',
                    titleColor: '#fff',
                    bodyColor: '#fff',
                    padding: 12,
                    cornerRadius: 6,
                    displayColors: true
                }
            },
            animation: {
                duration: 1000,
                easing: 'easeOutQuart'
            }
        };
        
        const mergedOptions = this.deepMerge(defaultOptions, options);
        
        const chart = new Chart(canvas.getContext('2d'), {
            type: type,
            data: data,
            options: mergedOptions
        });
        
        this.charts.set(canvas.id, chart);
        return chart;
    }
    
    deepMerge(target, source) {
        const output = Object.assign({}, target);
        if (this.isObject(target) && this.isObject(source)) {
            Object.keys(source).forEach(key => {
                if (this.isObject(source[key])) {
                    if (!(key in target))
                        Object.assign(output, { [key]: source[key] });
                    else
                        output[key] = this.deepMerge(target[key], source[key]);
                } else {
                    Object.assign(output, { [key]: source[key] });
                }
            });
        }
        return output;
    }
    
    isObject(item) {
        return (item && typeof item === 'object' && !Array.isArray(item));
    }
    
    setupChartUpdates() {
        // Auto-refresh charts every 5 minutes
        setInterval(() => {
            this.renderDashboardCharts();
        }, 5 * 60 * 1000);
        
        // Listen for data updates via WebSocket or events
        document.addEventListener('stockUpdated', () => {
            this.renderDashboardCharts();
        });
        
        document.addEventListener('productAdded', () => {
            this.renderDashboardCharts();
        });
    }
    
    exportChart(chartId, format = 'png') {
        const chart = this.charts.get(chartId);
        if (!chart) return;
        
        const canvas = document.getElementById(chartId);
        const link = document.createElement('a');
        
        if (format === 'png') {
            link.href = canvas.toDataURL('image/png');
            link.download = `${chartId}.png`;
        } else if (format === 'jpeg') {
            link.href = canvas.toDataURL('image/jpeg');
            link.download = `${chartId}.jpg`;
        } else if (format === 'svg') {
            // SVG export would require additional libraries
            console.warn('SVG export not implemented');
            return;
        }
        
        link.click();
    }
    
    printChart(chartId) {
        const chart = this.charts.get(chartId);
        if (!chart) return;
        
        const canvas = document.getElementById(chartId);
        const win = window.open('');
        win.document.write(`
            <html>
                <head>
                    <title>Chart Print</title>
                    <style>
                        body { margin: 0; padding: 20px; }
                        img { max-width: 100%; height: auto; }
                    </style>
                </head>
                <body>
                    <img src="${canvas.toDataURL('image/png')}" />
                </body>
            </html>
        `);
        win.document.close();
        win.print();
    }
}

// Initialize charts when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    const inventoryCharts = new InventoryCharts();
    inventoryCharts.init();
    
    // Make available globally
    window.InventoryCharts = inventoryCharts;
});