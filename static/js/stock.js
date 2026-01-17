// ========== STOCK MANAGEMENT ==========
function initStockHandlers() {
    // Handle stock update forms
    const stockForms = document.querySelectorAll('.stock-update-form');
    
    stockForms.forEach(form => {
        form.addEventListener('submit', async function(e) {
            e.preventDefault();
            
            const productId = this.dataset.productId;
            const formData = new FormData(this);
            const data = Object.fromEntries(formData);
            
            try {
                await updateStock(productId, data);
            } catch (error) {
                console.error('Stock update failed:', error);
            }
        });
    });
    
    // Quick stock update buttons
    const quickUpdateBtns = document.querySelectorAll('.quick-update-stock');
    
    quickUpdateBtns.forEach(btn => {
        btn.addEventListener('click', function() {
            const productId = this.dataset.productId;
            const quantity = this.dataset.quantity;
            const type = this.dataset.type || 'adjustment';
            
            showQuickUpdateModal(productId, quantity, type);
        });
    });
}

async function updateStock(productId, data) {
    // Get JWT token from localStorage or meta tag
    const token = getJwtToken();
    
    if (!token) {
        showToast('Please login again', 'danger');
        window.location.href = '/login';
        return;
    }
    
    showLoading('Updating stock...');
    
    try {
        // CORRECT API ENDPOINT
        const response = await fetch(`/api/products/${productId}/stock`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`  // REQUIRED
            },
            body: JSON.stringify({
                transaction_type: data.transaction_type || 'adjustment',
                quantity: parseFloat(data.quantity),
                unit_price: parseFloat(data.unit_price) || 0,
                notes: data.notes || ''
            })
        });
        
        // Check if response is JSON
        const contentType = response.headers.get('content-type');
        
        if (contentType && contentType.includes('application/json')) {
            const result = await response.json();
            
            if (result.success) {
                showToast(result.message, 'success');
                
                // Update UI
                updateStockInUI(productId, result.new_stock);
                
                // Close modal if exists
                const modal = bootstrap.Modal.getInstance(document.querySelector('.modal.show'));
                if (modal) modal.hide();
                
                // Refresh page or update data
                if (window.location.pathname.includes('/product/')) {
                    // Stay on same page
                    setTimeout(() => location.reload(), 1000);
                }
            } else {
                showToast(result.error || 'Update failed', 'danger');
            }
        } else {
            // Got HTML instead of JSON
            const text = await response.text();
            console.error('Server returned HTML:', text.substring(0, 200));
            
            if (text.includes('login') || text.includes('Login')) {
                showToast('Session expired. Please login again.', 'warning');
                setTimeout(() => window.location.href = '/login', 2000);
            } else {
                showToast('Server error. Please try again.', 'danger');
            }
        }
    } catch (error) {
        console.error('Update error:', error);
        showToast('Network error. Check connection.', 'danger');
    } finally {
        hideLoading();
    }
}

function getJwtToken() {
    // Try localStorage first
    const token = localStorage.getItem('access_token') || 
                   sessionStorage.getItem('access_token');
    
    if (token) return token;
    
    // Try meta tag
    const metaToken = document.querySelector('meta[name="jwt-token"]');
    if (metaToken) return metaToken.getAttribute('content');
    
    // Try from session cookie (if set by Flask)
    const match = document.cookie.match(/access_token_cookie=([^;]+)/);
    if (match) return match[1];
    
    return null;
}

function updateStockInUI(productId, newStock) {
    // Update stock display on page
    const stockElements = document.querySelectorAll(`[data-product="${productId}"] .stock-quantity, #stock-${productId}`);
    
    stockElements.forEach(element => {
        const oldStock = parseInt(element.textContent) || 0;
        element.textContent = newStock;
        
        // Add animation
        element.classList.add('updated');
        setTimeout(() => element.classList.remove('updated'), 1000);
        
        // Update status badge
        updateStockStatus(productId, newStock);
    });
}

function updateStockStatus(productId, stock) {
    const minStock = parseInt(document.querySelector(`[data-product="${productId}"]`).dataset.minStock) || 10;
    const statusElement = document.querySelector(`[data-product="${productId}"] .stock-status`);
    
    if (!statusElement) return;
    
    statusElement.classList.remove('badge-success', 'badge-warning', 'badge-danger');
    
    if (stock === 0) {
        statusElement.textContent = 'Out of Stock';
        statusElement.classList.add('badge-danger');
    } else if (stock <= minStock) {
        statusElement.textContent = 'Low Stock';
        statusElement.classList.add('badge-warning');
    } else {
        statusElement.textContent = 'In Stock';
        statusElement.classList.add('badge-success');
    }
}

function showQuickUpdateModal(productId, currentQuantity, type) {
    const modalHtml = `
        <div class="modal fade" id="quickUpdateModal">
            <div class="modal-dialog">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">Update Stock</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    <div class="modal-body">
                        <form id="quickUpdateForm" data-product-id="${productId}">
                            <div class="mb-3">
                                <label class="form-label">Current Stock: ${currentQuantity}</label>
                            </div>
                            <div class="mb-3">
                                <label class="form-label">Transaction Type</label>
                                <select name="transaction_type" class="form-select" required>
                                    <option value="purchase">Purchase (Add Stock)</option>
                                    <option value="sale">Sale (Remove Stock)</option>
                                    <option value="adjustment">Adjustment (Set Exact)</option>
                                </select>
                            </div>
                            <div class="mb-3">
                                <label class="form-label">Quantity</label>
                                <input type="number" name="quantity" class="form-control" min="1" step="1" required>
                            </div>
                            <div class="mb-3">
                                <label class="form-label">Notes (Optional)</label>
                                <textarea name="notes" class="form-control" rows="2"></textarea>
                            </div>
                        </form>
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Cancel</button>
                        <button type="button" class="btn btn-primary" onclick="submitQuickUpdate()">Update</button>
                    </div>
                </div>
            </div>
        </div>
    `;
    
    // Add modal to page
    document.body.insertAdjacentHTML('beforeend', modalHtml);
    
    // Show modal
    const modal = new bootstrap.Modal(document.getElementById('quickUpdateModal'));
    modal.show();
    
    // Cleanup on hide
    document.getElementById('quickUpdateModal').addEventListener('hidden.bs.modal', function() {
        this.remove();
    });
}

function submitQuickUpdate() {
    const form = document.getElementById('quickUpdateForm');
    const productId = form.dataset.productId;
    const formData = new FormData(form);
    const data = Object.fromEntries(formData);
    
    updateStock(productId, data);
}

// Initialize stock handlers on DOM load
document.addEventListener('DOMContentLoaded', function() {
    // Add this to your existing initialization
    initStockHandlers();
});