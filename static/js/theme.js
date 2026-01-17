// FINAL theme.js - Enhanced version
console.log('🎯 Theme.js loaded');

(function() {
    'use strict';
    
    // Wait for DOM
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initTheme);
    } else {
        setTimeout(initTheme, 100);
    }
    
    function initTheme() {
        console.log('🚀 Initializing theme system...');
        
        // Get all toggle buttons
        const themeToggle = document.getElementById('themeToggle');
        const themeToggleMobile = document.getElementById('themeToggleMobile');
        const themeToggleMobileMenu = document.getElementById('themeToggleMobileMenu');
        
        if (!themeToggle && !themeToggleMobile && !themeToggleMobileMenu) {
            console.error('❌ ERROR: No theme toggle buttons found!');
            return;
        }
        
        const html = document.documentElement;
        const icon = document.getElementById('themeIcon');
        const text = document.getElementById('themeText');
        const mobileIcon = document.getElementById('themeIconMobile');
        const mobileMenuIcon = document.getElementById('themeIconMobileMenu');
        const mobileMenuText = document.getElementById('themeTextMobileMenu');
        
        // Get current theme
        function getCurrentTheme() {
            // Check localStorage
            const saved = localStorage.getItem('inventory-theme');
            if (saved === 'dark' || saved === 'light') {
                return saved;
            }
            
            // Check system preference
            const systemPrefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
            return systemPrefersDark ? 'dark' : 'light';
        }
        
        // Apply theme
        function applyTheme(theme) {
            console.log('🎨 Applying theme:', theme);
            
            // 1. Set HTML attribute
            html.setAttribute('data-theme', theme);
            
            // 2. Save to localStorage
            localStorage.setItem('inventory-theme', theme);
            
            // 3. Update all UI elements
            updateAllUI(theme);
            
            // 4. Update meta theme color
            updateMetaTheme(theme);
            
            // 5. Dispatch event for other scripts
            dispatchThemeChange(theme);
            
            console.log('✅ Theme applied successfully!');
        }
        
        // Update all UI elements
        function updateAllUI(theme) {
            // Update icons
            const icons = [
                { el: icon, darkClass: 'fas fa-sun text-yellow-400', lightClass: 'fas fa-moon' },
                { el: mobileIcon, darkClass: 'fas fa-sun text-xl text-yellow-400', lightClass: 'fas fa-moon text-xl' },
                { el: mobileMenuIcon, darkClass: 'fas fa-sun mr-2 text-yellow-400', lightClass: 'fas fa-moon mr-2' }
            ];
            
            icons.forEach(item => {
                if (item.el) {
                    item.el.className = theme === 'dark' ? item.darkClass : item.lightClass;
                }
            });
            
            // Update text
            if (text) text.textContent = theme === 'dark' ? 'Light Mode' : 'Dark Mode';
            if (mobileMenuText) mobileMenuText.textContent = theme === 'dark' ? 'Light Mode' : 'Dark Mode';
            
            // Update button styles
            const buttons = [
                { 
                    el: themeToggle, 
                    darkClasses: ['border-gray-600', 'dark:border-gray-600', 'bg-dark-light', 'dark:bg-dark-light', 'text-gray-300', 'dark:text-gray-300', 'hover:bg-dark-lighter', 'dark:hover:bg-dark-lighter'], 
                    lightClasses: ['border-gray-300', 'bg-white', 'text-gray-700', 'hover:bg-gray-50']
                }
            ];
            
            buttons.forEach(button => {
                if (button.el) {
                    if (theme === 'dark') {
                        button.el.classList.remove(...button.lightClasses);
                        button.el.classList.add(...button.darkClasses);
                    } else {
                        button.el.classList.remove(...button.darkClasses);
                        button.el.classList.add(...button.lightClasses);
                    }
                }
            });
        }
        
        // Update meta theme color
        function updateMetaTheme(theme) {
            let metaTheme = document.querySelector('meta[name="theme-color"]');
            if (!metaTheme) {
                metaTheme = document.createElement('meta');
                metaTheme.name = 'theme-color';
                document.head.appendChild(metaTheme);
            }
            metaTheme.content = theme === 'dark' ? '#1a1a2e' : '#4361ee';
        }
        
        // Dispatch theme change event
        function dispatchThemeChange(theme) {
            setTimeout(() => {
                const event = new CustomEvent('themeChanged', {
                    detail: { theme: theme }
                });
                document.dispatchEvent(event);
            }, 10);
            
            // Add body class for animations
            document.body.classList.add('theme-changing');
            setTimeout(() => {
                document.body.classList.remove('theme-changing');
            }, 300);
        }
        
        // Toggle theme
        function toggleTheme() {
            const current = html.getAttribute('data-theme') || 'light';
            const newTheme = current === 'dark' ? 'light' : 'dark';
            console.log('🔄 Toggling:', current, '→', newTheme);
            applyTheme(newTheme);
        }
        
        // Add click events to all toggle buttons
        function addClickEvents() {
            const buttons = [themeToggle, themeToggleMobile, themeToggleMobileMenu];
            buttons.forEach(btn => {
                if (btn) {
                    btn.addEventListener('click', toggleTheme);
                }
            });
        }
        
        // Initialize
        const initialTheme = getCurrentTheme();
        console.log('📊 Initial theme:', initialTheme);
        applyTheme(initialTheme);
        addClickEvents();
        
        // Listen for system theme changes
        const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
        mediaQuery.addEventListener('change', (e) => {
            // Only follow system if user hasn't made a choice
            if (!localStorage.getItem('inventory-theme')) {
                console.log('🖥️ System theme changed to:', e.matches ? 'dark' : 'light');
                applyTheme(e.matches ? 'dark' : 'light');
            }
        });
        
        // Sync across tabs
        window.addEventListener('storage', function(e) {
            if (e.key === 'inventory-theme' && e.newValue) {
                console.log('📡 Theme changed in another tab:', e.newValue);
                applyTheme(e.newValue);
            }
        });
        
        // Expose for debugging
        window.themeManager = {
            get: () => html.getAttribute('data-theme'),
            set: applyTheme,
            toggle: toggleTheme,
            info: () => {
                console.log('=== THEME MANAGER INFO ===');
                console.log('Current theme:', html.getAttribute('data-theme'));
                console.log('Saved theme:', localStorage.getItem('inventory-theme'));
                console.log('System prefers dark:', window.matchMedia('(prefers-color-scheme: dark)').matches);
                console.log('Toggle buttons:', { themeToggle, themeToggleMobile, themeToggleMobileMenu });
            },
            reset: () => {
                localStorage.removeItem('inventory-theme');
                const systemTheme = window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
                applyTheme(systemTheme);
                console.log('♻️ Theme reset to system preference');
            }
        };
        
        console.log('🎉 Theme system ready!');
        console.log('💡 Try: themeManager.info() in console');
    }
})();